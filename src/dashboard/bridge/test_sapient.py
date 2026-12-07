"""Tests for the SAPIENT output: framing, identifiers, mapping, validation and the TCP session.

Run:  python3 -m unittest discover -s src/dashboard/bridge -p "test_sapient.py"
"""
import os
import sys
import time
import unittest
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from google.protobuf import json_format   # noqa: E402

import sapient   # noqa: E402
from test_dmm import Dmm   # noqa: E402


def unit(uid, role, **kw):
    base = {"id": uid, "role": role, "type": {"GS": "GND STN", "RELAY": "GND RELAY", "BALLOON": "BLN RELAY", "UAV": "UAV"}[role],
            "lat": 52.0, "lon": 13.0, "alt_agl_m": 6, "battery": 80, "status": "OK", "issue": "", "band": "868",
            "rssi_dbm": -90, "loss_pct": 0.0, "via": ["GS-1", uid], "speed_ms": 0, "heading_deg": 0, "fix": "GPS", "epe_m": 5,
            "cov_radius_m": 2500 if role != "UAV" else None, "last_seen": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())}
    base.update(kw)
    return base


def mesh(sim=True, **kw):
    m = {"sim": sim, "units": [
        unit("GS-1", "GS", battery=None, via=["GS-1"], lat=51.994, lon=12.873),
        unit("R-2", "RELAY", battery=19, status="DEGRADED", issue="LOW BATT", lat=51.991, lon=12.975),
        unit("B-1", "BALLOON", alt_agl_m=300, cov_radius_m=5500, lat=52.017, lon=12.923),
        unit("R-4", "RELAY", status="LOST", issue="LOST", lat=52.074, lon=13.074),
        unit("UAV-1", "UAV", via=["GS-1", "B-1", "UAV-1"], alt_agl_m=120, speed_ms=38, heading_deg=90, lat=52.012, lon=12.894),
    ], "alarms": [
        {"key": "lost:R-4", "sev": "bad", "text": "R-4 LOST", "since": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "unit": "R-4"},
        {"key": "deg:R-2:LOW BATT", "sev": "warn", "text": "R-2 LOW BATT", "since": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "unit": "R-2"},
        {"key": "jam", "sev": "bad", "text": "RF JAMMING ACTIVE", "since": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())},
    ], "jammers": [{"id": "JAM-1", "lat": 52.017, "lon": 13.021, "radius_m": 2382}]}
    m.update(kw)
    return m


class Framing(unittest.TestCase):
    def test_length_prefix_is_four_bytes_little_endian(self):
        msg = sapient.registration(unit("R-1", "RELAY"), sim=False)
        data = sapient.frame(msg)
        self.assertEqual(int.from_bytes(data[:4], "little"), len(data) - 4)
        self.assertEqual(data[4:], msg.SerializeToString())

    def test_deframer_handles_split_and_joined_frames(self):
        a, b = sapient.registration(unit("R-1", "RELAY"), False), sapient.status_report(unit("R-1", "RELAY"), False)
        stream = sapient.frame(a) + sapient.frame(b)
        d, got = sapient.Deframer(), []
        for i in range(0, len(stream), 7):          # arrives in arbitrary pieces
            got += d.feed(stream[i:i + 7])
        self.assertEqual([m.WhichOneof("content") for m in got], ["registration", "status_report"])
        self.assertEqual(got[0], a)
        self.assertEqual(sapient.Deframer().feed(stream), [a, b])

    def test_oversized_frame_is_refused(self):
        with self.assertRaises(ValueError):
            sapient.Deframer().feed((sapient.MAX_FRAME + 1).to_bytes(4, "little"))


class Identifiers(unittest.TestCase):
    def test_ulid_format_and_order(self):
        ids = [sapient.ulid() for _ in range(200)]
        for i in ids:
            self.assertRegex(i, r"^[0-7][0-9A-HJKMNP-TV-Z]{25}$")
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(set(ids)), len(ids))

    def test_node_uuid_is_stable_and_separates_sim_from_live(self):
        self.assertEqual(sapient.node_uuid("R-1", True), sapient.node_uuid("R-1", True))
        self.assertNotEqual(sapient.node_uuid("R-1", True), sapient.node_uuid("R-1", False))
        self.assertNotEqual(sapient.node_uuid("R-1", True), sapient.node_uuid("R-2", True))
        uuid.UUID(sapient.node_uuid("R-1", True))


