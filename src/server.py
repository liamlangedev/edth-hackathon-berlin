"""Local, dependency-free telemetry capture and project workspace."""
import argparse
import json
import re
import sqlite3
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

import domain
import wind
from domain import require_text, validate_event  # noqa: F401  (public, used by older callers)
from store import Conflict, NotFound, Store

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT.parent / "data"
MAP_DIR = DATA_DIR / "map"
DEFAULT_PROFILE = "wind-forecast-sample.json"
BODY_LIMIT = 65536
CONFIG_BODY_LIMIT = 4 * 1024 * 1024
IMPORT_LIMIT = 512 * 1024 * 1024
PROFILE_DISTANCE_WARNING_M = 50_000.0

STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/capture.js": ("capture.js", "text/javascript; charset=utf-8"),
          "/map.js": ("map.js", "text/javascript; charset=utf-8"),
          "/demo-plan.js": ("demo-plan.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8"),
          "/demo-plan.css": ("demo-plan.css", "text/css; charset=utf-8")}
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def recorded_profile(name):
    """Load a recorded forecast from data/ by bare file name (offline path)."""
    if not isinstance(name, str) or not name or "/" in name or "\\" in name or name.startswith("."):
        raise ValueError("profile must be a plain file name inside data/")
    path = DATA_DIR / name
    if path.suffix != ".json" or not path.is_file():
        raise ValueError("unknown recorded profile")
    return wind.load_profile(str(path))


def recorded_profiles():
    out = []
    for path in sorted(DATA_DIR.glob("*.json")):
        try:
            profile = wind.load_profile(str(path))
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            continue
        out.append({"name": path.name, "provenance": profile.get("provenance"),
                    "latitude": profile.get("latitude"), "longitude": profile.get("longitude"),
                    "levels": profile.get("levels"), "hours": len(profile.get("hours") or []),
                    "firstHour": (profile.get("hours") or [{}])[0].get("time")})
    return out


def map_background():
    manifest = MAP_DIR / "map.json"
    if not manifest.is_file():
        return {"available": False,
                "reason": "Kein Offline-Kartenhintergrund unter data/map/map.json hinterlegt. "
                          "Karte zeigt Koordinatengitter ohne Hintergrund."}
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        image = data["image"]
        bounds = data["bounds"]
        for key in ("south", "west", "north", "east"):
            domain.finite_number(bounds[key], f"bounds.{key}")
        if "/" in image or "\\" in image or Path(image).suffix.lower() not in IMAGE_TYPES:
            raise ValueError("image must be a plain png/jpg/webp file name")
        if not (MAP_DIR / image).is_file():
            raise ValueError(f"image {image} is missing")
        for key in ("source", "license"):
            require_text(data.get(key), key, 500)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        return {"available": False, "reason": f"Kartenhintergrund fehlerhaft: {error}"}
    return {"available": True, "url": f"/map/{image}", "bounds": bounds, "source": data["source"],
            "license": data["license"], "attribution": data.get("attribution", ""),
            "retrievedAt": data.get("retrievedAt")}


