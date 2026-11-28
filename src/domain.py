"""Pure domain rules: event contract, run configuration and state evaluation.

Nothing in this module touches the database, the network or the clock. Every
evaluation receives its records and an explicit point in time (``at``) so the
same inputs always produce the same station, channel, hint and result state.
"""
import json
import math
from datetime import datetime, timezone

RULE_VERSION = "rules-1"
DEFAULT_MAX_AGE_S = 15.0       # demo value, flagged as working assumption
DEFAULT_SILENCE_S = 60.0
DEFAULT_POSITION_MAX_AGE_S = 3600.0
FUTURE_TOLERANCE_S = 1.0       # source clock may lead the host by this much
FUTURE_LIMIT_S = 5.0           # beyond this a source time is implausible
PAST_LIMIT_EPOCH = 1577836800.0  # 2020-01-01; earlier stamps are uptime-like

V1_KINDS = ("raw", "heartbeat", "telemetry")
V2_KINDS = V1_KINDS + ("capabilities",)
VALUE_TYPES = ("numeric", "raw", "boolean")
READING_STATUS = ("ok", "error", "disconnected", "unknown")
POSITION_SOURCES = ("manual", "survey", "reported", "external-estimate")
POSITION_SOURCE_LABELS = {"manual": "manuell erfasst", "survey": "vor Ort bestätigt",
                          "reported": "von der Station gemeldet", "external-estimate": "externe Schätzung"}


# --------------------------------------------------------------------------
# helpers

def require_text(value, name, limit=200):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{name} requires text, maximum {limit} characters")
    return value


def optional_text(value, name, limit=2000):
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"{name} must be text, maximum {limit} characters")
    return value


def finite_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite and numeric")
    return float(value)


def parse_iso(value, name="timestamp"):
    """ISO-8601 text with an explicit zone -> epoch seconds."""
    if not isinstance(value, str):
        raise ValueError(f"{name} must be an ISO timestamp with timezone")
    try:
        stamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{name} is not an ISO timestamp: {value!r}") from error
    if stamp.tzinfo is None:
        raise ValueError(f"{name} requires a timezone")
    return stamp.timestamp()


def iso(epoch):
    if epoch is None:
        return None
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def normalize_station(raw):
    """Domain identity of a station. The raw spelling is kept separately."""
    return raw.strip() if isinstance(raw, str) else raw


def channel_key(module, channel):
    return f"{module or '-'}/{channel}"


# --------------------------------------------------------------------------
# event contract

def validate_reading(reading, version):
    if not isinstance(reading, dict):
        raise ValueError("Each reading must be an object")
    if version == 1:
        require_text(reading.get("name"), "reading.name")
        require_text(reading.get("unit"), "reading.unit")
        finite_number(reading.get("value"), "reading.value")
        return
    name = reading.get("channel", reading.get("name"))
    require_text(name, "reading.channel")
    if reading.get("module") is not None:
        require_text(reading["module"], "reading.module")
    value_type = reading.get("valueType", "numeric")
    if value_type not in VALUE_TYPES:
        raise ValueError(f"reading.valueType must be one of {', '.join(VALUE_TYPES)}")
    status = reading.get("status", "ok")
    if status not in READING_STATUS:
        raise ValueError(f"reading.status must be one of {', '.join(READING_STATUS)}")
    unit = reading.get("unit")
    if unit is not None:
        require_text(unit, "reading.unit", 40)
    value = reading.get("value")
    if status != "ok":
        if value is not None:
            raise ValueError("reading.value must be null unless status is ok")
        return
    if value_type == "boolean":
        if not isinstance(value, bool):
            raise ValueError("boolean reading.value must be true or false")
    else:
        finite_number(value, "reading.value")
    if value_type == "numeric" and unit is None:
        raise ValueError("numeric readings need a documented unit; use valueType raw otherwise")
    if value_type != "numeric" and unit is not None and value_type == "boolean":
        raise ValueError("boolean readings carry no unit")


def validate_position(position):
    if not isinstance(position, dict):
        raise ValueError("position must be an object")
    lat = finite_number(position.get("lat"), "position.lat")
    lon = finite_number(position.get("lon"), "position.lon")
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("position outside the coordinate range")
    if position.get("accuracyM") is not None and finite_number(position["accuracyM"], "position.accuracyM") < 0:
        raise ValueError("position.accuracyM cannot be negative")


def validate_capabilities(event):
    require_text(event.get("profileVersion"), "profileVersion", 80)
    optional_text(event.get("firmware"), "firmware", 200)
    modules = event.get("modules")
    if not isinstance(modules, list) or not 1 <= len(modules) <= 16:
        raise ValueError("modules must be a list with 1-16 entries")
    for module in modules:
        if not isinstance(module, dict):
            raise ValueError("Each module must be an object")
        require_text(module.get("module"), "module.module")
        require_text(module.get("type"), "module.type")
        channels = module.get("channels")
        if not isinstance(channels, list) or not 1 <= len(channels) <= 32:
            raise ValueError("module.channels must be a list with 1-32 entries")
        for channel in channels:
            if not isinstance(channel, dict):
                raise ValueError("Each channel must be an object")
            require_text(channel.get("channel"), "channel.channel")
            if channel.get("valueType", "numeric") not in VALUE_TYPES:
                raise ValueError("channel.valueType unknown")
            if channel.get("unit") is not None:
                require_text(channel["unit"], "channel.unit", 40)
            optional_text(channel.get("meaning"), "channel.meaning", 400)


