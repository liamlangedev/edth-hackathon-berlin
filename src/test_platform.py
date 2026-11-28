"""Acceptance tests for the phases in docs/claude-implementation-handoff.md.

Every test uses a temporary database, synthetic inputs and explicit times.
Synthetic inputs prove software behaviour only; they are no hardware evidence.
"""
import concurrent.futures
from contextlib import closing
import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import domain
import server
import store as store_module
import wind
from domain import iso
from server import Handler, ThreadingHTTPServer
from store import Conflict, Store

SRC = Path(__file__).resolve().parent
SAMPLE = SRC.parent / "data" / "wind-forecast-sample.json"


def telemetry(node, message=None, at=None, readings=None, boot="b1", version=1, **extra):
    event = {"schemaVersion": version, "kind": "telemetry", "nodeId": node, "bootId": boot,
             "readings": readings if readings is not None else [{"name": "temperature", "unit": "°C", "value": 20.5}]}
    if message is not None:
        event["messageId"] = str(message)
    if at is not None:
        event["generatedAt"] = iso(at)
    event.update(extra)
    return event


def heartbeat(node, message=None, boot="b1"):
    event = {"schemaVersion": 1, "kind": "heartbeat", "nodeId": node, "bootId": boot}
    if message is not None:
        event["messageId"] = str(message)
    return event


def station_map(summary):
    return {s["id"]: s for s in summary["stations"]}


def channel(summary, sid, key):
    return next(c for c in station_map(summary)[sid]["channels"] if c["key"] == key)


def strip_ids(value):
    """Remove storage identities so two databases can be compared by meaning."""
    volatile = {"id", "eventId", "eventIds", "lastHeardEventId", "conflictEventIds", "timeUnknownEventIds",
                "evidence", "sessionId", "runId", "lifecycle", "createdAt"}
    if isinstance(value, dict):
        return {k: strip_ids(v) for k, v in value.items() if k not in volatile}
    if isinstance(value, list):
        return [strip_ids(v) for v in value]
    return value


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.path = Path(self.temp.name) / "lab.sqlite3"
        self.store = Store(self.path)
        self.T = time.time() - 20000

    def tearDown(self):
        self.temp.cleanup()

    def run_with(self, stations, now=None, **config):
        config = dict({"expectedStations": stations}, **config)
        return self.store.create_run({"name": "Testlauf", "purpose": "Abnahme", "config": config},
                                     now=self.T if now is None else now)["id"]

    def session(self, run_id, at, adapter="usb-test"):
        return self.store.start_session({"adapter": adapter, "runId": run_id}, now=at)["id"]

    def send(self, event, at, session=None, **envelope):
        body = dict(event, **envelope)
        if session is not None:
            body["sessionId"] = session
        return self.store.append(body, now=at)


class HttpBase(Base):
    def setUp(self):
        super().setUp()
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.http.store = self.store
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.http.server_port}"

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
        super().tearDown()

    def call(self, path, body=None, raw=None, headers=None):
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        request = urllib.request.Request(self.url + path, data=data,
                                         headers={"Content-Type": "application/json", **(headers or {})})
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = response.read()
            kind = response.headers.get_content_type()
        return json.loads(payload) if kind == "application/json" else payload.decode()

    def status_of(self, path, body=None, raw=None):
        try:
            self.call(path, body, raw)
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())
        return 200, None


# ---------------------------------------------------------------------- Phase 1
class Phase1RunsAndInventory(Base):
    def test_three_expected_stations_survive_2001_events_and_restart(self):
        run = self.run_with([{"id": "A"}, {"id": "B"}, {"id": "C"}])
        sid = self.session(run, self.T)
        self.send(telemetry("B", 1, self.T + 1), self.T + 1, sid)
        for i in range(2001):
            t = self.T + 2 + i * 0.05
            self.send(telemetry("C", i, t), t, sid)
        self.send(telemetry("D", 1, self.T + 120), self.T + 120, sid)
        window = self.store.events(2000)
        self.assertNotIn("B", {row["event"].get("nodeId") for row in window},
                         "precondition: B lies outside the legacy 2,000 event window")
        restarted = Store(self.path)  # service restart
        summary = restarted.summary(run, at=self.T + 130, now=self.T + 130)
        stations = station_map(summary)
        self.assertEqual(stations["A"]["state"], "never-heard")
        self.assertEqual(stations["B"]["state"], "heard")
        self.assertEqual(stations["B"]["receiptCount"], 1)
        self.assertEqual(stations["C"]["receiptCount"], 2001)
        self.assertEqual(stations["D"]["state"], "unexpected")
        self.assertFalse(stations["D"]["expected"])
        self.assertIn("D", summary["result"]["unexpected"])
        self.assertEqual(summary["eventCount"], 2003)
        # restart closed the orphaned capture session at its last proof of life
        session = restarted.sessions(run)[0]
        self.assertIsNotNone(session["endedAt"])
        self.assertIn("neu gestartet", session["endReason"])

    def make_schema1(self):
        legacy = Path(self.temp.name) / "legacy.sqlite3"
        with closing(sqlite3.connect(legacy)) as db, db:
            db.executescript("""
                CREATE TABLE events (id INTEGER PRIMARY KEY, received REAL NOT NULL, payload TEXT NOT NULL,
                                     duplicate INTEGER NOT NULL, identity TEXT);
                CREATE INDEX event_identity ON events(identity);
                CREATE TABLE work (id INTEGER PRIMARY KEY, version INTEGER NOT NULL, payload TEXT NOT NULL);
            """)
            rows = [
                (self.T + 1, telemetry("node", 1, self.T), 0, json.dumps(["node", "b1", "1"])),
                (self.T + 2, heartbeat("node", 1), 1, json.dumps(["node", "b1", "1"])),
                (self.T + 3, telemetry("node ", None, None), 0, None),
                (self.T + 4, {"schemaVersion": 1, "kind": "raw", "raw": "garbage", "parserError": "x"}, 0, None),
            ]
            for received, payload, duplicate, identity in rows:
                db.execute("INSERT INTO events(received,payload,duplicate,identity) VALUES(?,?,?,?)",
                           (received, json.dumps(payload), duplicate, identity))
            db.execute("INSERT INTO work(version,payload) VALUES(1,?)",
                       (json.dumps({"title": "Alt", "kind": "task", "status": "open", "owner": "", "notes": ""}),))
        return legacy

    def test_schema1_migration_with_backup_history_and_idempotence(self):
        legacy = self.make_schema1()
        migrated = Store(legacy)
        self.assertEqual(migrated.migration_report["from"], 1)
        backup = Path(migrated.migration_report["backup"])
        self.assertTrue(backup.is_file())
        with closing(sqlite3.connect(backup)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 4)
        runs = migrated.runs()
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["mode"], "historical")
        events = migrated.run_events(runs[0]["id"])
        self.assertEqual([e["id"] for e in events], [1, 2, 3, 4])
        self.assertEqual(events[3]["event"]["raw"], "garbage")  # raw data stays retrievable
        self.assertTrue(all(e["origin"] == "legacy" for e in events))
        self.assertEqual(events[2]["timeQuality"], "unknown")
        # heartbeat and telemetry with the same id: old row was "duplicate", now visible as conflict
        self.assertTrue(events[1]["conflict"])
        summary = migrated.summary(runs[0]["id"], at=self.T + 10, now=self.T + 10)
        node = station_map(summary)["node"]
        self.assertEqual(node["rawIds"], ["node", "node "])
        self.assertIn(("identity-conflict", "node:spelling"), {(h["rule"], h["subject"]) for h in summary["hints"]})
        self.assertFalse(summary["capture"]["coverageKnown"])
        self.assertEqual(migrated.work()[0]["title"], "Alt")
        # second and third start: no new run, ids unchanged, no further backup
        again = Store(legacy)
        self.assertEqual(again.migration_report["backup"], None)
        self.assertEqual([r["id"] for r in again.runs()], [runs[0]["id"]])
        self.assertEqual([e["id"] for e in again.run_events(runs[0]["id"])], [1, 2, 3, 4])

    def test_interrupted_migration_leaves_schema1_intact(self):
        legacy = self.make_schema1()

        def fail():
            raise RuntimeError("simulated power loss")
        store_module._MIGRATION_FAULT = fail
        try:
            with self.assertRaises(RuntimeError):
                Store(legacy)
        finally:
            store_module._MIGRATION_FAULT = None
        with closing(sqlite3.connect(legacy)) as db, db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            columns = {r[1] for r in db.execute("PRAGMA table_info(events)")}
        self.assertNotIn("runs", tables)
        self.assertNotIn("run_id", columns)
        recovered = Store(legacy)
        self.assertEqual(len(recovered.runs()), 1)
        self.assertEqual(len(recovered.run_events(recovered.runs()[0]["id"])), 4)

    def test_expectation_correction_is_versioned_and_conflict_checked(self):
        run = self.run_with([{"id": "A"}])
        update = {"config": {"expectedStations": [{"id": "A"}, {"id": "B", "role": "Relais"}]},
                  "reason": "B nachträglich aufgebaut", "author": "Jan", "baseVersion": 1}
        self.assertEqual(self.store.update_config(run, update, now=self.T + 50)["version"], 2)
        with self.assertRaises(Conflict):
            self.store.update_config(run, update, now=self.T + 60)
        before = self.store.summary(run, at=self.T + 10, now=self.T + 100)
        after = self.store.summary(run, at=self.T + 60, now=self.T + 100)
        self.assertEqual(set(station_map(before)), {"A"})
        self.assertEqual(set(station_map(after)), {"A", "B"})
        self.assertEqual(before["configVersion"], 1)
        versions = self.store.config_versions(run)
        self.assertEqual(versions[1]["reason"], "B nachträglich aufgebaut")
        self.assertEqual(len(versions[0]["config"]["expectedStations"]), 1)

    def test_invalid_config_is_rejected(self):
        for config in ({"expectedStations": [{"id": "A"}, {"id": "A "}]},
                       {"expectedStations": [{"id": "A", "channels": [{"channel": "t", "maxAgeS": -1}]}]},
                       {"defaults": {"maxAgeS": 0}}):
            with self.assertRaises(ValueError):
                self.store.create_run({"name": "x", "config": config})