def parse_at(value):
    if value is None or value == "":
        return None
    try:
        return domain.finite_number(float(value), "at")
    except ValueError:
        return domain.parse_iso(value, "at")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def headers_common(self, content_type):
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "img-src 'self' data:; object-src 'none'; frame-ancestors 'none'")

    def respond(self, status, data, content_type="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else json.dumps(data, allow_nan=False, ensure_ascii=False).encode()
        self.send_response(status)
        self.headers_common(content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        host = self.headers.get("Host", "")
        expected = {f"localhost:{self.server.server_port}", f"127.0.0.1:{self.server.server_port}"}
        origin = self.headers.get("Origin")
        return host in expected and (origin is None or origin == f"http://{host}")

    @property
    def store(self):
        return self.server.store

    # ------------------------------------------------------------------ GET
    def do_GET(self):
        if not self.allowed():
            return self.respond(403, {"error": "Local same-origin access required"})
        split = urlsplit(self.path)
        path, query = split.path, parse_qs(split.query)
        q = lambda key, default=None: query.get(key, [default])[0]  # noqa: E731
        try:
            if path == "/api/state":
                return self.respond(200, {"events": self.store.events(2000), "work": self.store.work(),
                                          "serverTime": time.time(), "windowLimit": 2000})
            if path == "/api/export":
                return self.respond(200, {"schemaVersion": 1, "exportedAt": time.time(),
                                          "events": self.store.events(), "work": self.store.work()})
            if path == "/api/wind":
                return self.wind_track(query)
            if path == "/api/wind/profile":
                return self.wind_profile_context(query)
            if path == "/api/weather-context":
                return self.weather_context(query)
            if path == "/api/runs":
                return self.respond(200, {"runs": self.store.runs(), "activeRunId": self.store.active_run_id(create=False)})
            if path == "/api/profiles":
                return self.respond(200, {"profiles": recorded_profiles(), "default": DEFAULT_PROFILE})
            if path == "/api/map":
                return self.respond(200, map_background())
            if path == "/api/drift-runs":
                return self.respond(200, {"driftRuns": self.store.drift_runs()})
            if path == "/api/work":
                run = q("run")
                return self.respond(200, {"work": self.store.work(int(run) if run else None)})
            if m := re.fullmatch(r"/api/work/(\d+)/history", path):
                return self.respond(200, {"history": self.store.work_history(int(m[1]))})
            if m := re.fullmatch(r"/api/events/(\d+)", path):
                return self.respond(200, self.store.event(int(m[1])))
            if m := re.fullmatch(r"/api/runs/(\d+)", path):
                run_id = int(m[1])
                return self.respond(200, {"run": self.store.run(run_id), "configVersions": self.store.config_versions(run_id)})
            if m := re.fullmatch(r"/api/runs/(\d+)/summary", path):
                return self.respond(200, self.store.summary(int(m[1]), at=parse_at(q("at"))))
            if m := re.fullmatch(r"/api/runs/(\d+)/journal", path):
                before = q("before")
                return self.respond(200, self.store.journal(int(m[1]), before=int(before) if before else None,
                                                            limit=int(q("limit", 100)), query=q("q"),
                                                            station=q("station"), kind=q("kind")))
            if m := re.fullmatch(r"/api/runs/(\d+)/positions", path):
                return self.respond(200, {"positions": self.store.positions(int(m[1]))})
            if m := re.fullmatch(r"/api/runs/(\d+)/hints", path):
                return self.respond(200, {"hints": self.store.hints(int(m[1]))})
            if m := re.fullmatch(r"/api/runs/(\d+)/handover", path):
                report = self.store.handover(int(m[1]))
                if q("format") == "markdown":
                    return self.respond(200, report["markdown"].encode(), "text/markdown; charset=utf-8")
                return self.respond(200, report)
            if m := re.fullmatch(r"/api/runs/(\d+)/export", path):
                return self.stream_export(int(m[1]), q("work") == "1")
            if m := re.fullmatch(r"/map/([A-Za-z0-9._-]+)", path):
                background = map_background()
                if not background.get("available") or background["url"] != path:
                    return self.respond(404, {"error": "Not found"})
                return self.respond(200, (MAP_DIR / m[1]).read_bytes(), IMAGE_TYPES[Path(m[1]).suffix.lower()])
        except NotFound as error:
            return self.respond(404, {"error": str(error)})
        except (ValueError, TypeError) as error:
            return self.respond(400, {"error": str(error)})
        except sqlite3.Error:
            return self.respond(503, {"error": "Datenbank nicht verfügbar"})
        if path not in STATIC:
            return self.respond(404, {"error": "Not found"})
        name, mime = STATIC[path]
        self.respond(200, (ROOT / "static" / name).read_bytes(), mime)

    def stream_export(self, run_id, include_work):
        run = self.store.run(run_id)
        chunks = self.store.export_run(run_id, include_work)
        first = next(chunks)  # fails before headers if the run cannot be read
        safe = re.sub(r"[^A-Za-z0-9_-]+", "-", run["name"]).strip("-")[:60] or "lauf"
        self.send_response(200)
        self.headers_common("application/json; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="lauf-{run_id}-{safe}.json"')
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(first.encode())
        for chunk in chunks:
            self.wfile.write(chunk.encode())
        self.close_connection = True

    # ------------------------------------------------------------------ POST
    def do_POST(self):
        if not self.allowed():
            return self.respond(403, {"error": "Local same-origin access required"})
        path = urlsplit(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json":
                return self.respond(415, {"error": "Use application/json"})
            if path == "/api/import":
                return self.import_upload(length)
            # run configurations list up to 5,000 expected stations and need more room
            limit = CONFIG_BODY_LIMIT if path == "/api/runs" or re.fullmatch(r"/api/runs/\d+/config", path) else BODY_LIMIT
            if not 0 < length <= limit:
                return self.respond(413, {"error": f"Body must contain 1–{limit} bytes"})
            payload = json.loads(self.rfile.read(length))
            if path == "/api/events":
                row = self.store.append(payload, origin="capture" if isinstance(payload, dict) and payload.get("sessionId") else "http")
                return self.respond(200 if row.get("replayed") else 201, row)
            if path == "/api/work":
                return self.respond(200, self.store.save_work(payload))
            if path == "/api/flight-plan":
                return self.respond(200, self.flight_plan(payload))
            if path == "/api/drift-runs":
                return self.respond(201, self.drift_run(payload))
            if path == "/api/runs":
                return self.respond(201, self.store.create_run(payload))
            if path == "/api/sessions":
                return self.respond(201, self.store.start_session(payload))
            if path == "/api/positions":
                return self.respond(201, self.store.add_position(payload))
            if m := re.fullmatch(r"/api/runs/(\d+)/config", path):
                return self.respond(200, self.store.update_config(int(m[1]), payload))
            if m := re.fullmatch(r"/api/runs/(\d+)/end", path):
                return self.respond(200, self.store.end_run(int(m[1])))
            if m := re.fullmatch(r"/api/runs/(\d+)/activate", path):
                return self.respond(200, self.store.activate(int(m[1])))
            if m := re.fullmatch(r"/api/sessions/(\d+)/alive", path):
                return self.respond(200, self.store.session_alive(int(m[1])))
            if m := re.fullmatch(r"/api/sessions/(\d+)/end", path):
                return self.respond(200, self.store.end_session(int(m[1]), payload))
            if m := re.fullmatch(r"/api/hints/(\d+)/ack", path):
                return self.respond(200, self.store.acknowledge_hint(int(m[1]), payload))
            self.respond(404, {"error": "Not found"})
        except (FileExistsError, Conflict) as error:
            self.respond(409, {"error": str(error)})
        except NotFound as error:
            self.respond(404, {"error": str(error)})
        except (ValueError, TypeError, OverflowError, KeyError) as error:
            self.respond(400, {"error": str(error)})
        except (URLError, OSError) as error:
            self.respond(502, {"error": f"Forecast unavailable: {error}"})
        except sqlite3.Error:
            self.respond(503, {"error": "Database unavailable; event was not acknowledged"})

    def import_upload(self, length):
        if not 0 < length <= IMPORT_LIMIT:
            return self.respond(413, {"error": f"Import must contain 1–{IMPORT_LIMIT} bytes"})
        name = self.headers.get("X-File-Name", "import.json")
        name = re.sub(r"[^A-Za-z0-9._ -]+", "_", name)[:120] or "import.json"
        with tempfile.TemporaryFile() as spool:
            remaining = length
            while remaining:
                chunk = self.rfile.read(min(1 << 20, remaining))
                if not chunk:
                    return self.respond(400, {"error": "Upload abgebrochen; nichts wurde importiert"})
                spool.write(chunk)
                remaining -= len(chunk)
            spool.seek(0)
            try:
                data = json.load(spool)
            except (json.JSONDecodeError, UnicodeDecodeError) as error:
                return self.respond(400, {"error": f"Datei ist kein gültiges JSON ({error}); nichts wurde importiert"})
        return self.respond(201, self.store.import_run(data, source_name=name))

    # ------------------------------------------------------------------ wind
    def profile_for(self, params, defaults):
        """Live forecast by coordinate, or a recorded profile for offline use."""
        if params.get("profile"):
            return recorded_profile(params["profile"][0])
        return wind.fetch_profile(float(params.get("lat", [defaults[0]])[0]),
                                  float(params.get("lon", [defaults[1]])[0]))

    def weather_context(self, query):
        """Fetch current public forecast context for a user-supplied demo location."""
        try:
            lat = float(query.get("lat", ["52.52"])[0])
            lon = float(query.get("lon", ["13.405"])[0])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("latitude/longitude outside valid range")
            profile = wind.fetch_profile(lat, lon)
            hours = []
            for hour in profile.get("hours", []):
                levels = {}
                for level, value in hour.get("levels", {}).items():
                    if not isinstance(value, dict):
                        continue
                    speed, direction, height = value.get("speed_ms"), value.get("from_deg"), value.get("height_m")
                    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (speed, direction, height)):
                        levels[str(level)] = {"speed_ms": speed, "from_deg": direction, "height_m": height}
                hours.append({"time": hour.get("time"), "levels": levels})
            return self.respond(200, {"latitude": profile.get("latitude"), "longitude": profile.get("longitude"),
                                      "elevation": profile.get("elevation"), "levels": profile.get("levels"),
                                      "provenance": profile.get("provenance"), "hours": hours})
        except (ValueError, TypeError) as error:
            return self.respond(400, {"error": str(error)})
        except (URLError, OSError) as error:
            return self.respond(502, {"error": f"Forecast unavailable: {error}"})

    def wind_profile_context(self, query):
        """Return a compact forecast context for a stationary trial, not a flight plan."""
        try:
            name = query.get("profile", [DEFAULT_PROFILE])[0]
            profile = recorded_profile(name)
        except (ValueError, TypeError, KeyError) as error:
            return self.respond(400, {"error": str(error)})
        raw_hours = profile.get("hours")
        if not isinstance(raw_hours, list):
            return self.respond(400, {"error": "Recorded profile hours must be a list"})
        hours = []
        for hour in raw_hours:
            if not isinstance(hour, dict) or not isinstance(hour.get("levels"), dict):
                return self.respond(400, {"error": "Recorded profile hour/levels have an invalid shape"})
            levels = {}
            for level, value in hour["levels"].items():
                if not isinstance(value, dict):
                    return self.respond(400, {"error": "Recorded profile level must be an object"})
                speed, direction, height = value.get("speed_ms"), value.get("from_deg"), value.get("height_m")
                if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (speed, direction, height)):
                    levels[str(level)] = {"speed_ms": speed, "from_deg": direction, "height_m": height}
            hours.append({"time": hour.get("time"), "levels": levels})
        return self.respond(200, {"profileName": name, "provenance": profile.get("provenance"),
                                  "latitude": profile.get("latitude"), "longitude": profile.get("longitude"),
                                  "elevation": profile.get("elevation"), "levels": profile.get("levels"),
                                  "hours": hours})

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

    def drift_run(self, payload):
        """Model a drift track (and optional release plan) and keep it as its own artefact."""
        if not isinstance(payload, dict):
            raise ValueError("drift request must be an object")
        fallback = None
        if payload.get("profile"):
            profile = recorded_profile(payload["profile"])
            source = "recorded"
        else:
            lat = domain.finite_number(payload.get("launchLat", 52.52), "launchLat")
            lon = domain.finite_number(payload.get("launchLon", 13.41), "launchLon")
            try:
                profile = wind.fetch_profile(lat, lon)
                source = "live"
            except (URLError, OSError, ValueError) as error:
                if payload.get("allowFallback", True) is False:
                    raise
                profile = recorded_profile(DEFAULT_PROFILE)
                source = "recorded"
                fallback = {"used": True, "profile": DEFAULT_PROFILE,
                            "reason": f"Live-Vorhersage nicht erreichbar: {error}"}
        launch = (domain.finite_number(payload.get("launchLat", profile["latitude"]), "launchLat"),
                  domain.finite_number(payload.get("launchLon", profile["longitude"]), "launchLon"))
        domain.validate_position({"lat": launch[0], "lon": launch[1]})
        mode = payload.get("mode", "float")
        level = int(payload.get("floatLevel", 850))
        hours = domain.finite_number(payload.get("hours", 3.0), "hours")
        if not 0 < hours <= 48:
            raise ValueError("hours must be within 0-48")
        rise = domain.finite_number(payload.get("riseMetersPerMinute", 300.0), "riseMetersPerMinute")
        start_hour = int(payload.get("startHour", 0))
        wind_error = domain.finite_number(payload.get("windError", 0.15), "windError")
        direction_error = domain.finite_number(payload.get("directionErrorDeg", 10.0), "directionErrorDeg")
        warnings = []
        distance = wind.haversine_m(launch, (profile["latitude"], profile["longitude"]))
        if distance > PROFILE_DISTANCE_WARNING_M:
            warnings.append(f"Startpunkt liegt {distance / 1000:.0f} km vom Profilort "
                            f"({profile['latitude']:.2f}, {profile['longitude']:.2f}) entfernt; Windsäule gilt dort nur eingeschränkt.")
        track = wind.simulate(profile, mode=mode, float_level=level, launch=launch, start_hour=start_hour,
                              duration_s=hours * 3600.0, rise_m_per_min=rise)
        if len(track["track"]) - 1 < int(hours * 3600.0 / 30.0):
            warnings.append("Spur endet vor der gewünschten Dauer: Vorhersagezeitraum des Profils überschritten.")
        plan = None
        if payload.get("targetLat") is not None and payload.get("targetLon") is not None:
            target = (domain.finite_number(payload["targetLat"], "targetLat"),
                      domain.finite_number(payload["targetLon"], "targetLon"))
            domain.validate_position({"lat": target[0], "lon": target[1]})
            plan = wind.plan_release(profile, target, launch=launch, mode=mode, float_level=level,
                                     arrival_s=hours * 3600.0, rise_m_per_min=rise,
                                     wind_error=wind_error, direction_error_deg=direction_error)
        request = {k: payload.get(k) for k in ("launchLat", "launchLon", "targetLat", "targetLon", "mode",
                                                "floatLevel", "hours", "riseMetersPerMinute", "startHour",
                                                "windError", "directionErrorDeg", "profile")}
        result = {"label": "MODELLED — NOT A MEASUREMENT", "profileSource": source, "fallback": fallback,
                  "provenance": profile["provenance"],
                  "profileLocation": [profile["latitude"], profile["longitude"]],
                  "warnings": warnings, "track": track, "plan": plan}
        result["id"] = self.store.save_drift(request, result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=ROOT.parent / ".local" / "workspace.sqlite3")
    args = parser.parse_args()
    args.db.parent.mkdir(parents=True, exist_ok=True)
    store = Store(args.db)
    report = store.migration_report
    if report["from"] != report["to"]:
        print(f"Datenbank migriert: Schema {report['from']} -> {report['to']}"
              + (f", Sicherung {report['backup']}" if report["backup"] else ""), flush=True)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.store = store
    print(f"Dashboard http://localhost:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
