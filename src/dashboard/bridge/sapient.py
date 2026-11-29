"""SAPIENT (BSI Flex 335 v2.0) output for the mesh: mapping, framing, validation and TCP client.

The mesh is presented as a set of SAPIENT edge nodes, one per ground station, ground relay and
balloon. Each node opens its own TCP connection to the fusion node / middleware, sends a
Registration, waits for the RegistrationAck and then reports. See SAPIENT.md for the mapping.

Python 3.9+, needs the `protobuf` package (requirements.txt); everything else is stdlib.
"""
import math
import os
import queue
import re
import select
import socket
import struct
import threading
import time
import uuid

from google.protobuf import json_format
from google.protobuf.timestamp_pb2 import Timestamp

from sapient_msg import proto_options_pb2 as options
from sapient_msg.bsi_flex_335_v2_0 import alert_pb2, detection_report_pb2, location_pb2, range_bearing_pb2
from sapient_msg.bsi_flex_335_v2_0 import registration_pb2, sapient_message_pb2, status_report_pb2, task_ack_pb2, task_pb2

ICD_VERSION = "BSI Flex 335 v2.0"
SapientMessage = sapient_message_pb2.SapientMessage
Registration = registration_pb2.Registration
StatusReport = status_report_pb2.StatusReport
DetectionReport = detection_report_pb2.DetectionReport
Alert = alert_pb2.Alert
Task = task_pb2.Task
TaskAck = task_ack_pb2.TaskAck

LATLNG = location_pb2.LOCATION_COORDINATE_SYSTEM_LAT_LNG_DEG_M
WGS84 = location_pb2.LOCATION_DATUM_WGS84_E
RELAY_ROLES = ("GS", "RELAY", "BALLOON")
MOBILE_ROLES = ("RELAY", "BALLOON")
NAMESPACE = uuid.UUID("6f1d2c1e-7a54-5b0e-9c3d-2f6b8a4e1d70")   # fixed, so node IDs are stable across restarts


# ---------------------------------------------------------------- framing
# Each message on the wire: 4-byte little-endian length, then the serialized SapientMessage.
MAX_FRAME = 4 * 1024 * 1024


def frame(msg):
    data = msg.SerializeToString()
    return struct.pack("<I", len(data)) + data


class Deframer:
    """Feed it bytes as they arrive; it returns the complete SapientMessages."""

    def __init__(self):
        self.buf = b""

    def feed(self, data):
        self.buf += data
        out = []
        while len(self.buf) >= 4:
            (n,) = struct.unpack("<I", self.buf[:4])
            if n > MAX_FRAME:
                raise ValueError("frame of %d bytes exceeds the limit" % n)
            if len(self.buf) < 4 + n:
                break
            msg = SapientMessage()
            msg.ParseFromString(self.buf[4:4 + n])
            out.append(msg)
            self.buf = self.buf[4 + n:]
        return out


# ---------------------------------------------------------------- identifiers and time
_B32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"   # Crockford base32, as ULIDs use
_ULID = re.compile(r"^[0-7][0-9A-HJKMNP-TV-Z]{25}$")
_ulid_lock = threading.Lock()
_ulid_last = [0, 0]


def ulid(now=None):
    """A ULID: 48 bits of milliseconds, 80 random bits; increasing within one millisecond."""
    ms = int((time.time() if now is None else now) * 1000)
    with _ulid_lock:
        rnd = int.from_bytes(os.urandom(10), "big")
        if ms == _ulid_last[0]:
            rnd = (_ulid_last[1] + 1) & ((1 << 80) - 1)
        _ulid_last[0], _ulid_last[1] = ms, rnd
    n = (ms << 80) | rnd
    return "".join(_B32[(n >> (5 * i)) & 31] for i in range(25, -1, -1))


def node_uuid(callsign, sim):
    """Stable UUID for a mesh node. Simulated nodes get their own ID space."""
    return str(uuid.uuid5(NAMESPACE, ("sim/" if sim else "live/") + callsign))