# ---------------------------------------------------------------------- Phase 2
class Phase2Capture(HttpBase):
    def test_capture_id_retry_conflict_and_two_real_receptions(self):
        run = self.run_with([{"id": "S"}])
        sid = self.session(run, self.T)
        event = telemetry("S", 7, self.T + 1)
        first = self.send(event, self.T + 1, sid, captureId="cap:1")
        retry = self.send(event, self.T + 2, sid, captureId="cap:1")
        self.assertEqual(retry["id"], first["id"])
        self.assertTrue(retry["replayed"])
        with self.assertRaises(Conflict):
            self.send(dict(event, readings=[]), self.T + 3, sid, captureId="cap:1")
        second_reception = self.send(event, self.T + 4, sid, captureId="cap:2")
        self.assertNotEqual(second_reception["id"], first["id"])
        self.assertTrue(second_reception["duplicate"])
        self.assertEqual(len(self.store.run_events(run)), 2)
        summary = self.store.summary(run, at=self.T + 5, now=self.T + 5)
        node = station_map(summary)["S"]
        self.assertEqual(node["lastHeardAt"], self.T + 1, "a relayed copy must not rejuvenate the source")
        self.assertEqual(node["lastReceiptAt"], self.T + 4)

    def test_concurrent_retries_of_one_capture_id_store_once(self):
        run = self.run_with([{"id": "S"}])
        sid = self.session(run, time.time())
        body = dict(telemetry("S", 1), sessionId=sid, captureId="cap:race")
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            rows = list(pool.map(lambda _: self.store.append(dict(body)), range(16)))
        self.assertEqual(len({r["id"] for r in rows}), 1)
        self.assertEqual(len(self.store.run_events(run)), 1)

    def test_same_identity_different_kind_is_a_visible_conflict(self):
        run = self.run_with([{"id": "S"}])
        self.send(telemetry("S", 1, self.T + 1), self.T + 1, runId=run)
        row = self.send(heartbeat("S", 1), self.T + 2, runId=run)
        self.assertFalse(row["duplicate"])
        self.assertTrue(row["conflict"])
        summary = self.store.summary(run, at=self.T + 3, now=self.T + 3)
        self.assertIn(("identity-conflict", "S"), {(h["rule"], h["subject"]) for h in summary["hints"]})

    def test_database_write_failure_returns_503_and_retry_stores_once(self):
        run = self.run_with([{"id": "S"}])
        sid = self.session(run, time.time())
        body = dict(telemetry("S", 1), sessionId=sid, captureId="cap:db")
        real = self.store.connect

        class FailingWrites:
            """Connection proxy whose event INSERT fails like a full or broken disk."""
            def __init__(self, db):
                self.db = db

            def execute(self, sql, *args):
                if sql.lstrip().startswith("INSERT INTO events"):
                    raise sqlite3.OperationalError("disk I/O error")
                return self.db.execute(sql, *args)

            def __getattr__(self, name):
                return getattr(self.db, name)

        with mock.patch.object(self.store, "connect", side_effect=lambda: FailingWrites(real())):
            code, error = self.status_of("/api/events", body)
        self.assertEqual(code, 503)
        self.assertIn("not acknowledged", error["error"])
        self.assertEqual(self.store.run_events(run), [])
        stored = self.call("/api/events", body)
        again = self.call("/api/events", body)  # response lost after commit -> client retries
        self.assertEqual(stored["id"], again["id"])
        self.assertEqual(stored["event"]["readings"], body["readings"])
        self.assertEqual(len(self.store.run_events(run)), 1)

    def test_second_window_cannot_capture_the_same_adapter(self):
        run = self.run_with([{"id": "S"}])
        now = time.time()
        self.store.start_session({"adapter": "COM7", "runId": run}, now=now)
        with self.assertRaises(Conflict):
            self.store.start_session({"adapter": "COM7", "runId": run}, now=now + 2)
        later = self.store.start_session({"adapter": "COM7", "runId": run}, now=now + 60)
        sessions = self.store.sessions(run)
        self.assertEqual(sessions[0]["endReason"], "Ohne Lebenszeichen abgelaufen")
        self.assertIsNone(later["endedAt"])

    def test_capture_gap_is_derived_and_blocks_all_clear(self):
        run = self.run_with([{"id": "S", "channels": [{"channel": "temperature", "unit": "°C", "maxAgeS": 10}]}])
        sid = self.session(run, self.T)
        self.send(telemetry("S", 1, self.T + 5), self.T + 5, sid)
        self.store.end_session(sid, {"reason": "USB getrennt"}, now=self.T + 10)
        summary = self.store.summary(run, at=self.T + 40, now=self.T + 40)
        self.assertEqual(summary["capture"]["gaps"], [{"start": self.T + 10, "end": None}])
        criterion = station_map(summary)["S"]["result"]["criteria"][0]
        self.assertEqual(criterion["outcome"], "unknown")
        self.assertIn("Erfassung", criterion["reason"])
        self.assertIn("capture-gap", {h["rule"] for h in summary["hints"]})
        sid2 = self.session(run, self.T + 50)
        self.send(telemetry("S", 2, self.T + 51), self.T + 51, sid2)
        later = self.store.summary(run, at=self.T + 55, now=self.T + 55)
        self.assertEqual(later["capture"]["gaps"], [{"start": self.T + 10, "end": self.T + 50}])

    def test_compact_iso_time_is_normalised_for_the_browser(self):
        run = self.run_with([{"id": "S"}])
        stamp = time.strftime("%Y%m%dT%H%M%S+0000", time.gmtime(time.time() - 3))
        row = self.call("/api/events", dict(telemetry("S", 1), generatedAt=stamp, runId=run))
        self.assertIsInstance(row["sourceTime"], float)
        self.assertEqual(row["timeQuality"], "reported")

    def test_host_receive_time_is_kept_separate_from_storage_time(self):
        run = self.run_with([{"id": "S"}])
        now = time.time()
        row = self.store.append(dict(telemetry("S", 1), runId=run, hostReceivedAt=now - 2), now=now)
        self.assertEqual(row["receivedAt"], now - 2)
        self.assertEqual(row["storedAt"], now)
        with self.assertRaises(ValueError):
            self.store.append(dict(telemetry("S", 2), runId=run, hostReceivedAt=now + 60), now=now)