class Mapping(unittest.TestCase):
    def test_every_message_passes_the_official_field_rules(self):
        for m in sapient.build_messages(mesh()):
            self.assertEqual(sapient.validate(m), [], m.WhichOneof("content"))

    def test_registration_per_role(self):
        gs = sapient.registration(unit("GS-1", "GS"), True).registration
        bln = sapient.registration(unit("B-1", "BALLOON"), True).registration
        T = sapient.Registration
        self.assertEqual([d.node_type for d in gs.node_definition], [T.NODE_TYPE_OTHER])
        self.assertEqual([d.node_type for d in bln.node_definition], [T.NODE_TYPE_OTHER, T.NODE_TYPE_MOBILE_NODE])
        self.assertEqual(gs.icd_version, "BSI Flex 335 v2.0")
        self.assertEqual(gs.status_definition.status_interval.value, 1.0)
        self.assertEqual(len(gs.mode_definition[0].task.command), 0)
        self.assertEqual(bln.mode_definition[0].task.command[0].type, T.COMMAND_TYPE_MOVE_TO)
        self.assertTrue(bln.short_name.startswith("SIM-"))
        self.assertFalse(sapient.registration(unit("B-1", "BALLOON"), False).registration.short_name.startswith("SIM"))

    def test_status_report_fields(self):
        m = sapient.status_report(unit("R-2", "RELAY", battery=19, status="DEGRADED", issue="LOW BATT", lat=51.5, lon=12.5), True)
        sr = m.status_report
        self.assertEqual((sr.node_location.x, sr.node_location.y), (12.5, 51.5))        # x = longitude, y = latitude
        self.assertFalse(sr.node_location.HasField("z"))                               # AGL is not put into z
        self.assertEqual(sr.node_location.coordinate_system, sapient.LATLNG)
        self.assertEqual(sr.node_location.datum, sapient.WGS84)
        self.assertEqual(sr.system, sapient.StatusReport.SYSTEM_WARNING)
        self.assertEqual((sr.power.level, sr.power.source), (19, sapient.StatusReport.POWERSOURCE_INTERNAL_BATTERY))
        self.assertEqual(len(sr.coverage[0].location_list.locations), 16)
        self.assertTrue(any("LOW BATTERY" in s.status_value for s in sr.status))
        self.assertTrue(any(s.status_value == "HEIGHT_AGL_M=6" for s in sr.status))
        self.assertIn("SIMULATED", m.additional_information)
        gs = sapient.status_report(unit("GS-1", "GS", battery=None), False)
        self.assertEqual(gs.status_report.power.source, sapient.StatusReport.POWERSOURCE_MAINS)
        self.assertFalse(gs.status_report.power.HasField("level"))
        self.assertEqual(gs.additional_information, "")

    def test_coverage_circle_has_the_right_radius(self):
        sr = sapient.status_report(unit("B-1", "BALLOON", cov_radius_m=5500, lat=52.0, lon=13.0), False).status_report
        north = sr.coverage[0].location_list.locations[0]
        self.assertAlmostEqual((north.y - 52.0) * 110540.0, 5500, delta=1)
        self.assertAlmostEqual(north.x, 13.0, places=6)

    def test_uav_is_a_detection_from_the_node_that_relays_it(self):
        msgs = sapient.build_messages(mesh())
        det = [m for m in msgs if m.WhichOneof("content") == "detection_report"]
        self.assertEqual(len(det), 1)
        self.assertEqual(det[0].node_id, sapient.node_uuid("B-1", True))
        d = det[0].detection_report
        self.assertEqual(d.id, "SIM-UAV-1")
        self.assertAlmostEqual(d.enu_velocity.east_rate, 38, places=3)
        self.assertAlmostEqual(d.enu_velocity.north_rate, 0, places=3)
        self.assertIn(("affiliation", "friendly"), [(o.type, o.value) for o in d.object_info])
        state = {}
        first = [m.detection_report.object_id for m in sapient.build_messages(mesh(), state) if m.WhichOneof("content") == "detection_report"]
        again = [m.detection_report.object_id for m in sapient.build_messages(mesh(), state) if m.WhichOneof("content") == "detection_report"]
        self.assertEqual(first, again)              # one object ID per UAV for the life of the track

    def test_lost_node_is_silent_and_raises_an_alert_from_the_ground_station(self):
        msgs = sapient.build_messages(mesh())
        senders = {m.node_id for m in msgs if m.WhichOneof("content") in ("registration", "status_report")}
        self.assertNotIn(sapient.node_uuid("R-4", True), senders)
        alerts = {m.alert.description: m for m in msgs if m.WhichOneof("content") == "alert"}
        self.assertEqual(alerts["SIM: R-4 LOST"].node_id, sapient.node_uuid("GS-1", True))
        self.assertEqual(alerts["SIM: R-4 LOST"].alert.alert_type, sapient.Alert.ALERT_TYPE_CRITICAL)
        self.assertEqual(alerts["SIM: R-2 LOW BATT"].node_id, sapient.node_uuid("R-2", True))
        self.assertAlmostEqual(alerts["SIM: RF JAMMING ACTIVE"].alert.location.x, 13.021)

    def test_order_registration_first(self):
        kinds = [m.WhichOneof("content") for m in sapient.build_messages(mesh())]
        last_reg = max(i for i, k in enumerate(kinds) if k == "registration")
        self.assertTrue(all(k == "registration" for k in kinds[:last_reg + 1]))

    def test_json_mapping_round_trips(self):
        for m in sapient.build_messages(mesh()):
            again = json_format.ParseDict(sapient.to_json(m), sapient.SapientMessage())
            self.assertEqual(again, m)

    def test_validator_catches_missing_and_malformed_fields(self):
        m = sapient.status_report(unit("R-1", "RELAY"), False)
        m.status_report.ClearField("mode")
        m.status_report.report_id = "not-a-ulid"
        m.node_id = "not-a-uuid"
        text = " | ".join(sapient.validate(m))
        self.assertIn("mode: mandatory field missing", text)
        self.assertIn("not a ULID", text)
        self.assertIn("not a UUID", text)
        self.assertIn("one of", " | ".join(sapient.validate(sapient.SapientMessage(node_id=str(uuid.uuid4())))))


