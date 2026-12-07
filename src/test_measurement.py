"""Tests for the deadline measurement of the local service (fusion-all2 P0).

Two kinds of tests:

1. Pure logic in ``src/measurement.py``: planned times, states, denominators,
   data age and the simulated queues. No clock, no server.
2. The local HTTP boundary with injected faults: a response lost after commit and
   a temporary write failure. Both reuse the same ``captureId``, so the store must
   end with exactly one row and an open delivery must stay visible.

Synthetic inputs prove software behaviour only; they are no hardware evidence and
no radio measurement.
"""
import http.client
import json
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import loadtest
import measurement as measurement
from domain import iso
from server import Handler, ThreadingHTTPServer
from contextlib import closing
from store import Store

NS = measurement.NS


def post(url, body, timeout=10.0):
    request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, json.load(response)


class ScheduleTests(unittest.TestCase):
    def test_even_schedule_uses_planned_times_and_keeps_the_total(self):
        due = measurement.schedule(10, 100.0, 5 * NS)
        self.assertEqual(len(due), 10)
        self.assertEqual(due[0], 5 * NS)
        self.assertEqual(due[1] - due[0], 10_000_000)
        self.assertEqual(due[-1], 5 * NS + 90_000_000)

    def test_burst_schedule_offers_the_same_ids_and_mean_rate_in_groups(self):
        even = measurement.schedule(100, 100.0, 0)
        burst = measurement.schedule(100, 100.0, 0, "burst", 25)
        self.assertEqual(len(even), len(burst))
        self.assertTrue(all(burst[i] == burst[j] for i, j in ((0, 24), (25, 49))))
        self.assertNotEqual(burst[24], burst[25])
        self.assertEqual(burst[25] - burst[0], 250_000_000, "one group per burst/rate seconds")
        # the last group starts at 750 ms; the planned mean rate still covers 100 ids per second
        self.assertEqual(burst[-1], 750_000_000)
        self.assertEqual(len(burst) / ((burst[-1] + 250_000_000) / NS), 100.0)

    def test_schedule_rejects_impossible_inputs(self):
        with self.assertRaises(ValueError):
            measurement.schedule(10, 0, 0)
        with self.assertRaises(ValueError):
            measurement.schedule(10, 10, 0, "sometimes")
        with self.assertRaises(ValueError):
            measurement.schedule(10, 10, 0, "burst", 0)


class SummaryTests(unittest.TestCase):
    def records(self, states):
        """states: (state, start offset ms, end offset ms) relative to the due time."""
        out = []
        for index, (state, start_ms, end_ms) in enumerate(states):
            record = measurement.outcome(index, 0)
            if start_ms is not None:
                record["start_ns"] = start_ms * 1_000_000
            if end_ms is not None:
                record["end_ns"] = end_ms * 1_000_000
            record["state"] = state
            out.append(record)
        return out

    def test_hit_rate_divides_by_all_offered_ids_not_by_confirmed_ones(self):
        records = self.records([(measurement.CONFIRMED, 1, 10),
                                (measurement.CONFIRMED, 2, 20),
                                (measurement.CONFIRMED, 3, 400),   # confirmed but late
                                (measurement.FAILED, 1, 50),       # slow error
                                (measurement.NOT_STARTED, None, None)])  # never offered
        block = measurement.summarize(records, 250_000_000)
        self.assertEqual(block["offered"], 5)
        self.assertEqual(block["denominator"], 5)
        self.assertEqual(block["confirmed"], 3)
        self.assertEqual(block["failed"], 1)
        self.assertEqual(block["notStarted"], 1)
        self.assertEqual(block["inTime"], 2)
        self.assertEqual(block["late"], 1)
        self.assertEqual(block["hitRate"], 0.4)
        self.assertEqual(block["pendingIds"], [3, 4], "missed ids keep their identity, late ones stay counted")
        self.assertEqual(block["accounted"], block["offered"], "no id leaves the statistics")
        self.assertEqual(block["ackMs"]["count"], 3, "only confirmations carry an acknowledgement")
        self.assertEqual(block["startDelayMs"]["count"], 4, "a slow error is still started")

    def test_quantiles_are_nearest_rank_and_state_their_sample_size(self):
        values = list(range(1, 101))
        self.assertEqual(measurement.percentile(values, 0.5), 50)
        self.assertEqual(measurement.percentile(values, 0.95), 95)
        self.assertEqual(measurement.percentile(values, 0.99), 99)
        self.assertEqual(measurement.quantiles(values)["max"], 100)
        self.assertEqual(measurement.quantiles([])["count"], 0)

    def test_by_source_reports_each_source_against_its_own_offers(self):
        quiet = [measurement.outcome(0, 0), measurement.outcome(1, NS)]
        for record in quiet:
            measurement.observe(record, record["due_ns"], record["due_ns"] + 5, 201)
            record["source"] = "leise"
        loud = [measurement.outcome(2, 0)]
        measurement.observe(loud[0], 0, 900_000_000, 201)
        loud[0]["source"] = "laut"
        block = measurement.by_source(quiet + loud, 250_000_000)
        self.assertEqual(block["leise"]["hitRatePct"], 100.0)
        self.assertEqual(block["laut"]["hitRatePct"], 0.0)
        self.assertEqual(block["laut"]["late"], 1)