# ---------------------------------------------------------------------- Phase 3
class Phase3ChannelsTimeHints(Base):
    def test_heartbeat_during_pause_and_continuing_hint_history(self):
        run = self.run_with([{"id": "S", "channels": [{"channel": "temperature", "unit": "°C", "maxAgeS": 10}]}])
        sid = self.session(run, self.T)
        self.send(telemetry("S", 1, self.T + 1), self.T + 1, sid)
        for i, t in enumerate(range(5, 35, 5)):
            self.send(heartbeat("S", f"h{i}"), self.T + t, sid)
        self.store.summary(run, now=self.T + 20)
        summary = self.store.summary(run, now=self.T + 30)
        temp = channel(summary, "S", "-/temperature")
        self.assertEqual(temp["freshness"], "stale")
        self.assertEqual(station_map(summary)["S"]["lastHeartbeatAt"], self.T + 30)
        self.assertEqual(station_map(summary)["S"]["result"]["outcome"], "not_met")
        stale = [h for h in self.store.hints(run) if h["rule"] == "channel-stale"]
        self.assertEqual(len(stale), 1, "re-evaluation updates the existing hint")
        self.send(telemetry("S", 2, self.T + 31), self.T + 31, sid)
        self.store.summary(run, now=self.T + 31)
        hint = next(h for h in self.store.hints(run) if h["rule"] == "channel-stale")
        self.assertEqual(hint["state"], "resolved")
        self.store.summary(run, now=self.T + 60)
        hint = next(h for h in self.store.hints(run) if h["rule"] == "channel-stale")
        self.assertEqual(hint["state"], "open")
        self.assertEqual([h["change"] for h in hint["history"]][:3],
                         ["geöffnet", "durch neue Daten behoben", "erneut aufgetreten"])

    def test_acknowledged_hint_stays_open_while_the_rule_fires(self):
        run = self.run_with([{"id": "S"}])
        self.store.summary(run, now=self.T + 100)
        hint = next(h for h in self.store.hints(run) if h["rule"] == "expected-silent")
        self.store.acknowledge_hint(hint["id"], {"by": "Schicht 2", "note": "Gerät liegt im Lager"}, now=self.T + 101)
        self.store.summary(run, now=self.T + 102)
        hint = next(h for h in self.store.hints(run) if h["id"] == hint["id"])
        self.assertEqual(hint["state"], "open")
        self.assertEqual(hint["acks"][0]["by"], "Schicht 2")
        self.assertIn("bestätigt von Schicht 2", [h["change"] for h in hint["history"]])

    def test_duplicates_partial_readings_and_empty_telemetry(self):
        run = self.run_with([{"id": "S", "channels": [{"channel": "temperature", "unit": "°C"},
                                                       {"channel": "voltage", "unit": "V"}]},
                             {"id": "E", "channels": [{"channel": "temperature", "unit": "°C"}]}])
        sid = self.session(run, self.T)
        self.send(telemetry("S", 1, self.T + 1), self.T + 1, sid)
        self.send(telemetry("S", 1, self.T + 1), self.T + 2, sid)  # duplicate
        self.send(telemetry("S", 2, self.T + 3, [{"name": "voltage", "unit": "V", "value": 3.7}]), self.T + 3, sid)
        self.send(telemetry("E", 1, self.T + 3, []), self.T + 3, sid)  # empty telemetry
        summary = self.store.summary(run, at=self.T + 5, now=self.T + 5)
        s = station_map(summary)["S"]
        self.assertEqual(s["duplicateCount"], 1)
        self.assertEqual(channel(summary, "S", "-/temperature")["lastDated"]["value"], 20.5)
        self.assertEqual(channel(summary, "S", "-/voltage")["lastDated"]["value"], 3.7)
        self.assertEqual(s["result"]["outcome"], "met")
        self.assertEqual(station_map(summary)["E"]["result"]["outcome"], "not_met",
                         "empty telemetry does not make a measuring point successful")

    def test_missing_source_time_and_three_second_lead(self):
        run = self.run_with([{"id": "U"}, {"id": "L"}])
        self.send(telemetry("U", 1, None), self.T + 1, runId=run)
        row = self.send(telemetry("L", 1, self.T + 4), self.T + 1, runId=run)
        self.assertEqual(row["timeQuality"], "ahead")
        summary = self.store.summary(run, at=self.T + 2, now=self.T + 2)
        self.assertEqual(channel(summary, "U", "-/temperature")["freshness"], "time-unknown")
        self.assertIsNone(channel(summary, "U", "-/temperature")["ageS"])
        self.assertEqual(channel(summary, "L", "-/temperature")["ageS"], 0.0)
        rules = {(h["rule"], h["subject"]) for h in summary["hints"]}
        self.assertIn(("source-time-unknown", "U"), rules)
        self.assertIn(("source-time-doubtful", "L"), rules)
        far = self.send(telemetry("L", 2, self.T + 30), self.T + 2, runId=run)
        self.assertEqual(far["timeQuality"], "implausible-future")
        self.assertIsNone(far["sourceTime"])
        uptime = self.send(dict(telemetry("L", 3), generatedAt="1970-01-01T00:05:00Z"), self.T + 3, runId=run)
        self.assertEqual(uptime["timeQuality"], "implausible-past")

    def test_new_dated_then_unknown_then_older_dated_never_jumps_back(self):
        run = self.run_with([{"id": "S", "channels": [{"channel": "temperature", "unit": "°C", "maxAgeS": 60}]}])
        sid = self.session(run, self.T)
        reading = lambda v: [{"name": "temperature", "unit": "°C", "value": v}]  # noqa: E731
        self.send(telemetry("S", 1, self.T + 10, reading(1.0)), self.T + 10, sid)
        self.send(telemetry("S", 2, None, reading(2.0)), self.T + 11, sid)
        self.send(telemetry("S", 3, self.T + 5, reading(3.0)), self.T + 12, sid)
        summary = self.store.summary(run, at=self.T + 13, now=self.T + 13)
        temp = channel(summary, "S", "-/temperature")
        self.assertEqual(temp["lastDated"]["value"], 1.0)
        self.assertEqual(temp["lastReceived"]["value"], 3.0)
        self.assertAlmostEqual(temp["ageS"], 3.0, places=2)  # iso() keeps milliseconds