MEASUREMENT_KINDS = ("loadtest",)


def _count(item, name, minimum=0):
    value = item.get(name)
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _rate(item, name):
    value = item.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or not 0 <= value <= 100:
        raise ValueError(f"{name} must be a finite percentage between 0 and 100")
    return float(value)


def validate_measurement(item):
    """A measurement artifact (synthetic load test) for the dashboard.

    Only the fields the report and the UI display are checked: counts, the deadline
    hit rate as a percentage and the planned target rate. Narrative text stays free
    form, unknown extra fields are kept, so a newer load test can add detail without
    breaking an older dashboard.
    """
    if not isinstance(item, dict):
        raise ValueError("measurement must be an object")
    if item.get("kind") not in MEASUREMENT_KINDS:
        raise ValueError(f"kind must be one of {', '.join(MEASUREMENT_KINDS)}")
    require_text(item.get("label"), "label", 200)
    optional_text(item.get("commit"), "commit", 80)
    if item.get("device") is not None and not isinstance(item["device"], dict):
        raise ValueError("device must be an object")
    parameters = item.get("parameters")
    if not isinstance(parameters, dict):
        raise ValueError("parameters must be an object")
    for key in ("deadlineMs", "durationS", "drainS"):
        if parameters.get(key) is not None:
            finite_number(parameters[key], f"parameters.{key}")
    runs = item.get("runs")
    if not isinstance(runs, list) or not 1 <= len(runs) <= 200:
        raise ValueError("runs must be a list with 1-200 entries")
    for run in runs:
        if not isinstance(run, dict):
            raise ValueError("Each run must be an object")
        require_text(run.get("profile"), "run.profile", 120)
        _count(run, "repeat", 1)
        if run.get("pattern") not in ("even", "burst"):
            raise ValueError("run.pattern must be even or burst")
        capture = run.get("capture")
        if not isinstance(capture, dict):
            raise ValueError("run.capture must be an object")
        for key in ("offered", "confirmed", "started", "failed", "notStarted", "inTime", "late"):
            _count(capture, key) if key in capture else None
        _rate(capture, "hitRatePct")
        store_block = run.get("store")
        if not isinstance(store_block, dict):
            raise ValueError("run.store must be an object")
        _count(store_block, "stored")
        _count(store_block, "missingIds")
        if run.get("freshness") is not None and not isinstance(run["freshness"], dict):
            raise ValueError("run.freshness must be an object")
        if run.get("verdict") is not None:
            optional_text(run["verdict"], "run.verdict", 60)
    if item.get("simulation") is not None and not isinstance(item["simulation"], dict):
        raise ValueError("simulation must be an object")
    return item


def validate_event(event):
    """Validate a source event (without capture envelope fields)."""
    if not isinstance(event, dict):
        raise ValueError("Event must be an object")
    version = event.get("schemaVersion")
    if version not in (1, 2):
        raise ValueError("schemaVersion must be 1 or 2")
    kinds = V1_KINDS if version == 1 else V2_KINDS
    if event.get("kind") not in kinds:
        raise ValueError(f"kind must be one of {', '.join(kinds)} for schemaVersion {version}")
    if event["kind"] != "raw":
        require_text(event.get("nodeId"), "nodeId")
    for key in ("nodeId", "bootId", "messageId"):
        if event.get(key) is not None:
            require_text(event[key], key)
    if event.get("raw") is not None and not isinstance(event["raw"], str):
        raise ValueError("raw must be text")
    if event.get("raw") is not None and len(event["raw"]) > 32768:
        raise ValueError("raw is limited to 32768 characters")
    if event.get("generatedAt") is not None:
        parse_iso(event["generatedAt"], "generatedAt")
    readings = event.get("readings", [])
    if not isinstance(readings, list) or len(readings) > 64:
        raise ValueError("readings must be a list with at most 64 values")
    for reading in readings:
        validate_reading(reading, version)
    path = event.get("reportedPath", [])
    if not isinstance(path, list) or len(path) > 32:
        raise ValueError("reportedPath must be a list with at most 32 nodes")
    for node in path:
        require_text(node, "reportedPath node")
    if version == 2 and event.get("position") is not None:
        validate_position(event["position"])
    if event["kind"] == "capabilities":
        validate_capabilities(event)
    return event


def content_key(event):
    """What a source message says, independent of how it was relayed."""
    fields = {k: event.get(k) for k in ("kind", "generatedAt", "readings", "position",
                                         "profileVersion", "modules")}
    return json.dumps(fields, sort_keys=True, ensure_ascii=False)


def source_time(event, received):
    """Return (epoch or None, quality) for the event's claimed origin time."""
    raw = event.get("generatedAt")
    if raw is None:
        return None, "unknown"
    try:
        stamp = parse_iso(raw)
    except ValueError:
        return None, "invalid"
    if stamp > received + FUTURE_LIMIT_S:
        return None, "implausible-future"
    if stamp < PAST_LIMIT_EPOCH:
        return None, "implausible-past"
    if stamp > received + FUTURE_TOLERANCE_S:
        return stamp, "ahead"
    return stamp, "reported"