class Session(unittest.TestCase):
    """The client against the local test DMM: register, get acked, report, take a task."""

    def run_session(self, m, seconds=3.0, task=False):
        dmm = Dmm(0, send_task=task, quiet=True)
        logs = []
        client = sapient.SapientClient("127.0.0.1", dmm.port, log=logs.append)
        try:
            end = time.time() + seconds
            while time.time() < end:
                client.update(m)
                time.sleep(0.25)
            status = client.status()
        finally:
            client.close()
            time.sleep(0.3)
            dmm.close()
        return dmm, status, logs

    def test_simulated_data_is_not_sent_without_the_override(self):
        dmm, status, _ = self.run_session(mesh(sim=True), seconds=0.8)
        self.assertEqual(status["state"], "BLOCKED")
        self.assertEqual(dmm.messages, [])

    def test_register_report_alert(self):
        dmm, status, _ = self.run_session(mesh(sim=True, sim_override=True))
        self.assertEqual(dmm.problems, [])
        self.assertEqual(status["state"], "UP")
        self.assertEqual((status["nodes_up"], status["nodes"]), (3, 3))          # GS-1, R-2, B-1; R-4 is lost
        self.assertEqual(len(dmm.nodes), 3)
        for k in ("registration", "status_report", "detection_report", "alert"):
            self.assertGreater(dmm.counts.get(k, 0), 0, k)
        self.assertEqual(dmm.counts["registration"], 3)
        self.assertEqual(dmm.counts["alert"], 3)                                 # raised once each, not every second
        infos = [m.status_report.info for m in dmm.messages if m.WhichOneof("content") == "status_report" and m.node_id == sapient.node_uuid("B-1", True)]
        self.assertEqual(infos[0], sapient.StatusReport.INFO_NEW)
        self.assertIn(sapient.StatusReport.INFO_UNCHANGED, infos[1:])
        self.assertIn(sapient.StatusReport.SYSTEM_GOODBYE, [m.status_report.system for m in dmm.messages if m.WhichOneof("content") == "status_report"])

    def test_alert_is_cleared_when_the_alarm_goes(self):
        dmm = Dmm(0, quiet=True)
        client = sapient.SapientClient("127.0.0.1", dmm.port, log=lambda *_: None)
        try:
            m = mesh(sim=False)
            for _ in range(8):
                client.update(m); time.sleep(0.25)
            m["alarms"] = [a for a in m["alarms"] if a["key"] != "jam"]
            for _ in range(6):
                client.update(m); time.sleep(0.25)
        finally:
            client.close(); time.sleep(0.3); dmm.close()
        jam = [m.alert for m in dmm.messages if m.WhichOneof("content") == "alert" and "JAMMING" in m.alert.description]
        self.assertEqual([a.status for a in jam], [sapient.Alert.ALERT_STATUS_ACTIVE, sapient.Alert.ALERT_STATUS_CLEAR])
        self.assertEqual(jam[0].alert_id, jam[1].alert_id)
        self.assertEqual(dmm.problems, [])

    def test_move_to_task_is_acked_and_exposed(self):
        dmm, status, logs = self.run_session(mesh(sim=False), seconds=4.0, task=True)
        self.assertEqual(dmm.problems, [])
        self.assertEqual([a.task_status for a in dmm.task_acks], [sapient.TaskAck.TASK_STATUS_ACCEPTED])
        self.assertEqual(len(status["tasks"]), 1)
        t = status["tasks"][0]
        self.assertEqual((t["command"], t["accepted"]), ("move_to", True))
        self.assertAlmostEqual(t["lat"], 52.05); self.assertAlmostEqual(t["lon"], 13.10)
        self.assertIn(t["unit"], ("R-2", "B-1"))


if __name__ == "__main__":
    unittest.main()