class Phase3TimeContract(Base):
    def test_jumping_host_clock_keeps_receipt_order_by_id(self):
        run = self.run_with([{"id": "S"}])
        first = self.send(heartbeat("S", 1), self.T + 10, runId=run)
        second = self.send(heartbeat("S", 2), self.T + 5, runId=run)  # host clock jumped back
        journal = self.store.journal(run)
        self.assertEqual([e["id"] for e in journal["events"]], [second["id"], first["id"]])
        self.assertLess(first["id"], second["id"])

    def test_same_source_time_with_different_values_takes_the_later_receipt(self):
        run = self.run_with([{"id": "S"}])
        stamp = self.T + 1
        self.send(telemetry("S", 1, stamp, [{"name": "t", "unit": "°C", "value": 1}]), self.T + 2, runId=run)
        self.send(telemetry("S", 2, stamp, [{"name": "t", "unit": "°C", "value": 2}]), self.T + 3, runId=run)
        summary = self.store.summary(run, at=self.T + 4, now=self.T + 4)
        self.assertEqual(channel(summary, "S", "-/t")["lastDated"]["value"], 2)

    def test_timezones_are_normalised(self):
        run = self.run_with([{"id": "S"}])
        utc = self.send(dict(telemetry("S", 1), generatedAt="2026-11-28T10:00:00Z"), self.T + 1, runId=run)
        berlin = self.send(dict(telemetry("S", 2), generatedAt="2026-11-28T11:00:00+01:00"), self.T + 1, runId=run)
        self.assertEqual(utc["sourceTime"], berlin["sourceTime"])
        with self.assertRaises(ValueError):
            domain.validate_event(dict(telemetry("S", 3), generatedAt="2026-11-28T10:00:00"))

    def test_two_channels_with_different_intervals_after_the_same_pause(self):
        run = self.run_with([{"id": "S", "channels": [{"channel": "temperature", "unit": "°C", "maxAgeS": 10},
                                                       {"channel": "status", "unit": "bool01", "maxAgeS": 120}]}])
        sid = self.session(run, self.T)
        self.send(telemetry("S", 1, self.T + 1, [{"name": "temperature", "unit": "°C", "value": 20},
                                                  {"name": "status", "unit": "bool01", "value": 1}]), self.T + 1, sid)
        self.store.session_alive(sid, now=self.T + 60)
        summary = self.store.summary(run, at=self.T + 61, now=self.T + 61)
        self.assertEqual(channel(summary, "S", "-/temperature")["freshness"], "stale")
        self.assertEqual(channel(summary, "S", "-/status")["freshness"], "fresh")
        self.assertFalse(channel(summary, "S", "-/temperature")["maxAgeIsAssumption"])

    def test_outdated_position_and_historical_link_get_hints(self):
        run = self.run_with([{"id": "P"}, {"id": "Q"}])
        self.store.add_position({"runId": run, "station": "P", "lat": 1, "lon": 1, "source": "manual",
                                 "observedAt": iso(self.T - 9000)}, now=self.T)
        self.send(telemetry("Q", 1, self.T + 1, reportedPath=["Q", "P"]), self.T + 1, runId=run)
        summary = self.store.summary(run, at=self.T + 400, now=self.T + 400)
        rules = {(h["rule"], h["subject"]) for h in summary["hints"]}
        self.assertIn(("position-outdated", "P"), rules)
        self.assertIn(("link-historical", "Q->P"), rules)


class CounterResetWithoutBootId(Base):
    def test_falling_counter_without_boot_id_stays_ambiguous(self):
        run = self.run_with([{"id": "cc1101:1"}])
        cc = lambda seq, uptime: {"schemaVersion": 2, "kind": "telemetry", "nodeId": "cc1101:1",  # noqa: E731
                                  "messageId": str(seq), "generatedAt": None, "format": "cc1101-receiver-text@c8d4a03",
                                  "readings": [{"module": "sender", "channel": "uptime", "valueType": "numeric",
                                                "value": uptime, "unit": "s"}]}
        a = self.send(cc(65534, 900), self.T + 1, runId=run)
        b = self.send(cc(65535, 901), self.T + 2, runId=run)
        c = self.send(cc(0, 902), self.T + 3, runId=run)     # 16-bit wrap
        d = self.send(cc(3, 4), self.T + 4, runId=run)
        e = self.send(cc(1, 5), self.T + 5, runId=run)       # reboot or late packet
        self.assertFalse(any(r["dedupeAvailable"] for r in (a, b, c, d, e)))
        summary = self.store.summary(run, at=self.T + 6, now=self.T + 6)
        hint = next(h for h in summary["hints"] if h["rule"] == "sequence-reset")
        self.assertIn("2×", hint["trigger"])
        self.assertIn("offen", hint["openInfo"])
        self.assertEqual(hint["evidence"][-2:], [d["id"], e["id"]])
        uptime = channel(summary, "cc1101:1", "sender/uptime")
        self.assertEqual(uptime["freshness"], "time-unknown")
        self.assertEqual(uptime["lastReceived"]["value"], 5)


class IncrementalEvaluation(Base):
    def test_incremental_live_state_equals_full_recomputation(self):
        import random
        rng = random.Random(7)
        run = self.run_with([{"id": f"S{i}", "channels": [{"channel": "temperature", "unit": "°C", "maxAgeS": 20}]}
                             for i in range(5)])
        sid = self.session(run, self.T)
        t = self.T
        for step in range(400):
            t += rng.uniform(0.1, 2.0)
            node = f"S{rng.randrange(7)}"
            kind = rng.random()
            if kind < 0.6:
                event = telemetry(node, step, t - rng.uniform(0, 30) if rng.random() < 0.8 else None,
                                  reportedPath=[node, "S0"] if rng.random() < 0.2 else [])
            elif kind < 0.8:
                event = heartbeat(node, step)
            else:
                event = telemetry(node, max(0, step - 3), t)  # duplicate or conflict candidates
            self.send(event, t, sid)
            if step % 50 == 0:
                live = self.store.summary(run, at=t, now=t, persist_hints=False)
                self.store.incremental = False
                full = self.store.summary(run, at=t, now=t, persist_hints=False)
                self.store.incremental = True
                for key in ("stations", "links", "hints", "result", "capture"):
                    self.assertEqual(live[key], full[key], f"{key} at step {step}")
        past = self.store.summary(run, at=self.T + 30, now=t, persist_hints=False)
        self.store.incremental = False
        self.assertEqual(past["stations"], self.store.summary(run, at=self.T + 30, now=t, persist_hints=False)["stations"])