def readings_of(event):
    """Normalise v1/v2 readings into channel records."""
    version = event.get("schemaVersion")
    out = []
    for reading in event.get("readings") or []:
        if version == 1:
            out.append({"module": "-", "channel": reading["name"], "valueType": "numeric",
                        "value": reading["value"], "unit": reading["unit"], "status": "ok"})
        else:
            out.append({"module": reading.get("module") or "-",
                        "channel": reading.get("channel", reading.get("name")),
                        "valueType": reading.get("valueType", "numeric"),
                        "value": reading.get("value"), "unit": reading.get("unit"),
                        "status": reading.get("status", "ok")})
    return out


# --------------------------------------------------------------------------
# run configuration

def empty_config():
    return {"expectedStations": [], "defaults": {"maxAgeS": DEFAULT_MAX_AGE_S,
            "silenceS": DEFAULT_SILENCE_S, "maxAgeIsAssumption": True},
            "location": None, "acceptanceAt": None,
            "effort": {"prepHours": None, "personHours": None, "costEUR": None, "notes": ""},
            "roles": []}


def validate_config(config):
    if not isinstance(config, dict):
        raise ValueError("config must be an object")
    base = empty_config()
    defaults = dict(base["defaults"], **(config.get("defaults") or {}))
    for key in ("maxAgeS", "silenceS"):
        if finite_number(defaults[key], f"defaults.{key}") <= 0:
            raise ValueError(f"defaults.{key} must be positive")
    defaults["maxAgeIsAssumption"] = bool(defaults.get("maxAgeIsAssumption"))
    stations = config.get("expectedStations", [])
    if not isinstance(stations, list) or len(stations) > 5000:
        raise ValueError("expectedStations must be a list with at most 5000 entries")
    seen = set()
    clean = []
    for station in stations:
        if not isinstance(station, dict):
            raise ValueError("Each expected station must be an object")
        sid = normalize_station(require_text(station.get("id"), "station.id"))
        if sid in seen:
            raise ValueError(f"Station {sid!r} is listed twice")
        seen.add(sid)
        for key in ("expectedFrom", "expectedUntil"):
            if station.get(key) is not None:
                parse_iso(station[key], f"station.{key}")
        channels = station.get("channels", [])
        if not isinstance(channels, list) or len(channels) > 64:
            raise ValueError("station.channels must be a list")
        clean_channels = []
        for channel in channels:
            if not isinstance(channel, dict):
                raise ValueError("Each expected channel must be an object")
            require_text(channel.get("channel"), "channel.channel")
            entry = {"module": channel.get("module") or "-", "channel": channel["channel"].strip(),
                     "unit": channel.get("unit"), "maxAgeS": channel.get("maxAgeS")}
            if entry["unit"] is not None:
                require_text(entry["unit"], "channel.unit", 40)
            if entry["maxAgeS"] is not None and finite_number(entry["maxAgeS"], "channel.maxAgeS") <= 0:
                raise ValueError("channel.maxAgeS must be positive")
            clean_channels.append(entry)
        clean.append({"id": sid, "role": optional_text(station.get("role"), "role", 200) or "",
                      "owner": optional_text(station.get("owner"), "owner", 200) or "",
                      "expectedFrom": station.get("expectedFrom"),
                      "expectedUntil": station.get("expectedUntil"),
                      "channels": clean_channels,
                      "notes": optional_text(station.get("notes"), "notes", 2000) or ""})
    location = config.get("location")
    if location is not None:
        if not isinstance(location, dict):
            raise ValueError("location must be an object or null")
        for key in ("maxAccuracyM", "maxAgeS"):
            if location.get(key) is not None:
                finite_number(location[key], f"location.{key}")
        location = {"required": bool(location.get("required", True)),
                    "maxAccuracyM": location.get("maxAccuracyM"),
                    "maxAgeS": location.get("maxAgeS")}
    if config.get("acceptanceAt") is not None:
        parse_iso(config["acceptanceAt"], "acceptanceAt")
    effort = dict(base["effort"], **(config.get("effort") or {}))
    for key in ("prepHours", "personHours", "costEUR"):
        if effort[key] is not None:
            finite_number(effort[key], f"effort.{key}")
    optional_text(effort.get("notes"), "effort.notes", 8000)
    roles = config.get("roles", [])
    if not isinstance(roles, list) or len(roles) > 50:
        raise ValueError("roles must be a list")
    for role in roles:
        if not isinstance(role, dict):
            raise ValueError("Each role must be an object")
        require_text(role.get("name"), "role.name")
        optional_text(role.get("person"), "role.person", 200)
    return {"expectedStations": clean, "defaults": defaults, "location": location,
            "acceptanceAt": config.get("acceptanceAt"), "effort": effort, "roles": roles}


# --------------------------------------------------------------------------
# evaluation

