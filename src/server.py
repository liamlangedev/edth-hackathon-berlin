"""Local, dependency-free telemetry capture and project workspace."""
import argparse
import json
import math
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

import wind

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT.parent / "data"


def recorded_profile(name):
    """Load a recorded forecast from data/ by bare file name (offline path)."""
    if not isinstance(name, str) or not name or "/" in name or "\\" in name or name.startswith("."):
        raise ValueError("profile must be a plain file name inside data/")
    path = DATA_DIR / name
    if path.suffix != ".json" or not path.is_file():
        raise ValueError("unknown recorded profile")
    return wind.load_profile(str(path))


def require_text(value, name, limit=200):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{name} requires text, maximum {limit} characters")
    return value.strip()


def validate_event(event):
    if not isinstance(event, dict) or event.get("schemaVersion") != 1:
        raise ValueError("schemaVersion must be 1")
    if event.get("kind") not in ("raw", "heartbeat", "telemetry"):
        raise ValueError("kind must be raw, heartbeat or telemetry")
    if event["kind"] != "raw":
        require_text(event.get("nodeId"), "nodeId")
    for key in ("nodeId", "bootId", "messageId"):
        if event.get(key) is not None:
            require_text(event[key], key)
    if event.get("raw") is not None and not isinstance(event["raw"], str):
        raise ValueError("raw must be text")
    generated = event.get("generatedAt")
    if generated is not None:
        if not isinstance(generated, str):
            raise ValueError("generatedAt must be an ISO timestamp with timezone")
        stamp = datetime.fromisoformat(generated.replace("Z", "+00:00"))
        if stamp.tzinfo is None or stamp.timestamp() > time.time() + 5:
            raise ValueError("generatedAt requires a timezone and cannot be in the future")
    readings = event.get("readings", [])
    if not isinstance(readings, list) or len(readings) > 64:
        raise ValueError("readings must be a list with at most 64 values")
    for reading in readings:
        if not isinstance(reading, dict):
            raise ValueError("Each reading must be an object")
        require_text(reading.get("name"), "reading.name")
        require_text(reading.get("unit"), "reading.unit")
        value = reading.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("reading.value must be finite and numeric")
    path = event.get("reportedPath", [])
    if not isinstance(path, list) or len(path) > 32:
        raise ValueError("reportedPath must be a list with at most 32 nodes")
    for node in path:
        require_text(node, "reportedPath node")
    return event