class Phase3ModularSensors(Base):
    CAPS = {"schemaVersion": 2, "kind": "capabilities", "nodeId": "K", "profileVersion": "kit-0.1",
            "firmware": "hardware/cc1101-433mhz@c8d4a03",
            "modules": [{"module": "sound-1", "type": "Big Sound (Aufdruck)",
                         "channels": [{"channel": "level", "valueType": "raw", "unit": None, "meaning": "ADC-Rohwert"},
                                      {"channel": "triggered", "valueType": "boolean", "meaning": "Schwelle überschritten"}]},
                        {"module": "flame-1", "type": "Flammenmodul",
                         "channels": [{"channel": "detected", "valueType": "boolean", "meaning": "Digitalausgang"}]}]}
    READINGS = [{"module": "sound-1", "channel": "level", "valueType": "raw", "value": 0},
                {"module": "sound-1", "channel": "triggered", "valueType": "boolean", "value": False},
                {"module": "flame-1", "channel": "detected", "valueType": "boolean", "status": "error"},
                {"module": "co2-1", "channel": "ppm", "valueType": "raw", "value": 412}]

    def evaluate_with(self, caps):
        run = self.run_with([{"id": "K", "channels": [{"module": "sound-1", "channel": "level"},
                                                       {"module": "flame-1", "channel": "detected"}]}])
        sid = self.session(run, self.T)
        self.send(caps, self.T + 1, sid)
        self.send(telemetry("K", 1, self.T + 2, self.READINGS, version=2), self.T + 2, sid)
        return self.store.summary(run, at=self.T + 3, now=self.T + 3)

    def test_generic_profile_view_values_and_status(self):
        summary = self.evaluate_with(self.CAPS)
        level = channel(summary, "K", "sound-1/level")
        self.assertEqual(level["lastDated"]["value"], 0, "valid zero stays a value")
        self.assertEqual(level["freshness"], "fresh")
        self.assertEqual(level["descriptor"]["meaning"], "ADC-Rohwert")
        self.assertEqual(level["descriptor"]["profileVersion"], "kit-0.1")
        triggered = channel(summary, "K", "sound-1/triggered")
        self.assertIs(triggered["lastDated"]["value"], False)
        flame = channel(summary, "K", "flame-1/detected")
        self.assertEqual(flame["lastReceived"]["status"], "error")
        self.assertIsNone(flame["lastReceived"]["value"])
        unknown = channel(summary, "K", "co2-1/ppm")
        self.assertIsNone(unknown["descriptor"], "unknown profile keeps its description open")
        self.assertIsNone(unknown["lastDated"]["unit"], "no invented unit")
        result = station_map(summary)["K"]["result"]
        outcomes = {c["criterion"].split(" ")[1]: c["outcome"] for c in result["criteria"]}
        self.assertEqual(outcomes["sound-1/level"], "met")
        self.assertEqual(outcomes["flame-1/detected"], "not_met")
        self.assertIn(("channel-status", "K:flame-1/detected"), {(h["rule"], h["subject"]) for h in summary["hints"]})

    def test_imported_capability_description_gives_the_same_state(self):
        device = self.evaluate_with(self.CAPS)
        imported = Store(Path(self.temp.name) / "import.sqlite3")
        self.store = imported
        via_file = self.evaluate_with(dict(self.CAPS, origin="import"))
        a = [c["descriptor"] for c in station_map(device)["K"]["channels"]]
        b = [c["descriptor"] for c in station_map(via_file)["K"]["channels"]]
        self.assertEqual(a, b)
        self.assertEqual(station_map(via_file)["K"]["capabilities"]["origin"], "import")

    def test_v2_contract_rejects_ambiguous_values_and_keeps_v1(self):
        bad = [
            [{"channel": "t", "valueType": "numeric", "value": 1}],                       # numeric without unit
            [{"channel": "t", "valueType": "boolean", "value": 1}],                       # boolean not bool
            [{"channel": "t", "valueType": "boolean", "value": True, "unit": "V"}],       # boolean with unit
            [{"channel": "t", "valueType": "raw", "status": "error", "value": 3}],         # error with value
            [{"channel": "t", "valueType": "raw", "status": "broken"}],                    # unknown status
        ]
        for readings in bad:
            with self.assertRaises(ValueError, msg=readings):
                domain.validate_event(telemetry("K", 1, readings=readings, version=2))
        with self.assertRaises(ValueError):
            domain.validate_event(dict(self.CAPS, schemaVersion=1))
        domain.validate_event(telemetry("K", 1))  # schemaVersion 1 unchanged