def timestamp(value=None):
    """Timestamp from epoch seconds, an ISO 8601 string, or now."""
    ts = Timestamp()
    if value is None:
        ts.FromNanoseconds(time.time_ns())
    elif isinstance(value, str):
        ts.FromJsonString(value)
    else:
        ts.FromNanoseconds(int(value * 1e9))
    return ts


# ---------------------------------------------------------------- validation against the proto options
def validate(msg, path=""):
    """Check a message against the is_mandatory / is_uuid / is_ulid annotations in the official protos.

    Returns a list of problems (empty = valid). Used by the tests and by test_dmm.py.
    """
    problems = []
    desc = msg.DESCRIPTOR
    for oneof in desc.oneofs:
        if oneof.name.startswith("_"):      # synthetic oneof of a proto3 optional field
            continue
        if oneof.GetOptions().Extensions[options.oneof_options].is_mandatory and msg.WhichOneof(oneof.name) is None:
            problems.append("%s%s: one of %s is required" % (path, oneof.name, ", ".join(f.name for f in oneof.fields)))
    for field in desc.fields:
        opts = field.GetOptions().Extensions[options.field_options]
        name = path + field.name
        repeated = field.label == field.LABEL_REPEATED
        if repeated:
            present = len(getattr(msg, field.name)) > 0
        elif field.has_presence:
            present = msg.HasField(field.name)
        else:                               # plain proto3 scalar: present unless it is the default
            present = bool(getattr(msg, field.name))
        in_real_oneof = field.containing_oneof is not None and not field.containing_oneof.name.startswith("_")
        if opts.is_mandatory and not present and not in_real_oneof:
            problems.append("%s: mandatory field missing" % name)
        if not present:
            continue
        values = getattr(msg, field.name) if repeated else [getattr(msg, field.name)]
        for i, v in enumerate(values):
            where = "%s[%d]" % (name, i) if repeated else name
            if field.type == field.TYPE_MESSAGE:
                if field.message_type.full_name != "google.protobuf.Timestamp":
                    problems += validate(v, where + ".")
            elif field.type == field.TYPE_ENUM:
                if v == 0:
                    problems.append("%s: enum is UNSPECIFIED" % where)
            elif opts.is_uuid:
                try:
                    uuid.UUID(v)
                except ValueError:
                    problems.append("%s: not a UUID (%r)" % (where, v))
            elif opts.is_ulid and not _ULID.match(v):
                problems.append("%s: not a ULID (%r)" % (where, v))
    return problems


def to_json(msg):
    """The message in the canonical protobuf JSON mapping, as a dict."""
    return json_format.MessageToDict(msg, preserving_proto_field_name=True)


# ---------------------------------------------------------------- mapping: mesh snapshot -> SAPIENT messages
def _location(lat, lon, error_m=None):
    # SAPIENT: x = longitude, y = latitude for the lat/lng systems. z is left out: nodes report
    # height above ground, which is neither ellipsoidal nor geoidal height (see SAPIENT.md).
    loc = location_pb2.Location(x=lon, y=lat, coordinate_system=LATLNG, datum=WGS84)
    if error_m:
        loc.x_error = error_m
        loc.y_error = error_m
    return loc


def _circle(lat, lon, radius_m, points=16):
    """A circle as a closed list of lat/lon corner points (coverage region of a relay)."""
    region = range_bearing_pb2.LocationOrRangeBearing()
    for i in range(points):
        a = 2 * math.pi * i / points
        region.location_list.locations.append(_location(
            lat + radius_m * math.cos(a) / 110540.0,
            lon + radius_m * math.sin(a) / (111320.0 * math.cos(math.radians(lat)))))
    return region


def _latlng_type():
    return Registration.LocationType(location_units=LATLNG, location_datum=WGS84)


def _seconds(value):
    return Registration.Duration(units=Registration.TIME_UNITS_SECONDS, value=value)


def _envelope(node_id, when=None, destination=None, sim=False):
    msg = SapientMessage(node_id=node_id)
    msg.timestamp.CopyFrom(timestamp(when))
    if destination:
        msg.destination_id = destination
    if sim:
        msg.additional_information = "SIMULATED DATA - not a real track or sensor"
    return msg