class DataAgeTests(unittest.TestCase):
    def test_unknown_source_time_is_unknown_not_zero(self):
        self.assertIsNone(measurement.data_age(1000.0, None))
        self.assertEqual(measurement.freshness_label(None, 30), "time-unknown")

    def test_age_is_view_time_minus_newest_usable_source_time(self):
        self.assertEqual(measurement.data_age(1030.0, 1000.0), 30.0)
        self.assertEqual(measurement.data_age(1000.0, 1010.0), 0.0, "a leading clock is clamped, not negative")
        self.assertEqual(measurement.freshness_label(29.0, 30), "fresh")
        self.assertEqual(measurement.freshness_label(31.0, 30), "stale")


class BlockedWorkerTests(unittest.TestCase):
    def test_start_delay_grows_while_the_http_answer_stays_fast(self):
        plan = measurement.schedule(200, 100.0, 0)
        free = measurement.summarize(measurement.simulate_pool(plan, 1, 5_000_000), 250_000_000)
        blocked = measurement.summarize(
            measurement.simulate_pool(plan, 1, 5_000_000, blocked_workers=1, blocked_until_ns=NS),
            250_000_000)
        self.assertEqual(free["maxBacklogMs"], 0.0)
        self.assertEqual(free["hitRate"], 1.0)
        self.assertGreater(blocked["maxBacklogMs"], 900.0)
        self.assertEqual(blocked["ackMs"]["p95"], 5.0, "the answer itself never got slower")
        self.assertLess(blocked["hitRate"], 0.5, "and the deadline is missed because of the wait")
        self.assertEqual(blocked["failed"], 0)


def loud_quiet_trace(ticks=120, loud=60, quiet=1, tick_ns=40_000_000):
    arrivals = []
    for tick in range(ticks):
        for k in range(loud):
            arrivals.append({"id": len(arrivals), "source": "laut", "channel": "temperatur",
                             "due_ns": tick * tick_ns + k * 1000, "size": 250})
        for k in range(quiet):
            arrivals.append({"id": len(arrivals), "source": "leise", "channel": "temperatur",
                             "due_ns": tick * tick_ns + loud * 1000, "size": 250})
    return arrivals