# ---------------------------------------------------------------------- Phase 4
class Phase4MapAndLinks(HttpBase):
    def test_position_knowledge_history_and_replay_stability(self):
        run = self.run_with([{"id": "P0"}, {"id": "P1"}, {"id": "P2"}],
                            location={"required": True, "maxAccuracyM": 10, "maxAgeS": 3600})
        self.store.add_position({"runId": run, "station": "P1", "lat": 52.5, "lon": 13.4, "source": "manual",
                                 "observedAt": iso(self.T - 7200), "note": "Skizze vom Vortag"}, now=self.T + 1)
        self.store.add_position({"runId": run, "station": "P2", "lat": 52.51, "lon": 13.41, "source": "survey",
                                 "accuracyM": 3}, now=self.T + 5)
        summary = self.store.summary(run, at=self.T + 10, now=self.T + 10)
        stations = station_map(summary)
        self.assertIsNone(stations["P0"]["position"])
        self.assertEqual(stations["P1"]["position"]["knowledge"], "outdated")
        self.assertEqual(stations["P2"]["position"]["knowledge"], "current")
        outcome = lambda sid: next(c for c in stations[sid]["result"]["criteria"] if c["criterion"].startswith("Position"))["outcome"]  # noqa: E731
        self.assertEqual((outcome("P0"), outcome("P1"), outcome("P2")), ("not_met", "not_met", "met"))
        self.store.add_position({"runId": run, "station": "P2", "lat": 52.6, "lon": 13.5, "source": "survey",
                                 "accuracyM": 3}, now=self.T + 20)
        replay = self.store.summary(run, at=self.T + 10, now=self.T + 30)
        self.assertEqual(station_map(replay)["P2"]["position"]["lat"], 52.51)
        self.assertEqual(station_map(self.store.summary(run, at=self.T + 25, now=self.T + 30))["P2"]["position"]["lat"], 52.6)

    def test_coordinate_validation_zero_and_area(self):
        run = self.run_with([{"id": "Z"}])
        self.store.add_position({"runId": run, "station": "Z", "lat": 0, "lon": 0, "source": "manual"})
        self.store.add_position({"runId": run, "station": "Z", "area": "Halle 3, Nordtor", "source": "manual"})
        for bad in ({"lat": 91, "lon": 0}, {"lat": "52", "lon": 13}, {"lat": True, "lon": 1}, {}):
            with self.assertRaises((ValueError, TypeError)):
                self.store.add_position(dict(bad, runId=run, station="Z", source="manual"))
        with self.assertRaises(ValueError):
            self.store.add_position({"runId": run, "station": "Z", "lat": 1, "lon": 1, "source": "guess"})
        positions = self.store.positions(run)
        self.assertEqual((positions[0]["lat"], positions[0]["lon"]), (0.0, 0.0))
        self.assertIsNone(positions[1]["lat"])

    def test_reported_position_from_event_carries_its_origin(self):
        run = self.run_with([{"id": "R"}])
        self.send(telemetry("R", 1, self.T + 1, version=2, readings=[],
                            position={"lat": 52.0, "lon": 13.0, "accuracyM": 25}), self.T + 1, runId=run)
        position = station_map(self.store.summary(run, at=self.T + 2, now=self.T + 2))["R"]["position"]
        self.assertEqual(position["source"], "reported")
        self.assertEqual(position["accuracyM"], 25)
        self.assertIsNotNone(position["eventId"])

    def test_links_keep_their_evidence_beyond_the_journal_window(self):
        run = self.run_with([{"id": "X"}, {"id": "R"}])
        sid = self.session(run, self.T, adapter="sink-usb")
        linked = self.send(telemetry("X", 1, self.T + 1, reportedPath=["X", "R", "sink"]), self.T + 1, sid)
        for i in range(300):
            self.send(heartbeat("R", f"h{i}"), self.T + 2 + i * 0.01, sid)
        summary = self.store.summary(run, at=self.T + 10, now=self.T + 10)
        link = next(l for l in summary["links"] if (l["from"], l["to"]) == ("X", "R"))
        self.assertEqual(link["eventIds"], [linked["id"]])
        self.assertEqual(link["observer"], "sink-usb")
        self.assertTrue(link["current"])
        self.assertEqual(self.call(f"/api/events/{linked['id']}")["event"]["reportedPath"], ["X", "R", "sink"])
        later = self.store.summary(run, at=self.T + 500, now=self.T + 500)
        self.assertFalse(next(l for l in later["links"] if l["from"] == "X")["current"])
        journal = self.call(f"/api/runs/{run}/journal?limit=50")
        self.assertNotIn(linked["id"], [e["id"] for e in journal["events"]])

    def test_test_map_export_projects_the_selected_snapshot_without_private_fields(self):
        run = self.store.create_run({"name": "private-run-name", "mode": "test", "config": {
            "expectedStations": [{"id": sid} for sid in ("private-a", "private-b", "private-c")],
        }}, now=self.T)["id"]
        for station, lat, lon, source in (("private-a", 0, 0, "manual"),
                                          ("private-b", 1, 2, "survey"),
                                          ("private-c", 3, 4, "external-estimate")):
            self.store.add_position({"runId": run, "station": station, "lat": lat, "lon": lon,
                                     "source": source, "note": "private-note"}, now=self.T + 1)
        self.send(telemetry("private-a", 1, self.T + 2,
                            reportedPath=["private-a", "private-b", "private-c"]), self.T + 2, runId=run)
        self.store.add_position({"runId": run, "station": "private-b", "lat": 5, "lon": 6,
                                 "source": "survey"}, now=self.T + 20)
        path = f"/api/runs/{run}/map.geojson?at={self.T + 10}"
        with mock.patch.object(self.store, "sync_hints") as sync:
            with urllib.request.urlopen(self.url + path, timeout=5) as response:
                self.assertEqual(response.headers.get_content_type(), "application/geo+json")
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                raw = response.read().decode()
            # Downloading the current view must also leave hint history untouched.
            with urllib.request.urlopen(self.url + path.split("?", 1)[0], timeout=5) as response:
                self.assertEqual(response.status, 200)
            sync.assert_not_called()
        self.assertNotIn("private-", raw)
        result = json.loads(raw)
        self.assertEqual(result["type"], "FeatureCollection")
        self.assertEqual(result["snapshotAt"], self.T + 10)
        self.assertEqual(result["mode"], "test")
        first, second, line = result["features"]
        self.assertEqual(first["geometry"], {"type": "Point", "coordinates": [0, 0]})
        self.assertEqual(second["geometry"]["coordinates"], [2, 1])
        self.assertEqual(line["geometry"], {"type": "LineString", "coordinates": [[0, 0], [2, 1]]})
        self.assertEqual(line["properties"]["fromStation"], first["properties"]["station"])
        self.assertEqual(line["properties"]["toStation"], second["properties"]["station"])
        self.assertEqual(line["properties"]["evidenceCount"], 1)

    def test_test_map_export_rejects_live_and_cross_origin_requests(self):
        live = self.run_with([])
        test = self.store.create_run({"name": "Testkarte", "mode": "test"})["id"]
        self.assertEqual(self.status_of(f"/api/runs/{live}/map.geojson")[0], 403)
        path = f"/api/runs/{test}/map.geojson"
        self.assertEqual(json.loads(self.call(path))["features"], [])
        self.assertEqual(self.status_of(path + "?at=invalid")[0], 400)
        self.assertEqual(self.status_of("/api/runs/999999/map.geojson")[0], 404)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.call(path, headers={"Origin": "https://example.org"})
        self.assertEqual(caught.exception.code, 403)

    def test_map_background_missing_is_an_explicit_state(self):
        with mock.patch.object(server, "MAP_DIR", Path(self.temp.name) / "nomap"):
            data = self.call("/api/map")
        self.assertFalse(data["available"])
        self.assertIn("Kein Offline-Kartenhintergrund", data["reason"])

    def test_map_background_manifest_is_validated_and_served(self):
        folder = Path(self.temp.name) / "map"
        folder.mkdir()
        (folder / "bg.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (folder / "map.json").write_text(json.dumps({"image": "bg.png", "source": "Eigene Skizze",
                                                      "license": "intern", "bounds": {"south": 52, "west": 13, "north": 53, "east": 14}}))
        with mock.patch.object(server, "MAP_DIR", folder):
            data = self.call("/api/map")
            self.assertTrue(data["available"])
            request = urllib.request.Request(self.url + data["url"])
            with urllib.request.urlopen(request) as response:
                self.assertEqual(response.headers.get_content_type(), "image/png")
            code, _ = self.status_of("/map/map.json")
            self.assertEqual(code, 404)