def registration(unit, sim, software_version="0.1"):
    """Registration of one mesh node (ground station, ground relay or balloon)."""
    role, mobile = unit["role"], unit["role"] in MOBILE_ROLES
    msg = _envelope(node_uuid(unit["id"], sim), sim=sim)
    reg = msg.registration
    # No node type for a communications relay exists: OTHER with a sub type says what it is.
    # Relays and balloons can be redeployed, which is what MOBILE_NODE describes.
    reg.node_definition.add(node_type=Registration.NODE_TYPE_OTHER, node_sub_type=["Communications relay", unit.get("type", role)])
    if mobile:
        reg.node_definition.add(node_type=Registration.NODE_TYPE_MOBILE_NODE,
                                node_sub_type=["Tethered balloon" if role == "BALLOON" else "Redeployable ground node"])
    reg.icd_version = ICD_VERSION
    prefix = "SIM " if sim else ""
    reg.name = "%sMesh %s %s" % (prefix, unit.get("type", role).lower(), unit["id"])
    reg.short_name = ("SIM-" if sim else "") + unit["id"]
    reg.capabilities.add(category="Communications", type="Sub-GHz mesh relay", value=str(unit.get("band") or "868"), units="MHz")
    reg.capabilities.add(category="Communications", type="Relayed link margin, good / usable", value="6 / 2", units="dB")
    sd = reg.status_definition
    sd.status_interval.CopyFrom(_seconds(1.0))
    sd.location_definition.CopyFrom(_latlng_type())
    sd.coverage_definition.CopyFrom(_latlng_type())
    sd.status_report.add(category=Registration.STATUS_REPORT_CATEGORY_POWER, type="Battery", units="percent", on_change=True)
    sd.status_report.add(category=Registration.STATUS_REPORT_CATEGORY_STATUS, type="Mesh link", on_change=True)
    sd.status_report.add(category=Registration.STATUS_REPORT_CATEGORY_STATUS, type="Platform height", units="m AGL", on_change=True)
    mode = reg.mode_definition.add(mode_name="Relay", mode_type=Registration.MODE_TYPE_PERMANENT,
                                   mode_description="Relays mesh traffic; reports the UAVs it relays as detections")
    mode.settle_time.CopyFrom(_seconds(0.0))
    mode.scan_type = Registration.SCAN_TYPE_FIXED
    mode.tracking_type = Registration.TRACKING_TYPE_TRACK
    det = mode.detection_definition.add()
    det.location_type.CopyFrom(_latlng_type())
    det.detection_report.add(category=Registration.DETECTION_REPORT_CATEGORY_TRACK, type="Relayed mesh UAV", units="")
    det.detection_class_definition.add(confidence_definition=Registration.CONFIDENCE_DEFINITION_SINGLE_CLASS).class_definition.add(type="Air vehicle")
    det.velocity_type.enu_velocity_units.east_north_rate_units = 1   # SPEED_UNITS_MS
    det.velocity_type.location_datum = WGS84
    region = mode.task.region_definition
    region.region_type.append(Registration.REGION_TYPE_AREA_OF_INTEREST)
    region.region_area.add().CopyFrom(_latlng_type())
    if mobile:
        mode.task.concurrent_tasks = 1
        cmd = mode.task.command.add(units="lat/lng degrees, WGS84", type=Registration.COMMAND_TYPE_MOVE_TO)
        cmd.completion_time.CopyFrom(_seconds(600.0))
    reg.config_data.add(manufacturer="EDTH Berlin mesh team (prototype)", model="CC1101 sub-GHz mesh node, %s" % role,
                        serial_number=unit["id"], software_version=software_version)
    return msg