class Store:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY, received REAL NOT NULL,
                    payload TEXT NOT NULL, duplicate INTEGER NOT NULL,
                    identity TEXT
                );
                CREATE INDEX IF NOT EXISTS event_identity ON events(identity);
                CREATE TABLE IF NOT EXISTS work (
                    id INTEGER PRIMARY KEY, version INTEGER NOT NULL,
                    payload TEXT NOT NULL
                );
            """)

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def append(self, payload):
        validate_event(payload)
        identity = None
        if payload["kind"] != "raw" and all(payload.get(k) for k in ("nodeId", "bootId", "messageId")):
            identity = json.dumps([payload[k] for k in ("nodeId", "bootId", "messageId")])
        received = time.time()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            duplicate = bool(identity and db.execute("SELECT 1 FROM events WHERE identity=?", (identity,)).fetchone())
            row = db.execute("INSERT INTO events(received,payload,duplicate,identity) VALUES(?,?,?,?)",
                             (received, json.dumps(payload, allow_nan=False), duplicate, identity))
            return {"id": row.lastrowid, "receivedAt": received, "event": payload,
                    "duplicate": duplicate, "dedupeAvailable": identity is not None}

    def events(self, limit=None):
        query = "SELECT id, received, payload, duplicate, identity FROM events ORDER BY id DESC"
        args = ()
        if limit is not None:
            query += " LIMIT ?"
            args = (limit,)
        with closing(self.connect()) as db:
            return [{"id": row[0], "receivedAt": row[1], "event": json.loads(row[2]),
                     "duplicate": bool(row[3]), "dedupeAvailable": row[4] is not None}
                    for row in db.execute(query, args)]

    def work(self):
        with closing(self.connect()) as db:
            return [dict(json.loads(row[2]), id=row[0], version=row[1])
                    for row in db.execute("SELECT id,version,payload FROM work ORDER BY id")]

    def save_work(self, item):
        if not isinstance(item, dict):
            raise ValueError("Work item must be an object")
        title = require_text(item.get("title"), "title")
        if item.get("kind") not in ("task", "decision"):
            raise ValueError("kind must be task or decision")
        if item.get("status") not in ("open", "active", "done"):
            raise ValueError("Unknown status")
        for key in ("owner", "notes"):
            if not isinstance(item.get(key, ""), str) or len(item.get(key, "")) > 8000:
                raise ValueError(f"Invalid {key}")
        payload = json.dumps({"title": title, "kind": item["kind"], "status": item["status"],
                              "owner": item.get("owner", ""), "notes": item.get("notes", "")})
        with closing(self.connect()) as db, db:
            if item.get("id") is None:
                row = db.execute("INSERT INTO work(version,payload) VALUES(1,?)", (payload,))
                return {"id": row.lastrowid, "version": 1}
            row = db.execute("UPDATE work SET version=version+1,payload=? WHERE id=? AND version=?",
                             (payload, item["id"], item.get("version")))
            if row.rowcount != 1:
                raise FileExistsError("Item changed in another window. Reload before editing.")
            return {"id": item["id"], "version": item["version"] + 1}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def respond(self, status, data, content_type="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        host = self.headers.get("Host", "")
        expected = {f"localhost:{self.server.server_port}", f"127.0.0.1:{self.server.server_port}"}
        origin = self.headers.get("Origin")
        return host in expected and (origin is None or origin == f"http://{host}")

    def do_GET(self):
        if not self.allowed():
            return self.respond(403, {"error": "Local same-origin access required"})
        path = urlsplit(self.path).path
        if path == "/api/state":
            return self.respond(200, {"events": self.server.store.events(2000),
                                      "work": self.server.store.work(), "serverTime": time.time(),
                                      "windowLimit": 2000})
        if path == "/api/export":
            return self.respond(200, {"schemaVersion": 1, "exportedAt": time.time(),
                                      "events": self.server.store.events(), "work": self.server.store.work()})
        if path == "/api/wind":
            return self.wind_track(parse_qs(urlsplit(self.path).query))
        assets = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                  "/style.css": ("style.css", "text/css; charset=utf-8")}
        if path not in assets:
            return self.respond(404, {"error": "Not found"})
        name, mime = assets[path]
        self.respond(200, (ROOT / "static" / name).read_bytes(), mime)

    def do_POST(self):
        if not self.allowed():
            return self.respond(403, {"error": "Local same-origin access required"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 65536:
                return self.respond(413, {"error": "Body must contain 1–65536 bytes"})
            if self.headers.get_content_type() != "application/json":
                return self.respond(415, {"error": "Use application/json"})
            payload = json.loads(self.rfile.read(length))
            if self.path == "/api/events":
                return self.respond(201, self.server.store.append(payload))
            if self.path == "/api/work":
                return self.respond(200, self.server.store.save_work(payload))
            if self.path == "/api/flight-plan":
                return self.respond(200, self.flight_plan(payload))
            self.respond(404, {"error": "Not found"})
        except FileExistsError as error:
            self.respond(409, {"error": str(error)})
        except (ValueError, TypeError, OverflowError) as error:
            self.respond(400, {"error": str(error)})
        except (URLError, OSError) as error:
            self.respond(502, {"error": f"Forecast unavailable: {error}"})
        except sqlite3.Error:
            self.respond(503, {"error": "Database unavailable; event was not acknowledged"})

    def profile_for(self, params, defaults):
        """Live forecast by coordinate, or a recorded profile for offline use."""
        if params.get("profile"):
            return recorded_profile(params["profile"][0])
        return wind.fetch_profile(float(params.get("lat", [defaults[0]])[0]),
                                  float(params.get("lon", [defaults[1]])[0]))

    def wind_track(self, query):
        try:
            profile = self.profile_for(query, (52.52, 13.41))
            result = wind.simulate(
                profile, mode=query.get("mode", ["float"])[0],
                float_level=int(query.get("float_level", [850])[0]),
                duration_s=float(query.get("hours", [3.0])[0]) * 3600.0,
                rise_m_per_min=float(query.get("rise_m_per_min", [300.0])[0]))
        except (ValueError, TypeError) as error:
            return self.respond(400, {"error": str(error)})
        except (URLError, OSError) as error:
            return self.respond(502, {"error": f"Forecast unavailable: {error}"})
        return self.respond(200, {"provenance": profile["provenance"], **result})

    def flight_plan(self, payload):
        if not isinstance(payload, dict):
            raise ValueError("flight plan must be an object")
        for key in ("targetLat", "targetLon"):
            if key not in payload:
                raise ValueError(f"{key} is required")
        if payload.get("profile"):
            profile = recorded_profile(payload["profile"])
        else:
            profile = wind.fetch_profile(float(payload.get("lat", 52.52)),
                                         float(payload.get("lon", 13.41)))
        plan = wind.plan_release(profile, (float(payload["targetLat"]), float(payload["targetLon"])),
                                 mode=payload.get("mode", "float"),
                                 float_level=int(payload.get("floatLevel", 850)),
                                 arrival_s=float(payload.get("hours", 3.0)) * 3600.0,
                                 rise_m_per_min=float(payload.get("riseMetersPerMinute", 300.0)),
                                 wind_error=float(payload.get("windError", 0.15)),
                                 direction_error_deg=float(payload.get("directionErrorDeg", 10.0)))
        return {"provenance": profile["provenance"], **plan}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=ROOT.parent / ".local" / "workspace.sqlite3")
    args = parser.parse_args()
    args.db.parent.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.store = Store(args.db)
    print(f"Dashboard http://localhost:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