class QueueTests(unittest.TestCase):
    def test_fifo_lets_a_loud_burst_push_a_quiet_source_past_the_deadline(self):
        result = measurement.simulate_queue(loud_quiet_trace(), 20_000_000, service_ns_per_byte=2_000,
                                            quantum=2_000, policy="fifo")
        self.assertEqual(result["sources"]["leise"]["hitRatePct"], 0.0)
        self.assertEqual(result["sources"]["leise"]["dropped"], 0)

    def test_round_robin_and_drr_serve_the_quiet_source_in_its_next_turn(self):
        for policy in ("round-robin", "drr"):
            result = measurement.simulate_queue(loud_quiet_trace(), 20_000_000, service_ns_per_byte=2_000,
                                                quantum=2_000, policy=policy)
            self.assertEqual(result["sources"]["leise"]["hitRatePct"], 100.0, policy)
            self.assertEqual(result["sources"]["laut"]["dropped"], 0, "no silent loss in the journal")

    def test_the_quantum_bounds_the_wait_of_a_quiet_source(self):
        small = measurement.simulate_queue(loud_quiet_trace(), 20_000_000, service_ns_per_byte=2_000,
                                           quantum=1_000, policy="drr")
        large = measurement.simulate_queue(loud_quiet_trace(), 20_000_000, service_ns_per_byte=2_000,
                                           quantum=4_000, policy="drr")
        self.assertEqual(small["sources"]["leise"]["hitRatePct"], 100.0)
        self.assertLess(large["sources"]["leise"]["hitRatePct"], 100.0, "a larger quantum means a longer wait")

    def test_latest_value_keeps_only_the_newest_pending_value_per_channel(self):
        # both A values are pending at the same instant: the older one is superseded
        arrivals = [{"id": 0, "source": "A", "channel": "temperatur", "due_ns": 0, "size": 250},
                    {"id": 1, "source": "A", "channel": "temperatur", "due_ns": 0, "size": 250},
                    {"id": 2, "source": "B", "channel": "temperatur", "due_ns": 0, "size": 250}]
        result = measurement.simulate_queue(arrivals, 1_000_000, service_ns_per_byte=2_000, policy="latest")
        self.assertEqual(result["dropped"], 1)
        self.assertEqual(result["sources"]["A"]["delivered"], 1)
        self.assertEqual(result["sources"]["B"]["delivered"], 1)
        self.assertEqual(result["delivered"], 2, "the raw journal still holds every arriving value")

    def test_queue_rejects_unknown_policy(self):
        with self.assertRaises(ValueError):
            measurement.simulate_queue([], 1, policy="priority")


class ServiceHarness(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / "test.sqlite3")
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.http.store = self.store
        self.http.handle_error = lambda *_args: None  # a client that hangs up is expected below
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.http.server_port}"
        self.port = self.http.server_port
        run = post(self.base + "/api/runs", {"name": "Fehlertest", "mode": "test",
                                            "config": {"expectedStations": [
                                                {"id": "s1", "channels": [{"channel": "temperature", "unit": "°C"}]}]}})[1]
        self.run_id = run["id"]
        self.session = post(self.base + "/api/sessions", {"adapter": "fault-test", "runId": run["id"]})[1]

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
        self.temp.cleanup()

    def body(self, capture_id="r1:1", message_id="1", generated=True):
        event = {"schemaVersion": 1, "kind": "telemetry", "nodeId": "s1", "bootId": "b",
                 "messageId": message_id, "sessionId": self.session["id"], "captureId": capture_id,
                 "readings": [{"name": "temperature", "unit": "°C", "value": 21.5}]}
        if generated:
            event["generatedAt"] = iso(time.time())
        return event

    def hang_up_after_commit(self, body):
        """Send the request, then close before reading the answer: outcome unknown."""
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        payload = json.dumps(body).encode()
        connection.putrequest("POST", "/api/events")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", str(len(payload)))
        connection.putheader("Host", f"127.0.0.1:{self.port}")
        connection.endheaders(payload)
        time.sleep(0.2)  # the server commits, the client never reads
        connection.sock.close()
        connection.close()