def status_report(unit, sim, info_new=True):
    """StatusReport of one node from its latest telemetry."""
    msg = _envelope(node_uuid(unit["id"], sim), when=unit.get("last_seen"), sim=sim)
    sr = msg.status_report
    sr.report_id = ulid()
    degraded = unit.get("status") == "DEGRADED"
    sr.system = StatusReport.SYSTEM_WARNING if degraded else StatusReport.SYSTEM_OK
    sr.info = StatusReport.INFO_NEW if info_new else StatusReport.INFO_UNCHANGED
    sr.mode = "Relay"
    battery = unit.get("battery")
    if battery is None:
        sr.power.source = StatusReport.POWERSOURCE_MAINS
        sr.power.status = StatusReport.POWERSTATUS_OK
    else:
        sr.power.level = int(battery)
        sr.power.source = StatusReport.POWERSOURCE_INTERNAL_BATTERY
        sr.power.status = StatusReport.POWERSTATUS_FAULT if battery < 10 else StatusReport.POWERSTATUS_OK
    sr.node_location.CopyFrom(_location(unit["lat"], unit["lon"]))
    if unit.get("cov_radius_m"):
        sr.coverage.append(_circle(unit["lat"], unit["lon"], unit["cov_radius_m"]))
    sr.status.add(status_type=StatusReport.STATUS_TYPE_PLATFORM, status_level=StatusReport.STATUS_LEVEL_INFORMATION_STATUS,
                  status_value="HEIGHT_AGL_M=%s" % unit.get("alt_agl_m", 0))
    issue = unit.get("issue") or ""
    if "MARGINAL LINK" in issue or "HIGH LOSS" in issue:
        sr.status.add(status_type=StatusReport.STATUS_TYPE_EXTERNAL_FAULT, status_level=StatusReport.STATUS_LEVEL_WARNING_STATUS,
                      status_value="MESH LINK MARGINAL, RSSI %s dBm, loss %s%%" % (unit.get("rssi_dbm"), unit.get("loss_pct")))
    if "LOW BATT" in issue:
        sr.status.add(status_type=StatusReport.STATUS_TYPE_INTERNAL_FAULT, status_level=StatusReport.STATUS_LEVEL_WARNING_STATUS,
                      status_value="LOW BATTERY %s%%" % battery)
    return msg


def goodbye(unit, sim):
    msg = _envelope(node_uuid(unit["id"], sim), sim=sim)
    sr = msg.status_report
    sr.report_id, sr.system, sr.info, sr.mode = ulid(), StatusReport.SYSTEM_GOODBYE, StatusReport.INFO_NEW, "Relay"
    return msg


def detection_report(uav, relay, object_id, sim):
    """A UAV on the mesh, reported as a track by the node that relays it."""
    msg = _envelope(node_uuid(relay["id"], sim), when=uav.get("last_seen"), sim=sim)
    dr = msg.detection_report
    dr.report_id = ulid()
    dr.object_id = object_id
    dr.id = ("SIM-" if sim else "") + uav["id"]
    dr.state = "LOST" if uav.get("status") == "LOST" else "TRACKED"
    dr.location.CopyFrom(_location(uav["lat"], uav["lon"], error_m=uav.get("epe_m") or None))
    dr.detection_confidence = 1.0
    cls = dr.classification.add(type="Air vehicle", confidence=1.0)
    cls.sub_class.add(type="UAV", confidence=1.0, level=1)
    dr.object_info.add(type="affiliation", value="friendly")
    dr.object_info.add(type="callsign", value=uav["id"])
    dr.object_info.add(type="height_agl_m", value=str(uav.get("alt_agl_m", "")))
    dr.object_info.add(type="position_source", value="mesh estimate" if uav.get("fix") == "MESH" else "GPS (own report)")
    speed, heading = uav.get("speed_ms") or 0.0, math.radians(uav.get("heading_deg") or 0.0)
    dr.enu_velocity.east_rate = speed * math.sin(heading)
    dr.enu_velocity.north_rate = speed * math.cos(heading)
    return msg


_ALERT_TYPE = {"bad": Alert.ALERT_TYPE_CRITICAL, "warn": Alert.ALERT_TYPE_WARNING}