def coverage(sessions, run_start, at, alive_grace):
    """Intervals in which a capture session demonstrably listened."""
    spans = []
    for session in sessions:
        start = session["startedAt"]
        if start > at:
            continue
        if session.get("endedAt") is not None:
            end = session["endedAt"]
        else:
            alive = max(x for x in (session.get("lastAliveAt"), session.get("lastStoredAt"), start)
                        if x is not None)
            end = alive + alive_grace
        spans.append((start, min(end, at)))
    spans.sort()
    merged = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    gaps, cursor = [], run_start
    for start, end in merged:
        if start > cursor:
            gaps.append({"start": cursor, "end": start})
        cursor = max(cursor, end)
    if cursor < at:
        gaps.append({"start": cursor, "end": None})  # open: still not covered at `at`
    return merged, gaps


def gap_overlaps(gaps, start, end, at):
    for gap in gaps:
        gap_end = at if gap["end"] is None else gap["end"]
        if gap["start"] < end and gap_end > start:
            return True
    return False


def config_at(versions, at):
    """Configuration version in force at time ``at`` (versions sorted ascending)."""
    chosen = versions[0]
    for version in versions:
        if version["createdAt"] <= at:
            chosen = version
    return chosen


def new_accumulator():
    """Order-dependent reduction of receipts; independent of `at` and configuration."""
    return {"stations": {}, "links": {}, "rawIds": {}, "lastId": 0, "maxReceived": None}


def _new_node(sid):
    return {"id": sid, "rawIds": [], "receiptCount": 0, "duplicateCount": 0,
            "conflictEventIds": [], "firstHeardAt": None, "lastHeardAt": None,
            "lastHeardEventId": None, "lastReceiptAt": None,
            "lastHeartbeatAt": None, "channels": {}, "capabilities": None,
            "timeUnknownEventIds": [], "aheadEventIds": [],
            "reportedPositions": [], "usableLows": {}}


def accumulate(acc, rows, adapters):
    """Fold receipts (in id order) into ``acc``. Returns ``acc``."""
    stations, links, raw_ids = acc["stations"], acc["links"], acc["rawIds"]
    for row in rows:
        acc["lastId"] = max(acc["lastId"], row["id"])
        if acc["maxReceived"] is None or row["receivedAt"] > acc["maxReceived"]:
            acc["maxReceived"] = row["receivedAt"]
        event = row["event"]
        raw_id = event.get("nodeId")
        if event["kind"] == "raw" or raw_id is None:
            continue
        sid = normalize_station(raw_id)
        raw_ids.setdefault(sid, set()).add(raw_id)
        node = stations.get(sid)
        if node is None:
            node = stations[sid] = _new_node(sid)
        node["receiptCount"] += 1
        node["lastReceiptAt"] = row["receivedAt"]
        if row.get("conflict"):
            node["conflictEventIds"].append(row["id"])
        if row["duplicate"]:
            node["duplicateCount"] += 1
        else:
            if node["firstHeardAt"] is None:
                node["firstHeardAt"] = row["receivedAt"]
            node["lastHeardAt"] = row["receivedAt"]
            node["lastHeardEventId"] = row["id"]
        path = event.get("reportedPath") or []
        for i in range(1, len(path)):
            a, b = normalize_station(path[i - 1]), normalize_station(path[i])
            link = links.setdefault((a, b), {"from": a, "to": b, "eventIds": [], "firstSeenAt": row["receivedAt"]})
            link["eventIds"].append(row["id"])
            link["lastSeenAt"] = row["receivedAt"]
            link["observer"] = adapters.get(row.get("sessionId")) or "unbekannt"
        if row["duplicate"]:
            continue
        message = event.get("messageId")
        if not event.get("bootId") and isinstance(message, str) and message.isdigit():
            # without a boot id a falling counter is ambiguous: reboot, 16-bit wrap or a late old packet
            previous = node.get("lastSeq")
            if previous is not None and int(message) < previous[0]:
                node.setdefault("seqResets", []).append(
                    {"fromSeq": previous[0], "fromEventId": previous[1], "toSeq": int(message), "toEventId": row["id"]})
            node["lastSeq"] = (int(message), row["id"])
        if event["kind"] == "heartbeat":
            node["lastHeartbeatAt"] = row["receivedAt"]
        if event["kind"] == "capabilities":
            node["capabilities"] = {"profileVersion": event["profileVersion"],
                                    "firmware": event.get("firmware"),
                                    "origin": event.get("origin", "device"),
                                    "eventId": row["id"], "receivedAt": row["receivedAt"],
                                    "modules": event["modules"]}
        if event.get("position"):
            pos = event["position"]
            node["reportedPositions"].append({
                "id": f"event-{row['id']}", "station": sid, "lat": pos["lat"], "lon": pos["lon"],
                "area": None, "source": "reported", "accuracyM": pos.get("accuracyM"),
                "observedAt": row["sourceTime"] if row["sourceTime"] is not None else row["receivedAt"],
                "observedAtQuality": row["timeQuality"] if row["sourceTime"] is not None else "receive-time",
                "recordedAt": row["receivedAt"], "eventId": row["id"], "note": ""})
        if event["kind"] != "telemetry":
            continue
        records = readings_of(event)
        if records and row["sourceTime"] is None:
            node["timeUnknownEventIds"].append(row["id"])
        if records and row["timeQuality"] == "ahead":
            node["aheadEventIds"].append(row["id"])
        for record in records:
            key = channel_key(record["module"], record["channel"])
            channel = node["channels"].setdefault(key, {"key": key, "module": record["module"],
                                                       "channel": record["channel"],
                                                       "lastReceived": None, "lastDated": None,
                                                       "units": []})
            sample = dict(record, eventId=row["id"], receivedAt=row["receivedAt"],
                          sourceTime=row["sourceTime"], timeQuality=row["timeQuality"])
            if record["unit"] not in channel["units"]:
                channel["units"].append(record["unit"])
            channel["lastReceived"] = sample
            if row["sourceTime"] is not None:
                prior = channel["lastDated"]
                if prior is None or row["sourceTime"] >= prior["sourceTime"]:
                    channel["lastDated"] = sample
            # "record lows" of the arrival delay per channel and unit: the earliest
            # receipt that was fresh on arrival for any age limit is always in this list
            if record["status"] == "ok" and row["sourceTime"] is not None:
                delay = max(0.0, row["receivedAt"] - row["sourceTime"])
                lows = node["usableLows"].setdefault((key, record["unit"]), [])
                if not lows or delay < lows[-1][1]:
                    lows.append((row["receivedAt"], delay))
    return acc


