"""SQLite persistence: schema migration, runs, capture, positions, hints, work.

The event history is the source of truth. Station, channel and result state is
derived from it by :mod:`domain` and never stored as the only copy.
"""
import hashlib
import json
import math
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

import domain

SCHEMA_VERSION = 3
ALIVE_GRACE_S = 10.0
SESSION_EXPIRY_S = 15.0
HOST_CLOCK_SKEW_S = 3600.0


class Conflict(FileExistsError):
    """A request contradicts stored state (HTTP 409).

    Subclasses FileExistsError so existing callers of save_work keep working.
    """


class NotFound(Exception):
    """Unknown object (HTTP 404)."""


# test hook: raise inside the migration to prove it is atomic
_MIGRATION_FAULT = None


def _json(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=False, sort_keys=False)


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Store:
    def __init__(self, path, backup_dir=None):
        self.path = Path(path)
        self.backup_dir = Path(backup_dir) if backup_dir else self.path.parent
        self._event_cache = {}
        self._accumulators = {}
        self._cache_lock = threading.RLock()
        self.incremental = True  # tests switch this off to compare against full evaluation
        self.migration_report = self.migrate()
        self.close_orphaned_sessions()

    # ------------------------------------------------------------------ infra
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def _tables(self, db):
        return {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def schema_version(self):
        with closing(self.connect()) as db:
            tables = self._tables(db)
            if "schema_meta" not in tables:
                return 1 if "events" in tables else 0
            row = db.execute("SELECT value FROM schema_meta WHERE key='schemaVersion'").fetchone()
            return int(row[0]) if row else 1

    def backup(self, label):
        """Consistent online copy of the database next to it."""
        stamp = time.strftime("%Y%m%d-%H%M%S")
        target = self.backup_dir / f"{self.path.stem}.backup-{label}-{stamp}{self.path.suffix}"
        counter = 1
        while target.exists():
            target = self.backup_dir / f"{self.path.stem}.backup-{label}-{stamp}-{counter}{self.path.suffix}"
            counter += 1
        with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(target)) as dest:
            source.backup(dest)
        return target

    def migrate(self):
        version = self.schema_version()
        report = {"from": version, "to": SCHEMA_VERSION, "backup": None}
        if version == SCHEMA_VERSION:
            with closing(self.connect()) as db:
                db.execute("PRAGMA journal_mode=WAL")
                self._ensure_indexes(db)
            return report
        if version > SCHEMA_VERSION:
            raise RuntimeError(f"Database schema {version} is newer than this program ({SCHEMA_VERSION})")
        if version == 1:
            report["backup"] = str(self.backup("schema1"))
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if version == 0:
                    db.execute("""CREATE TABLE events (id INTEGER PRIMARY KEY, received REAL NOT NULL,
                                  payload TEXT NOT NULL, duplicate INTEGER NOT NULL, identity TEXT)""")
                    db.execute("CREATE TABLE work (id INTEGER PRIMARY KEY, version INTEGER NOT NULL, payload TEXT NOT NULL)")
                self._create_v2(db)
                if version == 1:
                    self._migrate_legacy_rows(db)
                    if _MIGRATION_FAULT:
                        _MIGRATION_FAULT()
                db.execute("INSERT OR REPLACE INTO schema_meta(key,value) VALUES('schemaVersion',?)",
                           (str(SCHEMA_VERSION),))
                db.execute("INSERT OR REPLACE INTO schema_meta(key,value) VALUES('migratedAt',?)",
                           (str(time.time()),))
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise
            db.execute("PRAGMA journal_mode=WAL")
            self._ensure_indexes(db)
        return report

    def _ensure_indexes(self, db):
        """Idempotent index set; safe on every start (also for existing schema-2 files)."""
        # without (identity, run_id) the planner scans the whole run for every duplicate check
        db.execute("CREATE INDEX IF NOT EXISTS event_identity_run ON events(identity, run_id)")

    def _create_v2(self, db):
        for column, decl in (("run_id", "INTEGER"), ("capture_id", "TEXT"), ("session_id", "INTEGER"),
                             ("stored", "REAL"), ("source_time", "REAL"), ("time_quality", "TEXT"),
                             ("content", "TEXT"), ("conflict", "INTEGER NOT NULL DEFAULT 0"),
                             ("origin", "TEXT"), ("envelope_hash", "TEXT")):
            existing = {row[1] for row in db.execute("PRAGMA table_info(events)")}
            if column not in existing:
                db.execute(f"ALTER TABLE events ADD COLUMN {column} {decl}")
        for column, decl in (("run_id", "INTEGER"), ("station", "TEXT")):
            existing = {row[1] for row in db.execute("PRAGMA table_info(work)")}
            if column not in existing:
                db.execute(f"ALTER TABLE work ADD COLUMN {column} {decl}")
        # executescript() would COMMIT the open transaction; run statements singly
        # so an interrupted migration leaves no half-created schema behind.
        script = """
            CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS event_identity ON events(identity);
            CREATE INDEX IF NOT EXISTS event_run ON events(run_id, id);
            CREATE UNIQUE INDEX IF NOT EXISTS event_capture ON events(capture_id) WHERE capture_id IS NOT NULL;
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, purpose TEXT NOT NULL DEFAULT '',
                mode TEXT NOT NULL, started REAL NOT NULL, ended REAL, created REAL NOT NULL,
                origin TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS run_configs (
                run_id INTEGER NOT NULL REFERENCES runs(id), version INTEGER NOT NULL,
                created REAL NOT NULL, author TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
                config TEXT NOT NULL, PRIMARY KEY(run_id, version));
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id),
                adapter TEXT NOT NULL, baud INTEGER, started REAL NOT NULL, ended REAL,
                end_reason TEXT, last_stored REAL, last_alive REAL, lines INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id),
                station TEXT NOT NULL, lat REAL, lon REAL, area TEXT, source TEXT NOT NULL,
                observed REAL, recorded REAL NOT NULL, accuracy REAL, note TEXT NOT NULL DEFAULT '',
                author TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS hints (
                id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id),
                rule TEXT NOT NULL, subject TEXT NOT NULL, state TEXT NOT NULL,
                first_seen REAL NOT NULL, last_seen REAL NOT NULL, resolved_at REAL,
                data TEXT NOT NULL, history TEXT NOT NULL, acks TEXT NOT NULL DEFAULT '[]',
                UNIQUE(run_id, rule, subject));
            CREATE TABLE IF NOT EXISTS work_history (
                id INTEGER PRIMARY KEY, work_id INTEGER NOT NULL, version INTEGER NOT NULL,
                payload TEXT NOT NULL, run_id INTEGER, station TEXT, replaced_at REAL NOT NULL,
                reason TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS drift_runs (
                id INTEGER PRIMARY KEY, created REAL NOT NULL, request TEXT NOT NULL,
                result TEXT NOT NULL, note TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY, created REAL NOT NULL, kind TEXT NOT NULL,
                label TEXT NOT NULL, payload TEXT NOT NULL);
        """
        for statement in script.split(";"):
            if statement.strip():
                db.execute(statement)

    def _migrate_legacy_rows(self, db):
        rows = db.execute("SELECT id, received, payload, identity FROM events WHERE run_id IS NULL ORDER BY id").fetchall()
        if not rows:
            return
        first = min(r[1] for r in rows)
        last = max(r[1] for r in rows)
        now = time.time()
        run_id = db.execute(
            "INSERT INTO runs(name,purpose,mode,started,ended,created,origin,notes) VALUES(?,?,?,?,?,?,?,?)",
            ("Historische Aufzeichnung (vor Schema 2)", "Automatisch bei der Migration angelegt",
             "historical", first, last, now, "migration-schema1",
             "Adapter, Erfassungssitzungen und Herkunft dieser Ereignisse sind unbekannt.")).lastrowid
        db.execute("INSERT INTO run_configs(run_id,version,created,author,reason,config) VALUES(?,?,?,?,?,?)",
                   (run_id, 1, first, "migration", "Kein Sollbestand bekannt", _json(domain.empty_config())))
        contents = {}
        for event_id, received, payload, identity in rows:
            event = json.loads(payload)
            stamp, quality = domain.source_time(event, received)
            content = domain.content_key(event)
            conflict = 0
            if identity:
                seen = contents.setdefault(identity, set())
                if seen and content not in seen:
                    conflict = 1
                seen.add(content)
            db.execute("""UPDATE events SET run_id=?, stored=received, source_time=?, time_quality=?,
                          content=?, conflict=?, origin='legacy' WHERE id=?""",
                       (run_id, stamp, quality, content, conflict, event_id))

    def close_orphaned_sessions(self):
        """Sessions left open by a previous process end at their last proof of life."""
        with closing(self.connect()) as db:
            db.execute("""UPDATE sessions SET ended=MAX(started, COALESCE(last_alive, started), COALESCE(last_stored, started)),
                          end_reason='Dienst neu gestartet: Ende unklar, letzter Lebensnachweis verwendet'
                          WHERE ended IS NULL""")

    # ------------------------------------------------------------------ runs
    def _run_row(self, row):
        return {"id": row[0], "name": row[1], "purpose": row[2], "mode": row[3], "startedAt": row[4],
                "endedAt": row[5], "createdAt": row[6], "origin": row[7], "notes": row[8]}

    def runs(self):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT id,name,purpose,mode,started,ended,created,origin,notes FROM runs ORDER BY id").fetchall()
            counts = dict(db.execute("SELECT run_id, COUNT(*) FROM events GROUP BY run_id").fetchall())
            versions = dict(db.execute("SELECT run_id, MAX(version) FROM run_configs GROUP BY run_id").fetchall())
        active = self.active_run_id(create=False)
        return [dict(self._run_row(r), eventCount=counts.get(r[0], 0), configVersion=versions.get(r[0]),
                     active=r[0] == active) for r in rows]

    def run(self, run_id):
        with closing(self.connect()) as db:
            row = db.execute("SELECT id,name,purpose,mode,started,ended,created,origin,notes FROM runs WHERE id=?",
                             (run_id,)).fetchone()
        if not row:
            raise NotFound(f"Lauf {run_id} nicht gefunden")
        return self._run_row(row)

    def config_versions(self, run_id):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT version,created,author,reason,config FROM run_configs WHERE run_id=? ORDER BY version",
                              (run_id,)).fetchall()
        return [{"version": r[0], "createdAt": r[1], "author": r[2], "reason": r[3], "config": json.loads(r[4])}
                for r in rows]

    def create_run(self, item, now=None):
        if not isinstance(item, dict):
            raise ValueError("Run must be an object")
        name = domain.require_text(item.get("name"), "name").strip()
        purpose = domain.optional_text(item.get("purpose"), "purpose", 2000) or ""
        mode = item.get("mode", "live")
        if mode not in ("live", "test"):
            raise ValueError("mode must be live or test")
        config = domain.validate_config(item.get("config") or domain.empty_config())
        author = domain.optional_text(item.get("author"), "author", 200) or ""
        started = now if now is not None else time.time()
        if item.get("startedAt") is not None:
            started = domain.parse_iso(item["startedAt"], "startedAt")
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            run_id = db.execute("INSERT INTO runs(name,purpose,mode,started,created,origin) VALUES(?,?,?,?,?,?)",
                                (name, purpose, mode, started, time.time(), "local")).lastrowid
            db.execute("INSERT INTO run_configs(run_id,version,created,author,reason,config) VALUES(?,?,?,?,?,?)",
                       (run_id, 1, started, author, "Lauf angelegt", _json(config)))
            if item.get("activate", True):
                db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('activeRun',?)", (str(run_id),))
            db.execute("COMMIT")
        return self.run(run_id)

    def update_config(self, run_id, item, now=None):
        if not isinstance(item, dict):
            raise ValueError("Config update must be an object")
        config = domain.validate_config(item.get("config"))
        reason = domain.require_text(item.get("reason"), "reason", 2000)
        author = domain.optional_text(item.get("author"), "author", 200) or ""
        base = item.get("baseVersion")
        run = self.run(run_id)
        if run["mode"] in ("archive", "historical"):
            raise Conflict("Archivierte oder historische Läufe sind schreibgeschützt.")
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            latest = db.execute("SELECT MAX(version) FROM run_configs WHERE run_id=?", (run_id,)).fetchone()[0]
            if base != latest:
                db.execute("ROLLBACK")
                raise Conflict(f"Konfiguration wurde inzwischen geändert (aktuell Fassung {latest}). Neu laden.")
            db.execute("INSERT INTO run_configs(run_id,version,created,author,reason,config) VALUES(?,?,?,?,?,?)",
                       (run_id, latest + 1, now if now is not None else time.time(), author, reason, _json(config)))
            db.execute("COMMIT")
        return {"runId": run_id, "version": latest + 1}

    def end_run(self, run_id, now=None):
        run = self.run(run_id)
        if run["endedAt"] is not None:
            raise Conflict("Lauf ist bereits beendet.")
        ended = now if now is not None else time.time()
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE runs SET ended=? WHERE id=?", (ended, run_id))
            db.execute("UPDATE sessions SET ended=?, end_reason='Lauf beendet' WHERE run_id=? AND ended IS NULL",
                       (ended, run_id))
            db.execute("COMMIT")
        return self.run(run_id)

    def activate(self, run_id):
        run = self.run(run_id)
        if run["mode"] not in ("live", "test") or run["endedAt"] is not None:
            raise Conflict("Nur laufende Live- oder Testläufe können aktiv sein.")
        with closing(self.connect()) as db:
            db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('activeRun',?)", (str(run_id),))
        return run

    def active_run_id(self, create=True):
        with closing(self.connect()) as db:
            row = db.execute("SELECT value FROM settings WHERE key='activeRun'").fetchone()
            if row:
                run = db.execute("SELECT id FROM runs WHERE id=? AND ended IS NULL AND mode IN ('live','test')",
                                 (int(row[0]),)).fetchone()
                if run:
                    return run[0]
            run = db.execute("SELECT id FROM runs WHERE ended IS NULL AND mode IN ('live','test') ORDER BY id DESC").fetchone()
            if run:
                return run[0]
        if not create:
            return None
        # check-and-create atomically: concurrent first events must share one run
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            run = db.execute("SELECT id FROM runs WHERE ended IS NULL AND mode IN ('live','test') ORDER BY id DESC").fetchone()
            if run:
                db.execute("COMMIT")
                return run[0]
            now = time.time()
            run_id = db.execute("INSERT INTO runs(name,purpose,mode,started,created,origin) VALUES(?,?,?,?,?,?)",
                                ("Ad-hoc-Lauf ohne Sollbestand", "Automatisch beim ersten Empfang angelegt",
                                 "live", now, now, "auto")).lastrowid
            db.execute("INSERT INTO run_configs(run_id,version,created,author,reason,config) VALUES(?,?,?,?,?,?)",
                       (run_id, 1, now, "system", "Automatisch angelegt", _json(domain.empty_config())))
            db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('activeRun',?)", (str(run_id),))
            db.execute("COMMIT")
            return run_id

    # ------------------------------------------------------------------ sessions
    def _session_row(self, r):
        return {"id": r[0], "runId": r[1], "adapter": r[2], "baud": r[3], "startedAt": r[4],
                "endedAt": r[5], "endReason": r[6], "lastStoredAt": r[7], "lastAliveAt": r[8], "lines": r[9]}

    def sessions(self, run_id):
        with closing(self.connect()) as db:
            rows = db.execute("""SELECT id,run_id,adapter,baud,started,ended,end_reason,last_stored,last_alive,lines
                                 FROM sessions WHERE run_id=? ORDER BY id""", (run_id,)).fetchall()
        return [self._session_row(r) for r in rows]

    def session(self, session_id):
        with closing(self.connect()) as db:
            row = db.execute("""SELECT id,run_id,adapter,baud,started,ended,end_reason,last_stored,last_alive,lines
                                FROM sessions WHERE id=?""", (session_id,)).fetchone()
        if not row:
            raise NotFound(f"Sitzung {session_id} nicht gefunden")
        return self._session_row(row)

    def start_session(self, item, now=None):
        if not isinstance(item, dict):
            raise ValueError("Session must be an object")
        adapter = domain.require_text(item.get("adapter"), "adapter").strip()
        baud = item.get("baud")
        if baud is not None and (isinstance(baud, bool) or not isinstance(baud, int) or baud <= 0):
            raise ValueError("baud must be a positive integer")
        run_id = item.get("runId") or self.active_run_id()
        run = self.run(run_id)
        if run["mode"] not in ("live", "test") or run["endedAt"] is not None:
            raise Conflict("In diesen Lauf kann nicht aufgezeichnet werden.")
        now = now if now is not None else time.time()
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            for sid, alive, stored, started in db.execute(
                    "SELECT id,last_alive,last_stored,started FROM sessions WHERE adapter=? AND ended IS NULL", (adapter,)).fetchall():
                proof = max(x for x in (alive, stored, started) if x is not None)
                if now - proof <= SESSION_EXPIRY_S:
                    db.execute("ROLLBACK")
                    raise Conflict(f"Adapter {adapter!r} wird bereits in Sitzung {sid} erfasst. "
                                   "Ein zweites Fenster darf denselben Empfang nicht erneut speichern.")
                db.execute("UPDATE sessions SET ended=?, end_reason='Ohne Lebenszeichen abgelaufen' WHERE id=?",
                           (proof, sid))
            sid = db.execute("INSERT INTO sessions(run_id,adapter,baud,started,last_alive) VALUES(?,?,?,?,?)",
                             (run_id, adapter, baud, now, now)).lastrowid
            db.execute("COMMIT")
        return self.session(sid)

    def session_alive(self, session_id, now=None):
        session = self.session(session_id)
        if session["endedAt"] is not None:
            raise Conflict("Sitzung ist bereits beendet.")
        with closing(self.connect()) as db:
            db.execute("UPDATE sessions SET last_alive=? WHERE id=?", (now if now is not None else time.time(), session_id))
        return self.session(session_id)

    def end_session(self, session_id, item, now=None):
        reason = domain.require_text((item or {}).get("reason"), "reason", 500)
        session = self.session(session_id)
        if session["endedAt"] is not None:
            return session
        with closing(self.connect()) as db:
            db.execute("UPDATE sessions SET ended=?, end_reason=? WHERE id=?",
                       (now if now is not None else time.time(), reason, session_id))
        return self.session(session_id)

    # ------------------------------------------------------------------ events
    COLUMNS = "id, received, payload, duplicate, identity, run_id, capture_id, session_id, stored, source_time, time_quality, conflict, origin"

    def _event_row(self, row):
        return {"id": row[0], "receivedAt": row[1], "event": json.loads(row[2]), "duplicate": bool(row[3]),
                "dedupeAvailable": row[4] is not None, "runId": row[5], "captureId": row[6],
                "sessionId": row[7], "storedAt": row[8], "sourceTime": row[9], "timeQuality": row[10],
                "conflict": bool(row[11]), "origin": row[12]}

    def append(self, body, now=None, origin="http"):
        if not isinstance(body, dict):
            raise ValueError("Event must be an object")
        event = {k: v for k, v in body.items() if k not in ("captureId", "sessionId", "runId", "hostReceivedAt")}
        domain.validate_event(event)
        capture_id = body.get("captureId")
        if capture_id is not None:
            domain.require_text(capture_id, "captureId")
        stored = now if now is not None else time.time()
        received = stored
        if body.get("hostReceivedAt") is not None:
            host = domain.finite_number(body["hostReceivedAt"], "hostReceivedAt")
            if not stored - HOST_CLOCK_SKEW_S <= host <= stored + domain.FUTURE_TOLERANCE_S:
                raise ValueError("hostReceivedAt is not plausible for this host clock")
            received = min(host, stored)
        session_id = body.get("sessionId")
        run_id = body.get("runId")
        if session_id is not None:
            session = self.session(session_id)
            if session["endedAt"] is not None:
                raise Conflict("Erfassungssitzung ist beendet; neue Sitzung starten.")
            if run_id is not None and run_id != session["runId"]:
                raise ValueError("runId does not match the capture session")
            run_id = session["runId"]
        if run_id is None:
            run_id = self.active_run_id()
        run = self.run(run_id)
        if run["mode"] not in ("live", "test"):
            raise Conflict("Archivierte oder historische Läufe nehmen keine Ereignisse an.")
        envelope_hash = _hash({"event": event, "runId": run_id, "sessionId": session_id})
        identity = None
        if event["kind"] != "raw" and all(event.get(k) for k in ("nodeId", "bootId", "messageId")):
            identity = json.dumps([event[k] for k in ("nodeId", "bootId", "messageId")])
        content = domain.content_key(event)
        stamp, quality = domain.source_time(event, received)
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                if capture_id is not None:
                    prior = db.execute(f"SELECT {self.COLUMNS}, envelope_hash FROM events WHERE capture_id=?",
                                       (capture_id,)).fetchone()
                    if prior:
                        db.execute("ROLLBACK")
                        if prior[-1] != envelope_hash:
                            raise Conflict(f"captureId {capture_id!r} wurde bereits mit anderem Inhalt gespeichert.")
                        return dict(self._event_row(prior[:-1]), replayed=True)
                duplicate = conflict = False
                if identity:
                    known = {row[0] for row in db.execute(
                        "SELECT content FROM events WHERE identity=? AND run_id=?", (identity, run_id))}
                    duplicate = content in known
                    conflict = bool(known) and not duplicate
                event_id = db.execute(
                    """INSERT INTO events(received,payload,duplicate,identity,run_id,capture_id,session_id,stored,
                       source_time,time_quality,content,conflict,origin,envelope_hash) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (received, _json(event), duplicate, identity, run_id, capture_id, session_id, stored, stamp,
                     quality, content, conflict, origin, envelope_hash)).lastrowid
                if session_id is not None:
                    db.execute("UPDATE sessions SET last_stored=?, last_alive=?, lines=lines+1 WHERE id=?",
                               (stored, stored, session_id))
                row = db.execute(f"SELECT {self.COLUMNS} FROM events WHERE id=?", (event_id,)).fetchone()
                db.execute("COMMIT")
            except Conflict:
                raise
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return self._event_row(row)

    def events(self, limit=None, run_id=None):
        query = f"SELECT {self.COLUMNS} FROM events"
        args = []
        if run_id is not None:
            query += " WHERE run_id=?"
            args.append(run_id)
        query += " ORDER BY id DESC"
        if limit is not None:
            query += " LIMIT ?"
            args.append(limit)
        with closing(self.connect()) as db:
            return [self._event_row(row) for row in db.execute(query, args)]

    def run_events(self, run_id, db=None):
        """All events of a run in receipt order.

        Stored events never change, and ids are assigned inside serialised write
        transactions, so rows are appended in id order. The per-run cache
        therefore only reads rows newer than the last id it has seen.
        """
        own = db is None
        db = db or self.connect()
        try:
            with self._cache_lock:
                entry = self._event_cache.setdefault(run_id, {"maxId": 0, "rows": []})
                new = [self._event_row(r) for r in db.execute(
                    f"SELECT {self.COLUMNS} FROM events WHERE run_id=? AND id>? ORDER BY id",
                    (run_id, entry["maxId"]))]
                if new:
                    entry["rows"].extend(new)
                    entry["maxId"] = new[-1]["id"]
                return list(entry["rows"])
        finally:
            if own:
                db.close()

    def event(self, event_id):
        with closing(self.connect()) as db:
            row = db.execute(f"SELECT {self.COLUMNS} FROM events WHERE id=?", (event_id,)).fetchone()
        if not row:
            raise NotFound(f"Ereignis {event_id} nicht gefunden")
        return self._event_row(row)

    def journal(self, run_id, before=None, limit=100, query=None, station=None, kind=None):
        limit = max(1, min(500, int(limit)))
        where, args = ["run_id=?"], [run_id]
        if kind:
            where.append("json_extract(payload,'$.kind')=?")
            args.append(kind)
        if station:
            where.append("TRIM(json_extract(payload,'$.nodeId'))=?")
            args.append(station.strip())
        if query:
            where.append("payload LIKE ? ESCAPE '\\'")
            args.append("%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
        clause = " AND ".join(where)
        page_clause, page_args = clause, list(args)
        if before is not None:
            page_clause += " AND id<?"
            page_args.append(int(before))
        with closing(self.connect()) as db:
            rows = db.execute(f"SELECT {self.COLUMNS} FROM events WHERE {page_clause} ORDER BY id DESC LIMIT ?",
                              page_args + [limit + 1]).fetchall()
            total = db.execute(f"SELECT COUNT(*) FROM events WHERE {clause}", args).fetchone()[0]
            newest = db.execute("SELECT MAX(id) FROM events WHERE run_id=?", (run_id,)).fetchone()[0]
        page = [self._event_row(r) for r in rows[:limit]]
        return {"events": page, "nextBefore": page[-1]["id"] if len(rows) > limit else None,
                "matching": total, "newestId": newest}

    # ------------------------------------------------------------------ positions
    def add_position(self, item, now=None):
        if not isinstance(item, dict):
            raise ValueError("Position must be an object")
        run_id = item.get("runId") or self.active_run_id()
        run = self.run(run_id)
        if run["mode"] in ("archive", "historical"):
            raise Conflict("Archivierte Läufe sind schreibgeschützt.")
        station = domain.normalize_station(domain.require_text(item.get("station"), "station"))
        source = item.get("source")
        if source not in domain.POSITION_SOURCES:
            raise ValueError(f"source must be one of {', '.join(domain.POSITION_SOURCES)}")
        lat, lon = item.get("lat"), item.get("lon")
        area = domain.optional_text(item.get("area"), "area", 200)
        if lat is None and lon is None:
            if not area or not area.strip():
                raise ValueError("Either lat/lon or a named area is required")
        else:
            domain.validate_position({"lat": lat, "lon": lon})
            lat, lon = float(lat), float(lon)
        accuracy = item.get("accuracyM")
        if accuracy is not None and domain.finite_number(accuracy, "accuracyM") < 0:
            raise ValueError("accuracyM cannot be negative")
        recorded = now if now is not None else time.time()
        observed = domain.parse_iso(item["observedAt"], "observedAt") if item.get("observedAt") else recorded
        if observed > recorded + domain.FUTURE_LIMIT_S:
            raise ValueError("observedAt cannot be in the future")
        note = domain.optional_text(item.get("note"), "note", 2000) or ""
        author = domain.optional_text(item.get("author"), "author", 200) or ""
        with closing(self.connect()) as db:
            pid = db.execute("""INSERT INTO positions(run_id,station,lat,lon,area,source,observed,recorded,accuracy,note,author)
                                VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                             (run_id, station, lat, lon, area, source, observed, recorded, accuracy, note, author)).lastrowid
        return {"id": pid, "runId": run_id}

    def positions(self, run_id, db=None):
        own = db is None
        db = db or self.connect()
        try:
            rows = db.execute("""SELECT id,station,lat,lon,area,source,observed,recorded,accuracy,note,author
                                 FROM positions WHERE run_id=? ORDER BY id""", (run_id,)).fetchall()
        finally:
            if own:
                db.close()
        return [{"id": r[0], "station": r[1], "lat": r[2], "lon": r[3], "area": r[4], "source": r[5],
                 "observedAt": r[6], "observedAtQuality": "stated", "recordedAt": r[7], "accuracyM": r[8],
                 "note": r[9], "author": r[10], "eventId": None} for r in rows]

    # ------------------------------------------------------------------ evaluation
    def summary(self, run_id, at=None, persist_hints=None, now=None):
        now = now if now is not None else time.time()
        run = self.run(run_id)
        at = now if at is None else at
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            receipts = self.run_events(run_id, db)
            positions = self.positions(run_id, db)
            db.execute("COMMIT")
        versions = self.config_versions(run_id)
        sessions = self.sessions(run_id)
        adapters = {s["id"]: s.get("adapter") for s in sessions}
        with self._cache_lock:
            # live views fold only new receipts; a look back in time recomputes from scratch
            entry = self._accumulators.setdefault(run_id, {"count": 0, "acc": domain.new_accumulator()})
            if len(receipts) > entry["count"]:
                domain.accumulate(entry["acc"], receipts[entry["count"]:], adapters)
                entry["count"] = len(receipts)
            usable = entry["count"] == len(receipts) and (entry["acc"]["maxReceived"] is None
                                                          or entry["acc"]["maxReceived"] <= at)
            if usable and self.incremental:
                state = domain.evaluate(run, versions, receipts, sessions, positions, at, ALIVE_GRACE_S,
                                        accumulator=entry["acc"])
            else:
                state = None
        if state is None:
            state = domain.evaluate(run, versions, receipts, sessions, positions, at, ALIVE_GRACE_S)
        live = run["mode"] in ("live", "test") and abs(at - now) < 1.0
        if persist_hints is None:
            persist_hints = live
        if persist_hints:
            self.sync_hints(run_id, state["hints"], now)
        lifecycle = {(h["rule"], h["subject"]): h for h in self.hints(run_id)}
        for hint in state["hints"]:
            stored = lifecycle.get((hint["rule"], hint["subject"]))
            hint["lifecycle"] = stored
        state["resolvedHints"] = [h for h in lifecycle.values() if h["state"] == "resolved"]
        state["run"] = run
        state["live"] = live
        state["sessions"] = sessions
        state["configVersions"] = [{k: v for k, v in c.items() if k != "config"} for c in versions]
        state["capture"]["lastStoredAt"] = max((r["storedAt"] for r in receipts if r["storedAt"]), default=None)
        state["capture"]["activeSessions"] = [
            dict(s, alive=now - max(x for x in (s["lastAliveAt"], s["lastStoredAt"], s["startedAt"]) if x is not None)
                 <= SESSION_EXPIRY_S)
            for s in sessions if s["endedAt"] is None]
        state["eventCount"] = len(receipts)
        state["serverTime"] = now
        return state

    # ------------------------------------------------------------------ hints
    def _hint_row(self, r):
        return {"id": r[0], "runId": r[1], "rule": r[2], "subject": r[3], "state": r[4], "firstSeenAt": r[5],
                "lastSeenAt": r[6], "resolvedAt": r[7], "data": json.loads(r[8]), "history": json.loads(r[9]),
                "acks": json.loads(r[10])}

    def hints(self, run_id):
        with closing(self.connect()) as db:
            rows = db.execute("""SELECT id,run_id,rule,subject,state,first_seen,last_seen,resolved_at,data,history,acks
                                 FROM hints WHERE run_id=? ORDER BY id""", (run_id,)).fetchall()
        return [self._hint_row(r) for r in rows]

    def sync_hints(self, run_id, evaluated, now):
        current = {(h["rule"], h["subject"]): h for h in evaluated}
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            stored = {(r[2], r[3]): self._hint_row(r) for r in db.execute(
                """SELECT id,run_id,rule,subject,state,first_seen,last_seen,resolved_at,data,history,acks
                   FROM hints WHERE run_id=?""", (run_id,))}
            for key, hint in current.items():
                prior = stored.get(key)
                if prior is None:
                    db.execute("""INSERT INTO hints(run_id,rule,subject,state,first_seen,last_seen,data,history)
                                  VALUES(?,?,?,'open',?,?,?,?)""",
                               (run_id, key[0], key[1], now, now, _json(hint),
                                _json([{"at": now, "change": "geöffnet", "trigger": hint["trigger"]}])))
                    continue
                history = prior["history"]
                if prior["state"] == "resolved":
                    history.append({"at": now, "change": "erneut aufgetreten", "trigger": hint["trigger"]})
                elif sorted(map(str, prior["data"].get("evidence", []))) != sorted(map(str, hint["evidence"])):
                    history.append({"at": now, "change": "neuer Beleg", "trigger": hint["trigger"]})
                db.execute("""UPDATE hints SET state='open', last_seen=?, resolved_at=NULL, data=?, history=?
                              WHERE id=?""", (now, _json(hint), _json(history[-200:]), prior["id"]))
            for key, prior in stored.items():
                if key not in current and prior["state"] == "open":
                    history = prior["history"] + [{"at": now, "change": "durch neue Daten behoben"}]
                    db.execute("UPDATE hints SET state='resolved', resolved_at=?, history=? WHERE id=?",
                               (now, _json(history[-200:]), prior["id"]))
            db.execute("COMMIT")

    def acknowledge_hint(self, hint_id, item, now=None):
        by = domain.require_text((item or {}).get("by"), "by")
        note = domain.optional_text((item or {}).get("note"), "note", 2000) or ""
        now = now if now is not None else time.time()
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT acks, history FROM hints WHERE id=?", (hint_id,)).fetchone()
            if not row:
                db.execute("ROLLBACK")
                raise NotFound(f"Hinweis {hint_id} nicht gefunden")
            acks = json.loads(row[0]) + [{"at": now, "by": by, "note": note}]
            history = json.loads(row[1]) + [{"at": now, "change": f"bestätigt von {by}", "note": note}]
            db.execute("UPDATE hints SET acks=?, history=? WHERE id=?", (_json(acks), _json(history[-200:]), hint_id))
            db.execute("COMMIT")
        return {"id": hint_id, "acks": acks}

    # ------------------------------------------------------------------ work
    WORK_FIELDS = ("title", "kind", "status", "owner", "notes", "evidence", "nextStep", "recheck")

    def work(self, run_id=None):
        query = "SELECT id,version,payload,run_id,station FROM work"
        args = ()
        if run_id is not None:
            query += " WHERE run_id=? OR run_id IS NULL"
            args = (run_id,)
        with closing(self.connect()) as db:
            rows = db.execute(query + " ORDER BY id", args).fetchall()
        out = []
        for row in rows:
            item = dict(json.loads(row[2]), id=row[0], version=row[1])
            if row[3] is not None:
                item["runId"] = row[3]
            if row[4] is not None:
                item["station"] = row[4]
            out.append(item)
        return out

    def work_history(self, work_id):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT version,payload,run_id,station,replaced_at,reason FROM work_history WHERE work_id=? ORDER BY version",
                              (work_id,)).fetchall()
        return [{"version": r[0], **json.loads(r[1]), "runId": r[2], "station": r[3], "replacedAt": r[4], "reason": r[5]}
                for r in rows]

    def save_work(self, item, now=None):
        if not isinstance(item, dict):
            raise ValueError("Work item must be an object")
        title = domain.require_text(item.get("title"), "title").strip()
        if item.get("kind") not in ("task", "decision"):
            raise ValueError("kind must be task or decision")
        if item.get("status") not in ("open", "active", "done"):
            raise ValueError("Unknown status")
        for key in ("owner", "notes", "evidence", "nextStep", "recheck"):
            if not isinstance(item.get(key, ""), str) or len(item.get(key, "")) > 8000:
                raise ValueError(f"Invalid {key}")
        reason = item.get("reason", "")
        if not isinstance(reason, str) or len(reason) > 2000:
            raise ValueError("Invalid reason")
        run_id = item.get("runId") or None
        if run_id is not None:
            self.run(run_id)
        station = item.get("station") or None
        if station is not None:
            station = domain.normalize_station(domain.require_text(station, "station"))
        payload = {"title": title, "kind": item["kind"], "status": item["status"],
                   "owner": item.get("owner", ""), "notes": item.get("notes", "")}
        for key in ("evidence", "nextStep", "recheck"):
            if item.get(key):
                payload[key] = item[key]
        payload = _json(payload)
        now = now if now is not None else time.time()
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            if item.get("id") is None:
                row = db.execute("INSERT INTO work(version,payload,run_id,station) VALUES(1,?,?,?)",
                                 (payload, run_id, station))
                db.execute("COMMIT")
                return {"id": row.lastrowid, "version": 1}
            prior = db.execute("SELECT version,payload,run_id,station FROM work WHERE id=?", (item["id"],)).fetchone()
            if not prior or prior[0] != item.get("version"):
                db.execute("ROLLBACK")
                raise Conflict("Item changed in another window. Reload before editing.")
            db.execute("""INSERT INTO work_history(work_id,version,payload,run_id,station,replaced_at,reason)
                          VALUES(?,?,?,?,?,?,?)""", (item["id"], prior[0], prior[1], prior[2], prior[3], now, reason))
            db.execute("UPDATE work SET version=version+1,payload=?,run_id=?,station=? WHERE id=? AND version=?",
                       (payload, run_id, station, item["id"], item["version"]))
            db.execute("COMMIT")
            return {"id": item["id"], "version": item["version"] + 1}

    # ------------------------------------------------------------------ drift
    def save_drift(self, request, result, now=None):
        with closing(self.connect()) as db:
            did = db.execute("INSERT INTO drift_runs(created,request,result) VALUES(?,?,?)",
                             (now if now is not None else time.time(), _json(request), _json(result))).lastrowid
        return did

    def drift_runs(self, limit=20):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT id,created,request,result FROM drift_runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": r[0], "createdAt": r[1], "request": json.loads(r[2]), "result": json.loads(r[3])} for r in rows]

    # ------------------------------------------------------------------ export / import
    def export_run(self, run_id, include_work=False):
        """Yield the run export as JSON text chunks from one database snapshot."""
        run = self.run(run_id)
        db = self.connect()
        db.execute("BEGIN")  # read snapshot: concurrent capture does not tear the export
        try:
            max_id = db.execute("SELECT MAX(id) FROM events WHERE run_id=?", (run_id,)).fetchone()[0]
            versions = [{"version": r[0], "createdAt": r[1], "author": r[2], "reason": r[3], "config": json.loads(r[4])}
                        for r in db.execute("SELECT version,created,author,reason,config FROM run_configs WHERE run_id=? ORDER BY version", (run_id,))]
            sessions = [self._session_row(r) for r in db.execute(
                "SELECT id,run_id,adapter,baud,started,ended,end_reason,last_stored,last_alive,lines FROM sessions WHERE run_id=? ORDER BY id", (run_id,))]
            positions = self.positions(run_id, db)
            hints = [self._hint_row(r) for r in db.execute(
                "SELECT id,run_id,rule,subject,state,first_seen,last_seen,resolved_at,data,history,acks FROM hints WHERE run_id=? ORDER BY id", (run_id,))]
            work = []
            if include_work:
                for row in db.execute("SELECT id,version,payload,run_id,station FROM work WHERE run_id=? OR run_id IS NULL ORDER BY id", (run_id,)):
                    work.append(dict(json.loads(row[2]), id=row[0], version=row[1], runId=row[3], station=row[4]))
            header = {"format": "mesh-run-export", "schemaVersion": 2, "exportedAt": time.time(),
                      "snapshot": {"maxEventId": max_id, "ruleVersion": domain.RULE_VERSION},
                      "run": run, "configVersions": versions, "sessions": sessions, "positions": positions,
                      "hints": hints, "workIncluded": include_work, "work": work}
            text = _json(header)
            yield text[:-1] + ',"events":['
            first = True
            for row in db.execute(f"SELECT {self.COLUMNS} FROM events WHERE run_id=? AND id<=? ORDER BY id",
                                  (run_id, max_id or 0)):
                yield ("\n" if first else ",\n") + _json(self._event_row(row))
                first = False
            yield "\n]}\n"
        finally:
            if db.in_transaction:
                db.execute("COMMIT")
            db.close()

    def import_run(self, data, source_name="import", now=None):
        """Validate a complete export, then store it as a read-only archive run."""
        if not isinstance(data, dict):
            raise ValueError("Export must be a JSON object")
        legacy = data.get("schemaVersion") == 1 and "format" not in data
        if not legacy and (data.get("format") != "mesh-run-export" or data.get("schemaVersion") != 2):
            raise ValueError("Unbekanntes Exportformat")
        events = data.get("events")
        if not isinstance(events, list):
            raise ValueError("events must be a list")
        clean_events = []
        for index, row in enumerate(events):
            try:
                if not isinstance(row, dict):
                    raise ValueError("row must be an object")
                received = domain.finite_number(row.get("receivedAt"), "receivedAt")
                event = row.get("event")
                domain.validate_event(event)
                stored = row.get("storedAt", received)
                stored = received if stored is None else domain.finite_number(stored, "storedAt")
                stamp, quality = domain.source_time(event, received)
                clean_events.append((row, received, stored, event, stamp, quality))
            except (ValueError, TypeError, KeyError) as error:
                raise ValueError(f"Ereignis {index + 1} ungültig: {error}") from error
        clean_events.sort(key=lambda item: (item[1], item[0].get("id") or 0))
        if legacy:
            first = clean_events[0][1] if clean_events else domain.finite_number(data.get("exportedAt"), "exportedAt")
            last = clean_events[-1][1] if clean_events else first
            run_meta = {"name": f"Archiv {source_name}", "purpose": "Import eines Schema-1-Exports",
                        "startedAt": first, "endedAt": max(last, domain.finite_number(data.get("exportedAt"), "exportedAt")),
                        "notes": "Schema-1-Export: Sitzungen, Sollbestand und Quellenherkunft unbekannt."}
            versions = [{"version": 1, "createdAt": first, "author": "import", "reason": "Kein Sollbestand im Export",
                         "config": domain.empty_config()}]
            sessions, positions = [], []
        else:
            run_meta = data.get("run")
            if not isinstance(run_meta, dict):
                raise ValueError("run missing")
            domain.require_text(run_meta.get("name"), "run.name")
            domain.finite_number(run_meta.get("startedAt"), "run.startedAt")
            versions = data.get("configVersions")
            if not isinstance(versions, list) or not versions:
                raise ValueError("configVersions missing")
            for version in versions:
                domain.validate_config(version.get("config"))
                domain.finite_number(version.get("createdAt"), "configVersions.createdAt")
            sessions = data.get("sessions") or []
            for session in sessions:
                domain.require_text(session.get("adapter"), "session.adapter")
                domain.finite_number(session.get("startedAt"), "session.startedAt")
            positions = data.get("positions") or []
            for position in positions:
                if position.get("lat") is not None:
                    domain.validate_position(position)
                if position.get("source") not in domain.POSITION_SOURCES:
                    raise ValueError("position.source unknown")
        now = now if now is not None else time.time()
        export_end = run_meta.get("endedAt")
        if export_end is None:
            export_end = data.get("exportedAt") or (clean_events[-1][1] if clean_events else run_meta["startedAt"])
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                run_id = db.execute(
                    "INSERT INTO runs(name,purpose,mode,started,ended,created,origin,notes) VALUES(?,?,?,?,?,?,?,?)",
                    (run_meta["name"] if legacy else f"Archiv: {run_meta['name']}", run_meta.get("purpose", ""),
                     "archive", run_meta["startedAt"], export_end, now, f"import:{source_name}",
                     run_meta.get("notes", "") + (" Live-Aufnahme war beim Export noch offen." if run_meta.get("endedAt") is None and not legacy else ""))).lastrowid
                for version in versions:
                    db.execute("INSERT INTO run_configs(run_id,version,created,author,reason,config) VALUES(?,?,?,?,?,?)",
                               (run_id, version["version"], version["createdAt"], version.get("author", ""),
                                version.get("reason", ""), _json(domain.validate_config(version["config"]))))
                session_map = {}
                for session in sessions:
                    ended = session.get("endedAt")
                    if ended is None:
                        ended = max(x for x in (session.get("lastAliveAt"), session.get("lastStoredAt"), session["startedAt"]) if x is not None)
                    session_map[session.get("id")] = db.execute(
                        """INSERT INTO sessions(run_id,adapter,baud,started,ended,end_reason,last_stored,last_alive,lines)
                           VALUES(?,?,?,?,?,?,?,?,?)""",
                        (run_id, session["adapter"], session.get("baud"), session["startedAt"], ended,
                         session.get("endReason") or "Beim Export offen; Ende = letzter Lebensnachweis",
                         session.get("lastStoredAt"), session.get("lastAliveAt"), session.get("lines", 0))).lastrowid
                for row, received, stored, event, stamp, quality in clean_events:
                    identity = None
                    if event["kind"] != "raw" and all(event.get(k) for k in ("nodeId", "bootId", "messageId")):
                        identity = json.dumps([event[k] for k in ("nodeId", "bootId", "messageId")])
                    db.execute("""INSERT INTO events(received,payload,duplicate,identity,run_id,capture_id,session_id,stored,
                                  source_time,time_quality,content,conflict,origin) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                               (received, _json(event), bool(row.get("duplicate")), identity, run_id, None,
                                session_map.get(row.get("sessionId")), stored, stamp, quality,
                                domain.content_key(event), bool(row.get("conflict")), "import"))
                for position in positions:
                    db.execute("""INSERT INTO positions(run_id,station,lat,lon,area,source,observed,recorded,accuracy,note,author)
                                  VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                               (run_id, position["station"], position.get("lat"), position.get("lon"), position.get("area"),
                                position["source"], position.get("observedAt"), position["recordedAt"],
                                position.get("accuracyM"), position.get("note", ""), position.get("author", "")))
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        return {"runId": run_id, "events": len(clean_events), "sessions": len(sessions), "positions": len(positions),
                "legacy": legacy, "workIncluded": bool(data.get("workIncluded")), "work": len(data.get("work") or [])}

    # ------------------------------------------------------------------ handover
    def handover(self, run_id, now=None):
        state = self.summary(run_id, now=now)
        work = [w for w in self.work(run_id) if w["status"] != "done"]
        open_hints = [h for h in state["hints"]]
        lines = [f"# Übergabe: {state['run']['name']}", "",
                 f"Erstellt: {domain.iso(state['serverTime'])} · Kriterienfassung {state['configVersion']} · Regeln {state['ruleVersion']}", ""]
        result = state["result"]
        lines += ["## Ergebnis gegen Sollbestand", "",
                  f"- Erfüllt: {result['met']} von {result['denominator']} erwarteten Stationen",
                  f"- Nicht erfüllt: {result['notMet']}, unbekannt: {result['unknown']}",
                  f"- Unerwartete Quellen: {', '.join(result['unexpected']) or 'keine'}", ""]
        capture = state["capture"]
        lines += ["## Erfassung", "",
                  f"- Letzter gespeicherter Eingang: {domain.iso(capture['lastStoredAt']) or 'keiner'}",
                  f"- Aktive Sitzungen: {', '.join(s['adapter'] for s in capture['activeSessions']) or 'keine'}",
                  f"- Erfassungsabdeckung belegt: {'ja' if capture['coverageKnown'] else 'nein (keine Sitzungsdaten)'}"]
        for gap in capture["gaps"]:
            lines.append(f"- Unbekannte Zeitspanne: {domain.iso(gap['start'])} bis {domain.iso(gap['end']) if gap['end'] else 'jetzt (offen)'}")
        lines += ["", "## Stationen", ""]
        for station in state["stations"]:
            labels = {"met": "erfüllt", "not_met": "nicht erfüllt", "unknown": "unbekannt"}
            outcome = labels[station["result"]["outcome"]] if station["result"] else "nicht im Sollbestand"
            last = domain.iso(station["lastHeardAt"]) or "nie"
            usable = [c for c in station["channels"] if c["lastDated"]]
            best = ", ".join(f"{c['key']}={c['lastDated']['value']} ({domain.iso(c['lastDated']['sourceTime'])})" for c in usable) or "keine datierte Messung"
            owner = (station["expectation"] or {}).get("owner") or "offen"
            lines.append(f"- **{station['id']}** · {outcome} · zuletzt gehört {last} · letzte brauchbare Messung: {best} · zuständig: {owner}")
        lines += ["", "## Offene Hinweise", ""]
        for hint in open_hints:
            acks = (hint.get("lifecycle") or {}).get("acks") or []
            ack_text = f" · bestätigt von {acks[-1]['by']}" if acks else ""
            lines.append(f"- [{hint['rule']}] {hint['subject']}: {hint['trigger']} → Prüfschritt: {hint['step']}{ack_text}")
        if not open_hints:
            lines.append("- keine")
        lines += ["", "## Offene Aufgaben und Zuständigkeiten", ""]
        for item in work:
            lines.append(f"- {item['title']} · {item.get('owner') or 'Verantwortlich offen'} · nächster Schritt: {item.get('nextStep') or item.get('notes') or 'nicht angegeben'}")
        if not work:
            lines.append("- keine")
        roles = state["config"].get("roles") or []
        if roles:
            lines += ["", "## Rollen", ""] + [f"- {r['name']}: {r.get('person') or 'offen'}" for r in roles]
        return {"markdown": "\n".join(lines) + "\n", "summary": state, "openWork": work}


    # -------------------------------------------------------------- measurements
    def save_measurement(self, item, now=None):
        """Store one measurement artifact (synthetic load test, later others).

        The payload is validated by :func:`domain.validate_measurement` and kept as
        JSON; nothing here interprets the numbers, so the dashboard and the report
        cannot drift apart.
        """
        domain.validate_measurement(item)
        created = now if now is not None else time.time()
        payload = json.dumps(item, ensure_ascii=False, allow_nan=False)
        with closing(self.connect()) as db:
            mid = db.execute("INSERT INTO measurements(created,kind,label,payload) VALUES(?,?,?,?)",
                             (created, item["kind"], item["label"], payload)).lastrowid
        return {"id": mid, "createdAt": created, "kind": item["kind"], "label": item["label"]}

    def measurements(self, limit=20):
        limit = max(1, min(100, int(limit)))
        with closing(self.connect()) as db:
            rows = db.execute("SELECT id, created, kind, label, payload FROM measurements "
                              "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": r[0], "createdAt": r[1], "kind": r[2], "label": r[3],
                 "measurement": json.loads(r[4])} for r in rows]

    def latest_measurement(self):
        """Metadata of the newest measurement only (no payload) for the polled state."""
        with closing(self.connect()) as db:
            row = db.execute("SELECT id, created, kind, label FROM measurements ORDER BY id DESC LIMIT 1").fetchone()
        return None if not row else {"id": row[0], "createdAt": row[1], "kind": row[2], "label": row[3]}


def is_finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