def alert(alarm, sender, alert_id, sim, clear=False, location=None):
    """A dashboard alarm (unit lost, low battery, coverage loss, jammer) as a SAPIENT Alert."""
    msg = _envelope(node_uuid(sender["id"], sim), when=alarm.get("since"), sim=sim)
    al = msg.alert
    al.alert_id = alert_id
    al.alert_type = _ALERT_TYPE.get(alarm.get("sev"), Alert.ALERT_TYPE_INFORMATION)
    al.status = Alert.ALERT_STATUS_CLEAR if clear else Alert.ALERT_STATUS_ACTIVE
    al.description = ("SIM: " if sim else "") + alarm.get("text", "")
    al.priority = Alert.DISCRETE_PRIORITY_HIGH if alarm.get("sev") == "bad" else Alert.DISCRETE_PRIORITY_MEDIUM
    if location:
        al.location.CopyFrom(_location(location[0], location[1]))
    if sim:
        al.additional_information = "SIMULATED DATA"
    return msg


def task_ack(task_msg, node_id, accepted, reason, sim=False):
    msg = _envelope(node_id, destination=task_msg.node_id, sim=sim)
    msg.task_ack.task_id = task_msg.task.task_id
    msg.task_ack.task_status = TaskAck.TASK_STATUS_ACCEPTED if accepted else TaskAck.TASK_STATUS_REJECTED
    msg.task_ack.reason.append(reason)
    return msg