# ---------------------------------------------------------------------- Phase 4b
class Phase4bDrift(HttpBase):
    def test_same_track_in_cli_api_and_drift_artifact(self):
        cli = subprocess.run([sys.executable, str(SRC / "wind.py"), "--profile", str(SAMPLE), "--mode", "float",
                              "--float-level", "850", "--hours", "1"], capture_output=True, text=True, check=True)
        cli_track = json.loads(cli.stdout)["track"]
        api_track = self.call("/api/wind?profile=wind-forecast-sample.json&hours=1&mode=float")["track"]
        drift = self.call("/api/drift-runs", {"profile": "wind-forecast-sample.json", "mode": "float",
                                              "floatLevel": 850, "hours": 1})
        self.assertEqual(cli_track, api_track)
        self.assertEqual(drift["track"]["track"], api_track)
        self.assertEqual(drift["label"], "MODELLED — NOT A MEASUREMENT")
        self.assertEqual(drift["provenance"]["model"], "icon_eu")
        self.assertEqual(self.call("/api/drift-runs")["driftRuns"][0]["id"], drift["id"])

    def test_drift_never_changes_measured_state(self):
        run = self.run_with([{"id": "S"}])
        self.send(telemetry("S", 1, self.T + 1), self.T + 1, runId=run)
        before = self.store.summary(run, at=self.T + 2, now=self.T + 2, persist_hints=False)
        self.call("/api/drift-runs", {"profile": "wind-forecast-sample.json", "hours": 1,
                                      "targetLat": 52.6, "targetLon": 13.6})
        after = self.store.summary(run, at=self.T + 2, now=self.T + 2, persist_hints=False)
        self.assertEqual(strip_ids(before["stations"]), strip_ids(after["stations"]))
        self.assertEqual(len(self.store.run_events(run)), 1)

    def test_sensitivity_band_follows_assumed_error(self):
        def width(error):
            plan = self.call("/api/drift-runs", {"profile": "wind-forecast-sample.json", "hours": 1,
                                                 "targetLat": 52.6, "targetLon": 13.6, "windError": error,
                                                 "directionErrorDeg": 0})["plan"]
            band = plan["candidates"][0]["miss_band_m"]
            return band[1] - band[0]
        self.assertLess(width(0.05), width(0.3))

    def test_offline_falls_back_to_recorded_profile_visibly(self):
        with mock.patch.object(wind, "fetch_profile", side_effect=urllib.error.URLError("offline")):
            drift = self.call("/api/drift-runs", {"launchLat": 52.52, "launchLon": 13.41, "hours": 1})
        self.assertTrue(drift["fallback"]["used"])
        self.assertIn("offline", drift["fallback"]["reason"])
        self.assertEqual(drift["profileSource"], "recorded")
        with mock.patch.object(wind, "fetch_profile", side_effect=urllib.error.URLError("offline")):
            code, _ = self.status_of("/api/drift-runs", {"launchLat": 52.52, "launchLon": 13.41, "allowFallback": False})
        self.assertEqual(code, 502)

    def test_far_launch_point_is_warned(self):
        drift = self.call("/api/drift-runs", {"profile": "wind-forecast-sample.json", "hours": 1,
                                              "launchLat": 48.1, "launchLon": 11.6})
        self.assertTrue(any("vom Profilort" in w for w in drift["warnings"]))


# ---------------------------------------------------------------------- Phase 5
class Phase5Success(Base):
    CH = [{"channel": "temperature", "unit": "°C", "maxAgeS": 30}]

    def test_three_stations_complete_heartbeat_and_undated(self):
        run = self.run_with([{"id": "S1", "channels": self.CH}, {"id": "S2", "channels": self.CH},
                             {"id": "S3", "channels": self.CH}],
                            effort={"prepHours": 6, "personHours": 9, "costEUR": 84, "notes": "3 Boards"})
        sid = self.session(run, self.T)
        self.send(telemetry("S1", 1, self.T + 10), self.T + 10, sid)
        self.send(heartbeat("S2", 1), self.T + 10, sid)
        self.send(telemetry("S3", 1, None), self.T + 10, sid)
        self.send(telemetry("D", 1, self.T + 10), self.T + 10, sid)
        summary = self.store.summary(run, at=self.T + 20, now=self.T + 20)
        stations = station_map(summary)
        self.assertEqual(stations["S1"]["result"]["outcome"], "met")
        self.assertEqual(stations["S2"]["result"]["outcome"], "not_met")
        self.assertEqual(stations["S3"]["result"]["outcome"], "unknown")
        self.assertIn("Quellzeit", stations["S3"]["result"]["criteria"][0]["reason"])
        result = summary["result"]
        self.assertEqual((result["denominator"], result["met"], result["notMet"], result["unknown"]), (3, 1, 1, 1))
        self.assertFalse(result["complete"])
        self.assertEqual(result["unexpected"], ["D"], "an extra node does not raise the met share")
        self.assertEqual(result["criteriaVersion"], 1)
        self.assertEqual(result["firstUsableAt"], self.T + 10)
        self.assertIsNone(result["allUsableAt"])
        self.assertEqual(result["effort"]["personHours"], 9)
        self.store.session_alive(sid, now=self.T + 95)
        later = self.store.summary(run, at=self.T + 100, now=self.T + 100)
        self.assertEqual(station_map(later)["S1"]["result"]["outcome"], "not_met", "later viewpoint ages the value")

    def test_zero_usable_stations_is_a_result(self):
        run = self.run_with([{"id": "S1", "channels": self.CH}, {"id": "S2", "channels": self.CH}])
        self.session(run, self.T)
        result = self.store.summary(run, at=self.T + 5, now=self.T + 5)["result"]
        self.assertEqual((result["denominator"], result["met"], result["complete"]), (2, 0, False))

    def test_changed_limits_are_a_new_assessment_version(self):
        run = self.run_with([{"id": "S1", "channels": self.CH}])
        sid = self.session(run, self.T)
        self.send(telemetry("S1", 1, self.T + 10), self.T + 10, sid)
        self.store.update_config(run, {"config": {"expectedStations": [
            {"id": "S1", "channels": [{"channel": "temperature", "unit": "°C", "maxAgeS": 5}]}]},
            "reason": "Strengere Grenze nach Mentorengespräch", "baseVersion": 1}, now=self.T + 15)
        self.store.session_alive(sid, now=self.T + 20)
        old = self.store.summary(run, at=self.T + 14, now=self.T + 30)
        new = self.store.summary(run, at=self.T + 20, now=self.T + 30)
        self.assertEqual((old["result"]["criteriaVersion"], old["result"]["met"]), (1, 1))
        self.assertEqual((new["result"]["criteriaVersion"], new["result"]["met"]), (2, 0))

    def test_unit_mismatch_and_undescribed_value_stay_unknown(self):
        run = self.run_with([{"id": "S1", "channels": self.CH}])
        sid = self.session(run, self.T)
        self.send(telemetry("S1", 1, self.T + 1, [{"name": "temperature", "unit": "K", "value": 293}]), self.T + 1, sid)
        criterion = station_map(self.store.summary(run, at=self.T + 2, now=self.T + 2))["S1"]["result"]["criteria"][0]
        self.assertEqual(criterion["outcome"], "unknown")
        self.assertIn("Einheit", criterion["reason"])