class FaultTests(ServiceHarness):
    def test_lost_response_after_commit_is_retried_with_the_same_id_and_stores_once(self):
        body = self.body()
        self.hang_up_after_commit(body)
        stored = self.store.run_events(self.run_id)
        self.assertEqual(len(stored), 1, "the server stored the event although the client never read the answer")
        status, row = post(self.base + "/api/events", body)
        self.assertEqual(status, 200)
        self.assertTrue(row["replayed"])
        self.assertEqual(len(self.store.run_events(self.run_id)), 1, "a retry must not create a second receipt")

    def test_open_delivery_stays_visible_until_the_retry_confirms_it(self):
        body = self.body()
        record = measurement.outcome(0, 0)
        before = measurement.summarize([record], 250_000_000)
        self.assertEqual((before["confirmed"], before["hitRate"]), (0, 0.0), "never offered is not a hit")
        self.hang_up_after_commit(body)
        # the client's own timeout is the model for a request whose outcome is unknown
        measurement.fail(record, 0, 400_000_000, "timeout after commit")
        open_block = measurement.summarize([record], 250_000_000)
        self.assertEqual(open_block["failed"], 1)
        self.assertEqual(open_block["hitRate"], 0.0, "an open delivery never counts as a hit")
        status, row = post(self.base + "/api/events", body)
        measurement.observe(record, 400_000_000, 405_000_000, status)
        self.assertTrue(row["replayed"])
        after = measurement.summarize([record], 250_000_000)
        self.assertEqual(after["confirmed"], 1)
        self.assertEqual(after["late"], 1, "the late confirmation stays late")
        self.assertEqual(len(self.store.run_events(self.run_id)), 1)

    def test_temporary_write_failure_returns_503_and_the_retry_stores_once(self):
        body = self.body(capture_id="r1:2", message_id="2")
        real, calls = self.store.append, {"n": 0}

        def flaky(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                raise sqlite3.OperationalError("disk I/O error")
            return real(*args, **kwargs)

        with mock.patch.object(self.store, "append", side_effect=flaky):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                post(self.base + "/api/events", body)
            self.assertEqual(caught.exception.code, 503)
            self.assertIn("not acknowledged", caught.exception.read().decode())
            self.assertEqual(self.store.run_events(self.run_id), [], "a failed write stores nothing")
            status, row = post(self.base + "/api/events", body)
        self.assertEqual(status, 201)
        self.assertFalse(row.get("replayed"))
        self.assertEqual(len(self.store.run_events(self.run_id)), 1)

    def test_unavailable_database_answers_503_on_read_and_write(self):
        body = self.body(capture_id="r1:4", message_id="4")
        with mock.patch.object(self.store, "connect",
                               side_effect=sqlite3.OperationalError("unable to open database file")):
            with self.assertRaises(urllib.error.HTTPError) as read_error:
                urllib.request.urlopen(f"{self.base}/api/runs/{self.run_id}/summary", timeout=10)
            self.assertEqual(read_error.exception.code, 503)
            with self.assertRaises(urllib.error.HTTPError) as write_error:
                post(self.base + "/api/events", body)
            self.assertEqual(write_error.exception.code, 503)
            self.assertIn("not acknowledged", write_error.exception.read().decode(), "no silent success")
        self.assertEqual(self.store.run_events(self.run_id), [], "the failed write stored nothing")
        status, _ = post(self.base + "/api/events", body)
        self.assertEqual(status, 201, "the same id can be delivered once the database is back")

    def test_retry_phase_recovers_an_open_id_and_keeps_its_history(self):
        body = self.body(capture_id="r1:5", message_id="5")
        record = measurement.outcome(0, 0)
        measurement.fail(record, 0, 500_000_000, "timeout before commit")
        before = measurement.summarize([record], 250_000_000)
        self.assertEqual((before["failed"], before["hitRate"]), (1, 0.0))
        block = loadtest.retry_open(self.base, [record], [json.dumps(body).encode()])
        self.assertEqual(block, {"retried": 1, "recovered": 1, "stillOpen": 0})
        self.assertEqual(record["attempts"], 2)
        self.assertEqual(record["firstFailure"]["state"], measurement.FAILED)
        after = measurement.summarize([record], 250_000_000)
        self.assertEqual(after["confirmed"], 1)
        self.assertEqual(after["late"], 1, "the recovered id is confirmed, but late")
        self.assertEqual(len(self.store.run_events(self.run_id)), 1, "one row for one capture id")

    def test_undated_channel_shows_unknown_age_instead_of_zero(self):
        post(self.base + "/api/events", self.body(capture_id="r1:3", message_id="3", generated=False))
        state = self.store.summary(self.run_id)
        channel = state["stations"][0]["channels"][0]
        self.assertIsNone(channel["ageS"])
        self.assertEqual(channel["freshness"], "time-unknown")
        result = loadtest.freshness(state)
        self.assertEqual((result["dated"], result["unknown"]), (0, 1), "unknown is counted, not aged as 0 s")


def measurement_payload(**overrides):
    payload = {
        "kind": "loadtest",
        "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
        "commit": "7771503",
        "device": {"platform": "Linux", "processor": "x86_64", "python": "3.12.3", "cpus": 8},
        "parameters": {"durationS": 60.0, "workers": 4, "deadlineMs": 250.0, "drainS": 2.0, "repeat": 1},
        "runs": [{"profile": "100 Stationen, 50/s", "repeat": 1, "pattern": "even", "verdict": "erfüllt",
                  "capture": {"offered": 3000, "started": 3000, "confirmed": 3000, "failed": 0,
                              "notStarted": 0, "inTime": 3000, "late": 0, "hitRatePct": 100.0,
                              "maxBacklogMs": 63.4, "startDelayMs": {"p95": 0.2}, "ackMs": {"p95": 9.8},
                              "sojournMs": {"p95": 9.9}},
                  "store": {"stored": 3000, "missingIds": 0},
                  "freshness": {"channels": 100, "dated": 100, "unknown": 0, "missing": 0, "stale": 0,
                                "ageS": {"p50": 3.05, "p95": 3.95}}}],
        "simulation": {"blockedWorker": {"label": "SIMULATION", "free": {"ackP95Ms": 5.0, "maxBacklogMs": 0.0,
                                                                       "hitRatePct": 100.0, "late": 0},
                                         "blocked": {"ackP95Ms": 5.0, "maxBacklogMs": 1000.0,
                                                     "hitRatePct": 24.5, "late": 151}}},
    }
    payload.update(overrides)
    return payload


class MeasurementApiTests(ServiceHarness):
    def test_published_measurement_is_stored_readable_and_survives_restart(self):
        body = measurement_payload()
        status, saved = post(self.base + "/api/measurements", body)
        self.assertEqual(status, 201)
        self.assertEqual(saved["kind"], "loadtest")
        listed = json.loads(urllib.request.urlopen(self.base + "/api/measurements", timeout=10).read())
        self.assertEqual(len(listed["measurements"]), 1)
        stored = listed["measurements"][0]
        self.assertEqual(stored["measurement"]["runs"][0]["capture"]["hitRatePct"], 100.0)
        self.assertEqual(stored["label"], body["label"])
        state = json.loads(urllib.request.urlopen(self.base + "/api/state", timeout=10).read())
        self.assertEqual(state["measurement"]["id"], saved["id"])
        self.assertNotIn("payload", state["measurement"], "the polled state stays small")
        # a second Store on the same file is the restart: the artifact is in SQLite
        reopened = Store(self.store.path)
        self.assertEqual(reopened.measurements()[0]["id"], saved["id"])
        self.assertEqual(reopened.latest_measurement()["label"], body["label"])

    def test_invalid_measurement_is_rejected_and_stores_nothing(self):
        for broken in (
            {"kind": "other", "label": "x", "parameters": {}, "runs": []},
            {"kind": "loadtest", "label": "x", "parameters": {}, "runs": []},
            {"kind": "loadtest", "label": "x", "parameters": {},
             "runs": [{"profile": "p", "repeat": 1, "pattern": "even", "capture": {"hitRatePct": 101.0},
                       "store": {"stored": 1, "missingIds": 0}}]},
            {"kind": "loadtest", "label": "x", "parameters": {},
             "runs": [{"profile": "p", "repeat": 1, "pattern": "even", "capture": {"hitRatePct": 100.0},
                       "store": {"stored": 1, "missingIds": -1}}]},
        ):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                post(self.base + "/api/measurements", broken)
            self.assertEqual(caught.exception.code, 400, broken)
        self.assertEqual(self.store.measurements(), [], "a rejected artifact leaves no row")

    def test_oversized_measurement_is_refused(self):
        oversized = measurement_payload(label="x" * 200)
        oversized["filler"] = "y" * (1024 * 1024 + 10)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            post(self.base + "/api/measurements", oversized)
        self.assertEqual(caught.exception.code, 413)
        self.assertEqual(self.store.measurements(), [])

    def test_a_run_can_publish_its_result_to_the_dashboard(self):
        cfg = loadtest.argparse.Namespace(stations=10, rate=50.0, duration=0.3, workers=2,
                                         deadline_ms=250.0, pattern="even", burst=5, drain=0.4,
                                         retry=False, timeout=10.0)
        result = loadtest.measure_profile(cfg, (10, 50.0), 1, "even")
        saved = loadtest.publish(self.base, [result])
        self.assertEqual(saved["kind"], "loadtest")
        listed = self.store.measurements()
        self.assertEqual(len(listed), 1)
        run = listed[0]["measurement"]["runs"][0]
        self.assertEqual(run["profile"], "10 Stationen, 50/s")
        self.assertEqual(run["store"]["missingIds"], 0)
        self.assertIn("blockedWorker", listed[0]["measurement"]["simulation"])
        self.assertIn("fairness", listed[0]["measurement"]["simulation"])

    def test_schema_two_database_gets_the_measurement_table(self):
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute("DROP TABLE measurements")
            db.execute("INSERT OR REPLACE INTO schema_meta(key,value) VALUES('schemaVersion','2')")
        upgraded = Store(self.store.path)
        self.assertEqual(upgraded.schema_version(), 3)
        self.assertEqual(upgraded.migration_report["from"], 2)
        saved = upgraded.save_measurement(measurement_payload())
        self.assertEqual(upgraded.measurements()[0]["id"], saved["id"])


class LoadTestRunTests(ServiceHarness):
    def tearDown(self):
        super().tearDown()

    def test_a_short_pass_keeps_every_id_in_the_denominator_and_the_store(self):
        cfg = loadtest.argparse.Namespace(stations=20, rate=50.0, duration=0.4, workers=2,
                                         deadline_ms=250.0, pattern="even", burst=5, drain=0.5,
                                         retry=False, timeout=10.0)
        result = loadtest.measure_profile(cfg, (20, 50.0), 1, "even")
        capture, store_block = result["capture"], result["store"]
        self.assertEqual(capture["offered"], 20)
        self.assertEqual(capture["denominator"], 20)
        self.assertEqual(capture["started"], 20)
        self.assertEqual(store_block["stored"], 20)
        self.assertEqual(store_block["missingIds"], 0)
        self.assertEqual(capture["hitRatePct"], 100.0)
        self.assertEqual(capture["failed"], 0)
        self.assertEqual(capture["latencyMs"], capture["ackMs"], "the old key stays comparable")
        self.assertEqual(result["freshness"]["unknown"], 0)
        self.assertEqual(result["freshness"]["dated"], 20)
        report = loadtest.render_report([result], type("Args", (), {
            "repeat": 1, "duration": 0.4, "workers": 2, "deadline_ms": 250.0, "drain": 0.5,
            "matrix": False, "burst_compare": False, "stations": 20, "rate": 50.0,
            "pattern": "even"})())
        self.assertIn("Fristquote", report)
        self.assertIn("SYNTHETISCH", report)
        self.assertIn("Datenalter", report)


if __name__ == "__main__":
    unittest.main()