def describe_task(task_msg, callsign):
    """A received Task in plain form, for the log and the dashboard."""
    t = task_msg.task
    cmd = t.command.WhichOneof("command") if t.HasField("command") else None
    out = {"task_id": t.task_id, "unit": callsign, "name": t.task_name, "control": Task.Control.Name(t.control),
           "command": cmd, "from": task_msg.node_id, "received": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    points = []
    if cmd in ("move_to", "patrol"):
        points = getattr(t.command, cmd).locations
    elif t.region:
        area = t.region[0].region_area
        if area.WhichOneof("fov_oneof") == "location_list":
            points = area.location_list.locations
        out["region"] = t.region[0].region_name
    pts = [(p.y, p.x) for p in points if p.coordinate_system == LATLNG]
    if pts:
        out["points"] = pts
        # A single point is a destination; a region is reduced to its centre as a suggestion.
        out["lat"] = sum(p[0] for p in pts) / len(pts)
        out["lon"] = sum(p[1] for p in pts) / len(pts)
    return out


def build_messages(mesh, state=None):
    """Everything the mesh would send right now, in sending order. Used for the JSON preview and tests.

    `state` keeps object and alert IDs between calls (a dict the caller owns).
    """
    state = {} if state is None else state
    sim = bool(mesh.get("sim"))
    units = mesh.get("units", [])
    by_id = {u["id"]: u for u in units}
    out = []
    nodes = [u for u in units if u["role"] in RELAY_ROLES and u.get("status") not in ("LOST", "STALE")]
    for u in nodes:
        out.append(registration(u, sim))
    for u in nodes:
        out.append(status_report(u, sim))
    for uav in (u for u in units if u["role"] not in RELAY_ROLES):
        relay = _relay_of(uav, by_id)
        if relay and relay in nodes and uav.get("status") not in ("LOST", "STALE"):
            oid = state.setdefault("obj:" + uav["id"], ulid())
            out.append(detection_report(uav, relay, oid, sim))
    for a, sender, loc in _alarms(mesh, by_id, nodes):
        out.append(alert(a, sender, state.setdefault("alert:" + a["key"], ulid()), sim, location=loc))
    return out


def _relay_of(uav, by_id):
    via = uav.get("via") or []
    return by_id.get(via[-2]) if len(via) >= 2 else None


def _alarms(mesh, by_id, nodes):
    """(alarm, sending node, location) for the alarms worth an Alert. The ground station speaks for
    the mesh; a node's own low battery is its own alert."""
    gs = next((u for u in nodes if u["role"] == "GS"), nodes[0] if nodes else None)
    if not gs:
        return
    for a in mesh.get("alarms", []):
        key, unit = a.get("key", ""), by_id.get(a.get("unit") or "")
        if key.startswith("lost:") or key == "cov":
            yield a, gs, ((unit["lat"], unit["lon"]) if unit else None)
        elif key.startswith("deg:") and key.endswith("LOW BATT") and unit in nodes:
            yield a, unit, (unit["lat"], unit["lon"])
        elif key == "jam":
            j = (mesh.get("jammers") or [{}])[0]
            yield a, gs, ((j["lat"], j["lon"]) if "lat" in j else None)


# ---------------------------------------------------------------- TCP client: one connection per node
class NodeLink(threading.Thread):
    """One SAPIENT edge node: connect, register, wait for the ack, then send what is queued."""

    def __init__(self, target, unit, sim, on_task, log):
        super().__init__(daemon=True, name="sapient-" + unit["id"])
        self.target, self.unit, self.sim, self.on_task, self.log = target, dict(unit), sim, on_task, log
        self.node_id = node_uuid(unit["id"], sim)
        self.out = queue.Queue()
        self.state = "CONNECTING"       # CONNECTING | REGISTERING | UP | REJECTED
        self.error = ""
        self.sent = self.received = 0
        self.stop = threading.Event()
        self._latest = {}               # kind -> message; only the newest status / detection is kept while offline

    def send(self, msg, key=None):
        """Queue a message. With a key, an unsent older message of the same key is replaced."""
        if key:
            self._latest[key] = msg
            self.out.put(("key", key))
        else:
            self.out.put(("msg", msg))

    def run(self):
        backoff = 1.0
        while not self.stop.is_set():
            try:
                self._session()
                backoff = 1.0
            except (OSError, ValueError) as err:
                self.error = str(err)
                if self.state != "REJECTED":
                    self.state = "CONNECTING"
            if self.stop.wait(backoff):
                break
            backoff = min(30.0, backoff * 2)

    def _session(self):
        sock = socket.create_connection(self.target, timeout=5)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.state, self.error = "REGISTERING", ""
            sock.sendall(frame(registration(self.unit, self.sim)))
            self.sent += 1
            deframer, deadline = Deframer(), time.time() + 10
            while not self.stop.is_set():
                readable, _, _ = select.select([sock], [], [], 0.2)
                if readable:
                    data = sock.recv(65536)
                    if not data:
                        raise OSError("connection closed by the fusion node")
                    for msg in deframer.feed(data):
                        self.received += 1
                        self._incoming(sock, msg)
                if self.state == "REGISTERING" and time.time() > deadline:
                    raise OSError("no RegistrationAck within 10 s")
                if self.state == "REJECTED":
                    return
                if self.state == "UP":
                    self._flush(sock)
            if self.state == "UP":
                sock.sendall(frame(goodbye(self.unit, self.sim)))
        finally:
            sock.close()

    def _flush(self, sock):
        while True:
            try:
                kind, item = self.out.get_nowait()
            except queue.Empty:
                return
            msg = self._latest.pop(item, None) if kind == "key" else item
            if msg is not None:
                sock.sendall(frame(msg))
                self.sent += 1

    def _incoming(self, sock, msg):
        kind = msg.WhichOneof("content")
        if kind == "registration_ack":
            if msg.registration_ack.acceptance:
                self.state = "UP"
                self.log("SAPIENT %s registered with %s:%d" % (self.unit["id"], self.target[0], self.target[1]))
            else:
                self.state = "REJECTED"
                self.error = "registration rejected: " + "; ".join(msg.registration_ack.ack_response_reason)
                self.log("SAPIENT %s %s" % (self.unit["id"], self.error))
        elif kind == "task":
            info = describe_task(msg, self.unit["id"])
            # The operator decides: a MOVE_TO for a redeployable node is accepted and shown to the
            # operator as a suggestion; anything else is refused with the reason.
            ok = info["command"] == "move_to" and self.unit["role"] in MOBILE_ROLES and "lat" in info
            reason = "Shown to the operator as a deploy suggestion; execution needs operator confirmation" if ok \
                else "Not supported by this node (only MOVE_TO for redeployable relays)"
            info["accepted"] = ok
            sock.sendall(frame(task_ack(msg, self.node_id, ok, reason, self.sim)))
            self.sent += 1
            self.on_task(info)
            self.log("SAPIENT task for %s: %s %s -> %s" % (self.unit["id"], info["control"], info["command"], "accepted" if ok else "rejected"))
        elif kind == "error":
            self.error = "; ".join(msg.error.error_message)
            self.log("SAPIENT %s error from fusion node: %s" % (self.unit["id"], self.error))
        # alert_ack and anything else needs no reaction


class SapientClient:
    """Keeps one NodeLink per mesh node and feeds them from the dashboard's snapshots."""

    def __init__(self, host, port, log=print):
        self.target = (host, port)
        self.log = log
        self.links = {}
        self.tasks = []
        self.state = {}             # object / alert IDs
        self.last = {}              # node -> fingerprint of the last status sent (NEW vs UNCHANGED)
        self.active_alerts = {}     # alarm key -> (alarm, sender id, location)
        self.lock = threading.Lock()
        self.blocked = ""

    def _on_task(self, info):
        with self.lock:
            self.tasks.append(info)
            del self.tasks[:-50]

    def update(self, mesh):
        """Take a snapshot from the dashboard and queue what follows from it."""
        sim = bool(mesh.get("sim"))
        if sim and not mesh.get("sim_override"):
            self.blocked = "simulated data is not transmitted (open the dashboard with ?simfeed=1)"
            return
        self.blocked = ""
        units = mesh.get("units", [])
        by_id = {u["id"]: u for u in units}
        nodes = [u for u in units if u["role"] in RELAY_ROLES]
        live = [u for u in nodes if u.get("status") not in ("LOST", "STALE")]
        with self.lock:
            for u in nodes:
                if u["id"] not in self.links and u in live:
                    link = NodeLink(self.target, u, sim, self._on_task, self.log)
                    self.links[u["id"]] = link
                    link.start()
            for u in live:              # a lost node says nothing: its heartbeat simply stops
                fp = (u.get("status"), u.get("issue"), u.get("battery"), round(u["lat"], 5), round(u["lon"], 5), u.get("cov_radius_m"))
                self.links[u["id"]].send(status_report(u, sim, info_new=self.last.get(u["id"]) != fp), key="status")
                self.last[u["id"]] = fp
            for uav in (u for u in units if u["role"] not in RELAY_ROLES):
                relay = _relay_of(uav, by_id)
                if relay and relay["id"] in self.links and relay in live and uav.get("status") not in ("LOST", "STALE"):
                    oid = self.state.setdefault("obj:" + uav["id"], ulid())
                    self.links[relay["id"]].send(detection_report(uav, relay, oid, sim), key="det:" + uav["id"])
            current = {}
            for a, sender, loc in _alarms(mesh, by_id, live):
                current[a["key"]] = (a, sender, loc)
                if a["key"] not in self.active_alerts and sender["id"] in self.links:
                    aid = self.state.setdefault("alert:" + a["key"], ulid())
                    self.links[sender["id"]].send(alert(a, sender, aid, sim, location=loc))
            for key, (a, sender, loc) in list(self.active_alerts.items()):
                if key not in current and sender["id"] in self.links:
                    self.links[sender["id"]].send(alert(a, sender, self.state.pop("alert:" + key), sim, clear=True, location=loc))
            self.active_alerts = current

    def status(self):
        with self.lock:
            links = list(self.links.values())
            tasks = list(self.tasks)
        up = sum(1 for l in links if l.state == "UP")
        errors = [l.error for l in links if l.error]
        if self.blocked:
            state = "BLOCKED"
        elif not links:
            state = "IDLE"
        elif up == len(links):
            state = "UP"
        elif any(l.state == "REJECTED" for l in links) or (up == 0 and errors):
            state = "ERROR"
        else:
            state = "CONNECTING"
        return {"state": state, "target": "%s:%d" % self.target, "nodes_up": up, "nodes": len(links),
                "sent": sum(l.sent for l in links), "received": sum(l.received for l in links),
                "error": self.blocked or (errors[0] if errors else ""), "tasks": tasks}

    def close(self):
        for link in self.links.values():
            link.stop.set()
        for link in self.links.values():
            link.join(timeout=2)