# ---------------------------------------------------------------------- Phase 6
class Phase6HistoryExportReplay(HttpBase):
    def build_run(self):
        run = self.run_with([{"id": "A", "channels": [{"channel": "temperature", "unit": "°C", "maxAgeS": 20}]},
                             {"id": "B"}], location={"required": True, "maxAgeS": 3600})
        sid = self.session(run, self.T)
        for i in range(1, 6):
            self.send(telemetry("A", i, self.T + i), self.T + i, sid)
        self.store.add_position({"runId": run, "station": "A", "lat": 52.5, "lon": 13.4, "source": "survey",
                                 "accuracyM": 2}, now=self.T + 2)
        self.store.end_session(sid, {"reason": "Versuch beendet"}, now=self.T + 45)
        return run

    def test_export_restore_gives_the_same_state_at_second_40(self):
        run = self.build_run()
        original = self.store.summary(run, at=self.T + 40, now=self.T + 50, persist_hints=False)
        self.assertEqual(channel(original, "A", "-/temperature")["freshness"], "stale")
        exported = self.call(f"/api/runs/{run}/export")
        raw = json.dumps(exported).encode()
        imported = self.call("/api/import", raw=raw, headers={"X-File-Name": "lauf.json"})
        archive = imported["runId"]
        restored = self.store.summary(archive, at=self.T + 40, now=self.T + 50, persist_hints=False)
        self.assertEqual(self.store.run(archive)["mode"], "archive")
        for key in ("stations", "links", "result", "capture"):
            self.assertEqual(strip_ids(restored[key]), strip_ids(original[key]), key)
        self.assertEqual(strip_ids(restored["hints"]), strip_ids(original["hints"]))
        with self.assertRaises(Conflict):
            self.store.append(dict(telemetry("A", 99), runId=archive))

    def test_export_beyond_old_20mb_limit_and_corrupt_files(self):
        run = self.run_with([])
        sid = self.session(run, time.time())
        line = "x" * 2600
        rows = [(time.time(), json.dumps({"schemaVersion": 1, "kind": "raw", "raw": line, "parserError": "fixture"}))
                for _ in range(9000)]
        with closing(sqlite3.connect(self.path)) as db, db:  # bulk insert: this test is about export size, not capture speed
            db.executemany("INSERT INTO events(received,payload,duplicate,run_id,session_id,stored,time_quality,content,origin) "
                           "VALUES(?,?,0,%d,%d,?,'unknown','{}','http')" % (run, sid),
                           [(r[0], r[1], r[0]) for r in rows])
        request = urllib.request.Request(f"{self.url}/api/runs/{run}/export")
        with urllib.request.urlopen(request, timeout=120) as response:
            blob = response.read()
        self.assertGreater(len(blob), 20_000_000)
        imported = self.call("/api/import", raw=blob)
        self.assertEqual(imported["events"], 9000)
        runs_before = len(self.store.runs())
        code, error = self.status_of("/api/import", raw=blob[: len(blob) // 2])
        self.assertEqual(code, 400)
        self.assertIn("nichts wurde importiert", error["error"])
        broken = json.loads(blob)
        broken["events"][4500]["event"]["kind"] = "bogus"
        code, error = self.status_of("/api/import", raw=json.dumps(broken).encode())
        self.assertEqual(code, 400)
        self.assertIn("Ereignis 4501", error["error"])
        self.assertEqual(len(self.store.runs()), runs_before, "a failed import changes nothing")

    def test_schema1_export_can_be_imported(self):
        self.call("/api/events", telemetry("S", 1))
        legacy = self.call("/api/export")
        self.assertEqual(legacy["schemaVersion"], 1)
        imported = self.call("/api/import", raw=json.dumps(legacy).encode())
        self.assertTrue(imported["legacy"])
        self.assertEqual(imported["events"], 1)

    def test_export_is_a_consistent_snapshot(self):
        run = self.build_run()
        chunks = self.store.export_run(run)
        head = next(chunks)
        self.store.end_run  # noqa: B018 - run stays open
        late = Store(self.path)
        late_session = late.start_session({"adapter": "late", "runId": run})
        late.append(dict(telemetry("A", 50), sessionId=late_session["id"]))
        text = head + "".join(chunks)
        exported = json.loads(text)
        self.assertEqual(len(exported["events"]), 5)
        self.assertEqual(exported["snapshot"]["maxEventId"], exported["events"][-1]["id"])

    def test_journal_pagination_is_stable_while_new_events_arrive(self):
        run = self.run_with([{"id": "S"}])
        for i in range(250):
            self.send(heartbeat("S", i), self.T + i, runId=run)
        first = self.call(f"/api/runs/{run}/journal?limit=100")
        for i in range(250, 260):
            self.send(heartbeat("S", i), self.T + i, runId=run)
        second = self.call(f"/api/runs/{run}/journal?limit=100&before={first['nextBefore']}")
        ids = [e["id"] for e in first["events"]] + [e["id"] for e in second["events"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(second["events"][0]["id"], first["events"][-1]["id"] - 1)
        searched = self.call(f"/api/runs/{run}/journal?q=%2242%22")
        self.assertEqual([e["event"]["messageId"] for e in searched["events"]], ["42"])

    def test_export_includes_work_only_when_selected(self):
        run = self.build_run()
        self.store.save_work({"title": "Teamnotiz", "kind": "task", "status": "open", "owner": "Jan",
                              "notes": "privat", "runId": run})
        self.assertEqual(self.call(f"/api/runs/{run}/export")["work"], [])
        self.assertEqual(self.call(f"/api/runs/{run}/export?work=1")["work"][0]["title"], "Teamnotiz")


# ---------------------------------------------------------------------- Phase 7
class Phase7Handover(HttpBase):
    def test_decision_history_and_handover_report(self):
        run = self.run_with([{"id": "A", "owner": "Hardware (Liam)"}, {"id": "B"}],
                            roles=[{"name": "Schichtleitung", "person": "Jan"}])
        sid = self.session(run, time.time() - 30)
        self.call("/api/events", dict(telemetry("B", 1, time.time() - 1), sessionId=sid))
        decision = self.store.save_work({"title": "Erster Nutzerauftrag", "kind": "decision", "status": "open",
                                         "owner": "Jan", "notes": "Mentor fragen", "runId": run, "station": "A",
                                         "evidence": "Mentorengespräch 28.11.", "nextStep": "Mentor fragen"})
        saved = self.store.save_work({"id": decision["id"], "version": 1, "title": "Erster Nutzerauftrag",
                                      "kind": "decision", "status": "done", "owner": "Jan",
                                      "notes": "Übernahme eines laufenden Versuchs", "runId": run, "station": "A",
                                      "reason": "Mentor bestätigt Übernahmeszenario"})
        history = self.call(f"/api/work/{decision['id']}/history")["history"]
        self.assertEqual(history[0]["status"], "open")
        self.assertEqual(history[0]["reason"], "Mentor bestätigt Übernahmeszenario")
        self.assertEqual(saved["version"], 2)
        self.store.save_work({"title": "Batterie A tauschen", "kind": "task", "status": "open", "owner": "Liam",
                              "notes": "", "runId": run, "station": "A", "nextStep": "Akku laden"})
        report = self.call(f"/api/runs/{run}/handover")
        md = report["markdown"]
        self.assertIn("**A** · nicht erfüllt · zuletzt gehört nie", md)
        self.assertIn("zuständig: Hardware (Liam)", md)
        self.assertIn("Batterie A tauschen · Liam · nächster Schritt: Akku laden", md)
        self.assertIn("Letzter gespeicherter Eingang", md)
        self.assertIn("Schichtleitung: Jan", md)
        self.assertIn("expected-silent", md)
        text = self.call(f"/api/runs/{run}/handover?format=markdown")
        self.assertTrue(text.startswith("# Übergabe"))


if __name__ == "__main__":
    unittest.main()
