"""Regression checks for capture semantics and the public HTTP boundary."""
import concurrent.futures
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from server import Handler, Store, ThreadingHTTPServer


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / "test.sqlite3")
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.http.store = self.store
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.http.server_port}"

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
        self.temp.cleanup()

    def request(self, path, body=None, headers=None):
        request = urllib.request.Request(self.url + path,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json", **(headers or {})})
        return urllib.request.urlopen(request)

    def test_concurrent_duplicate_and_reboot(self):
        event = dict(schemaVersion=1, kind="telemetry", nodeId="test", bootId="a", messageId="1")
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            rows = list(pool.map(lambda _: self.store.append(event), range(12)))
        self.assertEqual(sum(row["duplicate"] for row in rows), 11)
        self.assertFalse(self.store.append(dict(event, bootId="b"))["duplicate"])
        self.assertEqual(len(self.store.events()), 13)

    def test_unknown_identity_and_raw(self):
        event = dict(schemaVersion=1, kind="telemetry", nodeId="test")
        for _ in range(2):
            row = self.store.append(event)
            self.assertFalse(row["duplicate"])
            self.assertFalse(row["dedupeAvailable"])
        self.store.append(dict(schemaVersion=1, kind="raw", raw="unparsed hardware output"))
        self.assertEqual(len(self.store.events()), 3)

    def test_http_rejects_invalid_event_and_cross_origin(self):
        bad = dict(schemaVersion=1, kind="telemetry", nodeId="test",
                   readings=[dict(name="x", unit="V", value=True)])
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.request("/api/events", bad)
        self.assertEqual(caught.exception.code, 400)
        self.assertEqual(self.store.events(), [])
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.request("/api/state", headers={"Origin": "https://example.com"})
        self.assertEqual(caught.exception.code, 403)

    def test_event_export_survives_restart(self):
        event = dict(schemaVersion=1, kind="telemetry", nodeId="test",
                     generatedAt="2020-01-01T00:00:00Z", readings=[])
        with self.request("/api/events", event) as response:
            stored = json.load(response)
        with self.request("/api/export") as response:
            exported = json.load(response)
        self.assertEqual(exported["events"], [stored])
        reopened = Store(self.store.path)
        self.assertEqual(reopened.events(), [stored])

    def test_wind_endpoint_uses_recorded_profile_offline(self):
        with self.request("/api/wind?profile=wind-forecast-sample.json&hours=1&mode=float") as response:
            data = json.load(response)
        self.assertEqual(data["mode"], "float")
        self.assertEqual(data["float_level"], 850)
        self.assertTrue(data["track"])
        self.assertEqual(data["provenance"]["model"], "icon_eu")

    def test_flight_plan_requires_a_target_and_valid_profile(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.request("/api/flight-plan", {"lat": 52.5, "lon": 13.4})
        self.assertEqual(caught.exception.code, 400)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.request("/api/wind?profile=../server.py")
        self.assertEqual(caught.exception.code, 400)

    def test_work_prevents_lost_update(self):
        item = dict(kind="decision", status="open", title="Choose user", owner="", notes="Mentor input pending")
        saved = self.store.save_work(item)
        self.store.save_work(dict(item, **saved, status="done"))
        with self.assertRaises(FileExistsError):
            self.store.save_work(dict(item, **saved))
        self.assertEqual(self.store.work()[0]["status"], "done")


if __name__ == "__main__":
    unittest.main()