def first_usable_at(node, key, unit, max_age):
    """Earliest receipt at which channel ``key`` was fresh on arrival (or None)."""
    best = None
    for (k, u), lows in node["usableLows"].items():
        if k != key or (unit is not None and u != unit):
            continue
        for received, delay in lows:
            if delay <= max_age:
                best = received if best is None else min(best, received)
                break
    return best


def evaluate(run, versions, receipts, sessions, positions, at, alive_grace=10.0, accumulator=None):
    """Derive the complete knowledge state of a run as of ``at``.

    run:         {"id", "startedAt", "endedAt"}
    versions:    [{"version", "createdAt", "config"}] ascending
    receipts:    stored events with receivedAt/sourceTime/timeQuality/duplicate/conflict
    sessions:    capture sessions of the run
    positions:   manual/imported position observations
    accumulator: optional pre-folded receipts; the caller guarantees it holds exactly
                 the receipts visible at ``at``. It is read, never modified.
    """
    version = config_at(versions, at)
    config = version["config"]
    defaults = config["defaults"]
    expected = {s["id"]: s for s in config["expectedStations"]}
    start = run["startedAt"]
    end_at = at if run.get("endedAt") is None else min(at, run["endedAt"])
    covered, gaps = coverage(sessions, start, end_at, alive_grace)
    coverage_known = bool(sessions)
    adapters = {s["id"]: s.get("adapter") for s in sessions}
    if accumulator is None:
        accumulator = accumulate(new_accumulator(), [r for r in receipts if r["receivedAt"] <= at], adapters)
    stations = dict(accumulator["stations"])
    links, raw_ids = accumulator["links"], accumulator["rawIds"]
    for sid in expected:
        if sid not in stations:
            stations[sid] = _new_node(sid)

    # position knowledge as of `at`: only what had been recorded by then
    all_positions = [p for p in positions
                     if p["recordedAt"] <= at and (p["observedAt"] or p["recordedAt"]) <= at]
    location_rule = config.get("location") or {}
    position_max_age = location_rule.get("maxAgeS") or DEFAULT_POSITION_MAX_AGE_S

    hints = []

    def hint(rule, subject, trigger, threshold, evidence, open_info, step, since=None):
        hints.append({"rule": rule, "ruleVersion": RULE_VERSION, "subject": subject,
                      "trigger": trigger, "threshold": threshold, "evidence": evidence[-20:],
                      "openInfo": open_info, "step": step, "since": since})

    out_stations = []
    results = []
    for sid, node in sorted(stations.items()):
        expectation = expected.get(sid)
        if expectation:
            if expectation.get("expectedFrom") and parse_iso(expectation["expectedFrom"]) > at:
                expectation = dict(expectation, notYetDue=True)
        state = ("unexpected" if not expectation else
                 "never-heard" if node["lastHeardAt"] is None else "heard")
        silent_for = None if node["lastHeardAt"] is None else at - node["lastHeardAt"]
        # channels: expected ones first, then observed extras
        wanted = {channel_key(c["module"], c["channel"]): c for c in (expectation or {}).get("channels", [])}
        channel_out = []
        for key in list(wanted) + [k for k in node["channels"] if k not in wanted]:
            observed = node["channels"].get(key)
            spec = wanted.get(key)
            max_age = (spec or {}).get("maxAgeS") or defaults["maxAgeS"]
            descriptor = None
            if node["capabilities"]:
                for module in node["capabilities"]["modules"]:
                    for cap in module["channels"]:
                        if channel_key(module["module"], cap["channel"]) == key:
                            descriptor = dict(cap, moduleType=module["type"],
                                              profileVersion=node["capabilities"]["profileVersion"])
            dated = observed and observed["lastDated"]
            age = None if not dated else max(0.0, at - dated["sourceTime"])
            freshness = ("missing" if not observed else
                         "time-unknown" if not dated else
                         "fresh" if age <= max_age else "stale")
            channel_out.append({"key": key, "module": key.split("/", 1)[0],
                                "channel": key.split("/", 1)[1], "expected": spec is not None,
                                "expectedUnit": (spec or {}).get("unit"), "maxAgeS": max_age,
                                "maxAgeIsAssumption": (spec or {}).get("maxAgeS") is None and defaults["maxAgeIsAssumption"],
                                "lastReceived": observed and observed["lastReceived"],
                                "lastDated": dated or None, "ageS": age, "freshness": freshness,
                                "units": observed["units"] if observed else [],
                                "descriptor": descriptor})
        position_rows = sorted([p for p in all_positions if p["station"] == sid] + node["reportedPositions"],
                               key=lambda p: (p["observedAt"] or p["recordedAt"], p["recordedAt"]))
        position_rows = [p for p in position_rows if p["recordedAt"] <= at]
        position = None
        if position_rows:
            latest = position_rows[-1]
            observed_at = latest["observedAt"] or latest["recordedAt"]
            position = dict(latest, ageS=at - observed_at,
                            knowledge="current" if at - observed_at <= position_max_age else "outdated")
        entry = {"id": sid, "rawIds": sorted(raw_ids.get(sid, [])), "expected": bool(expectation),
                 "expectation": expectation, "state": state, "silentForS": silent_for,
                 "firstHeardAt": node["firstHeardAt"], "lastHeardAt": node["lastHeardAt"],
                 "lastHeardEventId": node["lastHeardEventId"], "lastReceiptAt": node["lastReceiptAt"],
                 "lastHeartbeatAt": node["lastHeartbeatAt"], "receiptCount": node["receiptCount"],
                 "duplicateCount": node["duplicateCount"], "conflictEventIds": node["conflictEventIds"],
                 "timeUnknownEventIds": node["timeUnknownEventIds"][-20:],
                 "channels": channel_out, "capabilities": node["capabilities"],
                 "position": position, "positionHistoryCount": len(position_rows)}

        # ---- hints
        silence = defaults["silenceS"]
        if expectation and not expectation.get("notYetDue"):
            if node["lastHeardAt"] is None:
                gap_note = (" Erfassungslücke im Lauf vorhanden." if gaps else "") + \
                           ("" if coverage_known else " Erfassungsabdeckung unbekannt.")
                hint("expected-silent", sid, "Erwartete Station wurde in diesem Lauf nie empfangen.",
                     None, [], "Ob die Station sendet oder nur nicht erfasst wurde, ist offen." + gap_note,
                     f"Stromversorgung und Kennung von {sid} am Gerät prüfen; danach im Protokoll nach {sid!r} suchen.",
                     since=start)
            elif silent_for > silence:
                hint("expected-silent", sid, f"Seit {round(silent_for)} s kein neuer Empfang.",
                     f"{silence:g} s", [node["lastHeardEventId"]],
                     "Ursache (Quelle, Funkweg oder Erfassung) ist offen.",
                     f"Letzten Empfang #{node['lastHeardEventId']} öffnen und Quelle {sid} vor Ort prüfen.",
                     since=node["lastHeardAt"])
        for channel in channel_out:
            if not channel["expected"]:
                continue
            last = channel["lastReceived"]
            if channel["freshness"] in ("missing", "stale"):
                evidence = [channel["lastDated"]["eventId"]] if channel["lastDated"] else []
                hint("channel-stale", f"{sid}:{channel['key']}",
                     "Kein Messwert empfangen." if channel["freshness"] == "missing"
                     else f"Letzter datierter Wert ist {round(channel['ageS'])} s alt.",
                     f"{channel['maxAgeS']:g} s" + (" (Arbeitsannahme)" if channel["maxAgeIsAssumption"] else ""),
                     evidence, "Ob der Sensor misst und nur die Übertragung fehlt, ist offen.",
                     f"Messkanal {channel['key']} an {sid} prüfen und letzten Beleg öffnen.",
                     since=channel["lastDated"]["sourceTime"] if channel["lastDated"] else start)
            if last and last["status"] != "ok":
                hint("channel-status", f"{sid}:{channel['key']}",
                     f"Station meldet Status {last['status']}.", None, [last["eventId"]],
                     "Ursache am Modul offen.", f"Modulanschluss {channel['key']} an {sid} prüfen.",
                     since=last["receivedAt"])
        if node["timeUnknownEventIds"]:
            hint("source-time-unknown", sid, "Messungen ohne verwertbare Quellzeit empfangen.", None,
                 node["timeUnknownEventIds"], "Datenalter dieser Messungen ist unbekannt.",
                 f"Zeitbasis der Firmware von {sid} klären (generatedAt mit UTC-Zeitzone).",
                 since=None)
        if node.get("seqResets"):
            last_reset = node["seqResets"][-1]
            hint("sequence-reset", sid,
                 f"Nachrichtenzähler fiel von {last_reset['fromSeq']} auf {last_reset['toSeq']} "
                 f"({len(node['seqResets'])}× in diesem Lauf).", None,
                 [e for r in node["seqResets"][-5:] for e in (r["fromEventId"], r["toEventId"])],
                 "Ohne Neustartkennung ist offen, ob die Quelle neu gestartet ist, der 16-Bit-Zähler übergelaufen ist "
                 "oder ein altes Paket verspätet ankam. Duplikaterkennung ist für diese Quelle nicht verfügbar.",
                 f"Beide Belege öffnen; Laufzeitkanal (z. B. sender/uptime) von {sid} vergleichen; "
                 "Firmware um eine Neustartkennung (bootId) ergänzen.")
        if node["aheadEventIds"]:
            hint("source-time-doubtful", sid,
                 f"Quellzeit liegt vor der Empfangszeit des Laptops (mehr als {FUTURE_TOLERANCE_S:g} s).",
                 f"{FUTURE_TOLERANCE_S:g}–{FUTURE_LIMIT_S:g} s Vorlauf", node["aheadEventIds"][-20:],
                 "Welche Uhr abweicht, ist offen. Datenalter wird auf 0 s begrenzt.",
                 f"Uhrzeit der Quelle {sid} und des Laptops vergleichen (NTP/GPS-Zeitbasis).")
        if node["conflictEventIds"]:
            hint("identity-conflict", sid, "Gleiche Nachrichtenkennung mit abweichendem Inhalt.", None,
                 node["conflictEventIds"], "Welche Nutzlast gilt, ist offen.",
                 "Beide Belege öffnen und Vergabe von bootId/messageId mit der Firmware klären.",
                 since=None)
        if len(entry["rawIds"]) > 1:
            hint("identity-conflict", f"{sid}:spelling", "Mehrere Schreibweisen derselben Kennung: "
                 + ", ".join(repr(r) for r in entry["rawIds"]), None, [],
                 "Ob es dieselbe Station ist, ist nicht bestätigt.",
                 "Kennung an den Geräten prüfen und Schreibweise in der Firmware vereinheitlichen.")
        if expectation and position and position["knowledge"] == "outdated":
            hint("position-outdated", sid,
                 f"Letzte Positionsangabe ({POSITION_SOURCE_LABELS[position['source']]}) ist {round(position['ageS'])} s alt.",
                 f"{position_max_age:g} s", [position["eventId"]] if position.get("eventId") else [],
                 "Ob die Station noch an diesem Ort steht, ist offen.",
                 f"Positionsangabe von {sid} mit ihrem Ursprung abgleichen und bei Bedarf neu erfassen.",
                 since=position["observedAt"] or position["recordedAt"])
        if not expectation:
            hint("unexpected-source", sid, "Quelle empfangen, aber nicht im Sollbestand.", None,
                 [node["lastHeardEventId"]] if node["lastHeardEventId"] else [],
                 "Zuordnung zu einer erwarteten Station offen.",
                 "Gerät identifizieren und Sollbestand ergänzen oder als Fremdquelle notieren.",
                 since=node["firstHeardAt"])

        # ---- success criteria
        if expectation:
            criteria = []
            for channel in channel_out:
                if not channel["expected"]:
                    continue
                window_start = at - channel["maxAgeS"]
                dated, last = channel["lastDated"], channel["lastReceived"]
                expected_unit = channel["expectedUnit"]
                label = f"Messkanal {channel['key']} ≤ {channel['maxAgeS']:g} s"
                if dated and dated["status"] == "ok" and channel["freshness"] == "fresh":
                    if expected_unit is not None and dated["unit"] != expected_unit:
                        criteria.append({"criterion": label, "outcome": "unknown",
                                         "reason": f"Einheit {dated['unit']!r} statt erwartet {expected_unit!r}",
                                         "evidence": [dated["eventId"]]})
                    elif expected_unit is None and dated["valueType"] == "numeric" and channel["descriptor"] is None and dated["unit"] is None:
                        criteria.append({"criterion": label, "outcome": "unknown",
                                         "reason": "Einheit und Beschreibung fehlen", "evidence": [dated["eventId"]]})
                    else:
                        criteria.append({"criterion": label, "outcome": "met",
                                         "reason": f"Wert {dated['value']} {dated['unit'] or ''} vor {round(channel['ageS'])} s",
                                         "evidence": [dated["eventId"]]})
                elif last and last["status"] == "ok" and last["sourceTime"] is None and last["receivedAt"] >= window_start:
                    criteria.append({"criterion": label, "outcome": "unknown",
                                     "reason": "Aktuelle Messung ohne verwertbare Quellzeit",
                                     "evidence": [last["eventId"]]})
                elif last and last["status"] != "ok" and last["receivedAt"] >= window_start:
                    criteria.append({"criterion": label, "outcome": "not_met",
                                     "reason": f"Station meldet {last['status']}", "evidence": [last["eventId"]]})
                else:
                    heard_in_window = node["lastHeardAt"] is not None and node["lastHeardAt"] >= window_start
                    uncertain_capture = (not coverage_known) or gap_overlaps(gaps, window_start, at, at)
                    if not heard_in_window and uncertain_capture:
                        criteria.append({"criterion": label, "outcome": "unknown",
                                         "reason": "Kein Wert im Zeitfenster, Erfassung in diesem Fenster nicht belegt",
                                         "evidence": []})
                    else:
                        reason = ("Station empfangen, aber kein frischer Wert dieses Kanals"
                                  if heard_in_window else "Kein frischer Wert trotz belegter Erfassung")
                        criteria.append({"criterion": label, "outcome": "not_met", "reason": reason,
                                         "evidence": [dated["eventId"]] if dated else []})
            if location_rule.get("required"):
                label = "Position" + (f" ≤ {location_rule['maxAccuracyM']:g} m" if location_rule.get("maxAccuracyM") else "")
                if not position:
                    criteria.append({"criterion": label, "outcome": "not_met", "reason": "Keine Position bekannt", "evidence": []})
                elif position["knowledge"] != "current":
                    criteria.append({"criterion": label, "outcome": "not_met",
                                     "reason": f"Position {round(position['ageS'])} s alt", "evidence": []})
                elif location_rule.get("maxAccuracyM") is not None and position.get("accuracyM") is None:
                    criteria.append({"criterion": label, "outcome": "unknown",
                                     "reason": "Genauigkeit der Position unbekannt", "evidence": []})
                elif location_rule.get("maxAccuracyM") is not None and position["accuracyM"] > location_rule["maxAccuracyM"]:
                    criteria.append({"criterion": label, "outcome": "not_met",
                                     "reason": f"Genauigkeit {position['accuracyM']:g} m", "evidence": []})
                else:
                    criteria.append({"criterion": label, "outcome": "met",
                                     "reason": f"Quelle: {POSITION_SOURCE_LABELS[position['source']]}",
                                     "evidence": [position["eventId"]] if position.get("eventId") else []})
            if not criteria:
                heard = node["lastHeardAt"] is not None and at - node["lastHeardAt"] <= defaults["maxAgeS"]
                criteria.append({"criterion": "Keine Messkanäle gefordert: Empfang ≤ "
                                 f"{defaults['maxAgeS']:g} s", "outcome": "met" if heard else
                                 ("unknown" if (not coverage_known or gap_overlaps(gaps, at - defaults["maxAgeS"], at, at)) else "not_met"),
                                 "reason": "Nur Empfangsnachweis, keine Messgröße vereinbart",
                                 "evidence": [node["lastHeardEventId"]] if node["lastHeardEventId"] else []})
            outcomes = {c["outcome"] for c in criteria}
            overall = "not_met" if "not_met" in outcomes else "unknown" if "unknown" in outcomes else "met"
            # earliest instant at which every required channel had arrived fresh at least once
            # (approximation: the channels need not have been fresh simultaneously)
            first_usable = None
            needed = [(channel_key(c["module"], c["channel"]), c.get("unit"), c.get("maxAgeS") or defaults["maxAgeS"])
                      for c in expectation.get("channels", [])]
            times = [first_usable_at(node, key, unit, max_age) for key, unit, max_age in needed]
            if needed and all(t is not None and t <= at for t in times):
                first_usable = max(times)
            entry["result"] = {"outcome": overall, "criteria": criteria, "firstUsableAt": first_usable}
            results.append((sid, overall, first_usable))
        else:
            entry["result"] = None
        out_stations.append(entry)

    for gap in gaps:
        gap_end = gap["end"] if gap["end"] is not None else end_at
        if gap_end - gap["start"] < 1:
            continue
        hint("capture-gap", f"gap@{round(gap['start'])}",
             "Erfassung nicht belegt" + (" (dauert an)" if gap["end"] is None else ""),
             None, [], "Ob in dieser Zeit Daten gesendet wurden, ist unbekannt.",
             "USB-Verbindung und Aufnahmefenster prüfen; Lücke im Übergabebericht vermerken.",
             since=gap["start"])

    link_max_age = defaults["silenceS"]
    out_links = []
    for link in links.values():
        current = at - link["lastSeenAt"] <= link_max_age
        out_links.append(dict(link, eventIds=link["eventIds"][-50:], evidenceCount=len(link["eventIds"]),
                              current=current))
        if not current:
            hint("link-historical", f"{link['from']}->{link['to']}",
                 f"Letzter Verbindungsbeleg vor {round(at - link['lastSeenAt'])} s.", f"{link_max_age:g} s",
                 link["eventIds"][-5:], "Ob die Verbindung aktuell nutzbar ist, ist nicht belegt.",
                 "Zugehörige Empfangsereignisse öffnen; aktuelle Erreichbarkeit nur mit neuem Beleg annehmen.",
                 since=link["lastSeenAt"])

    met = sum(1 for _, o, _ in results if o == "met")
    not_met = sum(1 for _, o, _ in results if o == "not_met")
    unknown = sum(1 for _, o, _ in results if o == "unknown")
    usable_times = [t for _, _, t in results if t is not None]
    acceptance = config.get("acceptanceAt")
    result = {"at": at, "criteriaVersion": version["version"], "denominator": len(results),
              "met": met, "notMet": not_met, "unknown": unknown,
              "complete": bool(results) and met == len(results),
              "unexpected": [s["id"] for s in out_stations if s["state"] == "unexpected"],
              "firstUsableAt": min(usable_times) if usable_times else None,
              "allUsableAt": max(usable_times) if results and len(usable_times) == len(results) else None,
              "acceptanceAt": parse_iso(acceptance) if acceptance else None,
              "effort": config.get("effort")}

    return {"ruleVersion": RULE_VERSION, "at": at, "configVersion": version["version"],
            "config": config,
            "capture": {"coverageKnown": coverage_known, "covered": covered, "gaps": gaps},
            "stations": out_stations, "links": out_links, "hints": hints, "result": result}
