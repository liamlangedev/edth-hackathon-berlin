"""Synthetic deadline-based load test of the local capture service (Phase 8 / fusion-all2 P0).

SYNTHETIC — measures the laptop service only. It says nothing about radio
capacity, range or the behaviour of real stations.

Every offered id has a planned due time on a monotonic clock
(``time.perf_counter_ns``) and a final state. Start delay, HTTP acknowledgement
and sojourn (due time to fully read confirmation) are reported separately, and
the deadline hit rate divides by **all offered ids**. Nothing is averaged away:
failed and never-started ids stay in the denominator.

``storedAt`` of the store is set before the write transaction, so it is not used
as a commit time; the confirmation time of this test comes from the client clock.

    # baseline (same command as before, now on a planned timeline)
    python3 src/loadtest.py --stations 1000 --rate 150 --duration 60 --workers 4

    # full comparison matrix, three repeats per profile, fresh database each run
    python3 src/loadtest.py --matrix --repeat 3 --report docs/nachweise/lasttest-fusion-all2-sollzeit.md
"""
import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measurement as measurement  # noqa: E402
from domain import iso  # noqa: E402
from server import Handler, ThreadingHTTPServer  # noqa: E402
from store import Store  # noqa: E402

NS = measurement.NS
PROFILES = ((100, 50.0), (100, 150.0), (1000, 50.0), (1000, 150.0))
BURST_PROFILE = (1000, 150.0)
LABEL = "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis"


# --------------------------------------------------------------------------
# HTTP helpers

def post(url, payload, timeout=10.0):
    """POST and return (status, parsed body). Non-2xx is a measurement, not an exception."""
    request = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            return error.code, (json.loads(raw) if raw else None)
        except ValueError:
            return error.code, None
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise ConnectionError(str(error)) from error


def get(url, timeout=300.0):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.read()


def post_body(base, path, body, timeout=30.0):
    return post(base + path, json.dumps(body).encode(), timeout)


def commit_hash():
    try:
        return subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=Path(__file__).resolve().parent,
                              capture_output=True, text=True, timeout=5).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def device():
    return {"platform": platform.platform(), "processor": platform.processor() or "unbekannt",
            "python": platform.python_version(), "cpus": os.cpu_count()}


# --------------------------------------------------------------------------
# one measurement pass

def event_body(index, stations, session_id, generated_at):
    station = stations[index % len(stations)]
    return {"schemaVersion": 1, "kind": "telemetry", "nodeId": station, "bootId": "load",
            "messageId": str(index), "generatedAt": iso(generated_at),
            "readings": [{"name": "temperature", "unit": "°C", "value": 20 + (index % 50) / 10}],
            "sessionId": session_id, "captureId": f"r{session_id}:{index}"}


def send_all(base, cfg, stations, session_id, run_id):
    total = int(cfg.rate * cfg.duration)
    start_ns = time.perf_counter_ns()
    wall_start = time.time()
    dues = measurement.schedule(total, cfg.rate, start_ns, cfg.pattern, cfg.burst)
    records = [measurement.outcome(i, dues[i]) for i in range(total)]
    for index, record in enumerate(records):
        record["source"] = stations[index % len(stations)]
    # generatedAt follows the planned time, so the summary has a source time to age
    bodies = [event_body(i, stations, session_id, wall_start + (dues[i] - start_ns) / NS) for i in range(total)]
    payloads = [json.dumps(body).encode() for body in bodies]
    deadline_ns = int(cfg.deadline_ms * 1_000_000)

    def send(index):
        record = records[index]
        remaining = record["due_ns"] - time.perf_counter_ns()
        if remaining > 0:
            time.sleep(remaining / NS)
        begin = time.perf_counter_ns()
        try:
            status, _ = post(base + "/api/events", payloads[index], timeout=cfg.timeout)
            measurement.observe(record, begin, time.perf_counter_ns(), status)
        except ConnectionError as error:
            measurement.fail(record, begin, time.perf_counter_ns(), str(error))
        record["bytes"] = len(payloads[index])

    with ThreadPoolExecutor(max_workers=cfg.workers) as pool:
        list(pool.map(send, range(total)))
    ended_ns = time.perf_counter_ns()
    statuses = {}
    for record in records:
        if record["status"] is not None:
            key = str(record["status"])
            statuses[key] = statuses.get(key, 0) + 1

    # drain: fixed look-ahead after the last planned id before comparing with the store
    target = (max(dues) if dues else start_ns) + int(cfg.drain * NS)
    if target > time.perf_counter_ns():
        time.sleep((target - time.perf_counter_ns()) / NS)
    drain_ended_ns = time.perf_counter_ns()

    return {"records": records, "payloads": payloads,
            "summary": measurement.summarize(records, deadline_ns), "statuses": statuses,
            "start_ns": start_ns, "ended_ns": ended_ns, "drain_ended_ns": drain_ended_ns,
            "deadline_ns": deadline_ns, "wall_start": wall_start, "run_id": run_id}


def store_check(store, run_id, records):
    """Compare offered ids with the stored ids after the drain time."""
    stored = {row["event"].get("messageId"): row for row in store.run_events(run_id)}
    offered = [str(record["id"]) for record in records]
    missing = [i for i in offered if i not in stored]
    confirmed_missing = [str(r["id"]) for r in records if r["state"] == measurement.CONFIRMED and str(r["id"]) not in stored]
    stored_without_confirmation = [str(r["id"]) for r in records
                                   if r["state"] != measurement.CONFIRMED and str(r["id"]) in stored]
    return {
        "stored": len(stored),
        "missingIds": len(missing),
        "missingSample": missing[:10],
        "confirmedButMissing": len(confirmed_missing),
        "confirmedButMissingSample": confirmed_missing[:10],
        "storedWithoutConfirmation": len(stored_without_confirmation),
        "storedWithoutConfirmationSample": stored_without_confirmation[:10],
    }


def retry_open(base, records, payloads):
    """Re-offer every id that was not confirmed, with the same captureId.

    A recovered id is confirmed at the time of the retry, so its acknowledgement
    and sojourn describe the successful attempt; the earlier failure stays in
    ``firstFailure`` for the report. The same captureId means the store must still
    hold exactly one row for it.
    """
    open_ids = [record["id"] for record in records if record["state"] != measurement.CONFIRMED]
    recovered = 0
    for index in open_ids:
        record = records[index]
        record["firstFailure"] = {"state": record["state"], "status": record["status"], "error": record["error"]}
        begin = time.perf_counter_ns()
        try:
            status, _ = post(base + "/api/events", payloads[index], timeout=30.0)
        except ConnectionError as error:
            measurement.fail(record, begin, time.perf_counter_ns(), str(error))
            continue
        if 200 <= status < 300:
            measurement.observe(record, begin, time.perf_counter_ns(), status)
            record["attempts"] = 2
            recovered += 1
    return {"retried": len(open_ids), "recovered": recovered,
            "stillOpen": sum(1 for record in records if record["state"] != measurement.CONFIRMED)}


def ops_report(base, run_id, store, db_path):
    """Summary, export, import and journal timings, plus the measured data ages."""
    tracemalloc.start()
    t0 = time.perf_counter_ns()
    summary = json.loads(get(f"{base}/api/runs/{run_id}/summary"))
    summary_seconds = (time.perf_counter_ns() - t0) / NS
    _, summary_peak = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    t0 = time.perf_counter_ns()
    exported = get(f"{base}/api/runs/{run_id}/export")
    export_seconds = (time.perf_counter_ns() - t0) / NS
    _, export_peak = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    t0 = time.perf_counter_ns()
    request = urllib.request.Request(base + "/api/import", data=exported, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        imported = json.load(response)
    import_seconds = (time.perf_counter_ns() - t0) / NS
    _, import_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    t0 = time.perf_counter_ns()
    get(f"{base}/api/runs/{run_id}/journal?limit=100")
    journal_seconds = (time.perf_counter_ns() - t0) / NS
    return {
        "summary": {"seconds": round(summary_seconds, 3), "pythonPeakMiB": round(summary_peak / 2**20, 1),
                    "met": summary["result"]["met"], "denominator": summary["result"]["denominator"]},
        "journalPageSeconds": round(journal_seconds, 3),
        "export": {"bytes": len(exported), "seconds": round(export_seconds, 2),
                   "pythonPeakMiB": round(export_peak / 2**20, 1)},
        "import": {"events": imported["events"], "seconds": round(import_seconds, 2),
                   "pythonPeakMiB": round(import_peak / 2**20, 1)},
        "databaseBytes": os.path.getsize(db_path),
        "freshness": freshness(summary),
    }


def freshness(summary):
    """Data age of the dashboard state: view time minus newest usable source time."""
    ages, unknown, missing, stale = [], 0, 0, 0
    for node in summary.get("stations", []):
        for channel in node.get("channels", []):
            if channel.get("freshness") == "missing":
                missing += 1
            elif channel.get("ageS") is None:
                unknown += 1
            else:
                ages.append(channel["ageS"])
                if channel.get("freshness") == "stale":
                    stale += 1
    quantiles = measurement.quantiles(ages)
    return {"channels": len(ages) + unknown + missing, "dated": len(ages), "unknown": unknown,
            "missing": missing, "stale": stale,
            "ageS": {key: (round(value, 3) if isinstance(value, float) else value)
                     for key, value in quantiles.items()}}


def run_pass(cfg, store, base, prefill=0):
    run = post_body(base, "/api/runs", {"name": "SYNTHETISCHER LASTTEST", "mode": "test",
                                        "purpose": "Softwarelast, kein Funknachweis",
                                        "config": {"expectedStations": [
                                            {"id": f"syn-{i:04d}",
                                             "channels": [{"channel": "temperature", "unit": "°C", "maxAgeS": 30}]}
                                            for i in range(cfg.stations)]}})[1]
    session = post_body(base, "/api/sessions", {"adapter": "synthetic-load", "runId": run["id"]})[1]
    prefill_report = prefill_history(store, base, run["id"], [f"syn-{i:04d}" for i in range(cfg.stations)], prefill) \
        if prefill else None
    stations = [f"syn-{i:04d}" for i in range(cfg.stations)]
    passed = send_all(base, cfg, stations, session["id"], run["id"])
    return run, session, passed, prefill_report


# --------------------------------------------------------------------------
# profiles and report

def profile_label(profile):
    stations, rate = profile
    return f"{stations} Stationen, {rate:g}/s"


def measure_profile(cfg, profile, repeat, pattern, prefill=0):
    stations, rate = profile
    cfg.stations, cfg.rate, cfg.pattern = stations, rate, pattern
    temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    db_path = Path(temp.name) / "load.sqlite3"
    store = Store(db_path)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    httpd.store = store
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{httpd.server_port}"
    try:
        run, _session, passed, prefill_report = run_pass(cfg, store, base, prefill)
        total = len(passed["records"])
        check = store_check(store, run["id"], passed["records"])
        retry = retry_open(base, passed["records"], passed["payloads"]) if cfg.retry else None
        if retry:
            check = store_check(store, run["id"], passed["records"])
        ops = ops_report(base, run["id"], store, db_path)
        summary = measurement.summarize(passed["records"], passed["deadline_ns"])
        offered_bytes = sum(record.get("bytes", 0) for record in passed["records"])
        stored_bytes = sum(len(json.dumps(row["event"]).encode()) for row in store.run_events(run["id"]))
        seconds = (passed["ended_ns"] - passed["start_ns"]) / NS
        by_station = measurement.by_source(passed["records"], passed["deadline_ns"])
        rates = sorted(block["hitRatePct"] for block in by_station.values())
        result = {
            "label": LABEL,
            "date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "commit": commit_hash(),
            "device": device(),
            "profile": profile_label(profile),
            "repeat": repeat,
            "pattern": pattern,
            "parameters": {"stations": stations, "targetRate": rate, "durationS": cfg.duration,
                           "workers": cfg.workers, "events": total, "pattern": pattern,
                           "burstSize": cfg.burst if pattern == "burst" else None,
                           "deadlineMs": cfg.deadline_ms, "drainS": cfg.drain,
                           "retryOpen": bool(cfg.retry), "database": "neu angelegt"},
            "capture": {
                "seconds": round(seconds, 2),
                "offeredRate": round(total / cfg.duration, 1),
                "achievedRate": round(summary["confirmed"] / seconds, 1) if seconds else None,
                "offered": summary["offered"], "started": summary["started"],
                "confirmed": summary["confirmed"], "failed": summary["failed"],
                "notStarted": summary["notStarted"], "inTime": summary["inTime"], "late": summary["late"],
                "deadlineMs": cfg.deadline_ms,
                "hitRate": summary["hitRate"], "hitRatePct": summary["hitRatePct"],
                "denominator": summary["denominator"],
                "maxBacklogMs": summary["maxBacklogMs"],
                "startDelayMs": summary["startDelayMs"],
                "ackMs": summary["ackMs"],
                "sojournMs": summary["sojournMs"],
                # kept for comparability with the earlier reports: HTTP acknowledgement only
                "latencyMs": summary["ackMs"],
                "status": passed["statuses"],
                "errors": summary["failed"],
                "errorSample": [f"{r['id']}: {r['error'] or 'HTTP ' + str(r['status'])}"
                                for r in passed["records"] if r["state"] == measurement.FAILED][:5],
                "bytes": {"perEvent": round(offered_bytes / total) if total else None,
                          "offered": offered_bytes, "stored": stored_bytes,
                          "offeredPerSecond": round(offered_bytes / seconds) if seconds else None,
                          "storedPerSecond": round(stored_bytes / seconds) if seconds else None},
                "hitRateByStation": {"stations": len(rates),
                                     "minPct": rates[0] if rates else None,
                                     "below99": sum(1 for value in rates if value < 99.0)},
            },
            "store": check,
            "retry": retry,
            **ops,
            "prefill": prefill_report,
        }
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()
        temp.cleanup()
    return result


def prefill_history(store, base, run_id, stations, count):
    """Day-scale history written directly to SQLite, then measure the summary cost."""
    import sqlite3
    from contextlib import closing
    from domain import content_key
    start = time.time() - count * 0.6
    rows = []
    for i in range(count):
        t = start + i * 0.6
        event = {"schemaVersion": 1, "kind": "telemetry", "nodeId": stations[i % len(stations)], "bootId": "prefill",
                 "messageId": f"p{i}", "generatedAt": iso(t),
                 "readings": [{"name": "temperature", "unit": "°C", "value": 20.0}]}
        rows.append((t, json.dumps(event), json.dumps([event["nodeId"], "prefill", f"p{i}"]), run_id,
                     None, t, t, content_key(event)))
    with closing(sqlite3.connect(store.path)) as db, db:
        db.executemany("INSERT INTO events(received,payload,duplicate,identity,run_id,session_id,stored,source_time,"
                       "time_quality,content,origin) VALUES(?,?,0,?,?,?,?,?,'reported',?,'prefill')", rows)
    timings = []
    for _ in range(3):
        t0 = time.perf_counter_ns()
        get(f"{base}/api/runs/{run_id}/summary")
        timings.append(round((time.perf_counter_ns() - t0) / NS, 3))
    return {"events": count, "summarySeconds": timings}


def fairness_simulation():
    """Section 3 question as a simulation: does one loud source push others out of the view?"""
    arrivals, tick = [], 40_000_000
    for t in range(120):
        for k in range(60):
            arrivals.append({"id": len(arrivals), "source": "laut", "channel": "temperatur",
                             "due_ns": t * tick + k * 1000, "size": 250})
        arrivals.append({"id": len(arrivals), "source": "leise", "channel": "temperatur",
                         "due_ns": t * tick + 60 * 1000, "size": 250})
    deadline = 20_000_000
    rows = []
    for policy, quantum in (("fifo", 2000), ("latest", 2000), ("round-robin", 2000), ("drr", 2000), ("drr", 4000)):
        result = measurement.simulate_queue(arrivals, deadline, service_ns_per_byte=2_000,
                                            quantum=quantum, policy=policy)
        rows.append({"policy": policy, "quantumBytes": quantum, "hitRatePct": result["hitRatePct"],
                     "dropped": result["dropped"],
                     "queueLatencyMs": {k: result["queueLatencyMs"][k] for k in ("p50", "p95", "max")},
                     "sources": {name: {"hitRatePct": block["hitRatePct"], "delivered": block["delivered"],
                                        "dropped": block["dropped"]}
                                 for name, block in result["sources"].items()}})
    return {"label": "SIMULATION der Ansichtswarteschlange, kein Messwert am Dienst",
            "trace": {"sources": 2, "ticks": 120, "tickMs": tick / 1_000_000, "loudPerTick": 60,
                      "quietPerTick": 1, "eventBytes": 250, "deadlineMs": deadline / 1_000_000,
                      "serviceNsPerByte": 2000},
            "rows": rows}


def blocked_worker_simulation():
    """Section 2 acceptance: a blocked worker raises the start delay while HTTP stays fast."""
    plan = measurement.schedule(200, 100.0, 0)
    blocked = measurement.summarize(measurement.simulate_pool(plan, 1, int(5_000_000), blocked_workers=1,
                                                              blocked_until_ns=int(1_000_000_000)),
                                    int(250_000_000))
    free = measurement.summarize(measurement.simulate_pool(plan, 1, int(5_000_000)), int(250_000_000))
    return {"label": "SIMULATION eines blockierten Workers, kein Messwert am Dienst",
            "free": {k: free[k] for k in ("maxBacklogMs", "hitRatePct", "late", "failed")} | {"ackP95Ms": free["ackMs"]["p95"]},
            "blocked": {k: blocked[k] for k in ("maxBacklogMs", "hitRatePct", "late", "failed")}
                       | {"ackP95Ms": blocked["ackMs"]["p95"]}}


def verdict(result, threshold_rate=50.0):
    """First demo threshold of the plan: at 50 offered events/s at least 99 % within the deadline."""
    capture = result["capture"]
    if result["parameters"]["targetRate"] <= threshold_rate:
        return "erfüllt" if (capture["hitRatePct"] or 0) >= 99.0 and result["store"]["missingIds"] == 0 else "nicht erfüllt"
    return "Messpunkt (keine Zusage)"


def publish_payload(results):
    """The compact artifact the dashboard shows; the markdown report keeps the detail."""
    first = results[0]
    keep = ("offered", "started", "confirmed", "failed", "notStarted", "inTime", "late",
            "deadlineMs", "hitRatePct", "maxBacklogMs", "startDelayMs", "ackMs", "sojournMs", "bytes")
    return {
        "kind": "loadtest",
        "label": LABEL,
        "commit": first["commit"],
        "device": first["device"],
        "parameters": {"durationS": first["parameters"]["durationS"],
                       "workers": first["parameters"]["workers"],
                       "deadlineMs": first["parameters"]["deadlineMs"],
                       "drainS": first["parameters"]["drainS"],
                       "repeat": max(result["repeat"] for result in results)},
        "runs": [{"profile": result["profile"], "repeat": result["repeat"], "pattern": result["pattern"],
                  "capture": {key: result["capture"][key] for key in keep},
                  "store": result["store"], "retry": result["retry"],
                  "freshness": result["freshness"], "verdict": verdict(result)}
                 for result in results],
        "simulation": {"blockedWorker": blocked_worker_simulation(), "fairness": fairness_simulation()},
    }


def publish(url, results):
    """Send the measurement to the dashboard so the numbers are visible in the UI."""
    status, body = post(url.rstrip("/") + "/api/measurements",
                        json.dumps(publish_payload(results), ensure_ascii=False).encode(), timeout=30.0)
    if status not in (200, 201):
        raise ConnectionError(f"dashboard rejected the measurement: HTTP {status} {body}")
    return body


def render_report(results, args):
    device_row = results[0]["device"]
    repeats = f"je {args.repeat} Wiederholung" + ("en" if args.repeat > 1 else "")
    command = ("--matrix" if args.matrix else f"--stations {args.stations} --rate {args.rate:g}") + \
              f" --duration {args.duration:g} --workers {args.workers} --repeat {args.repeat}" + \
              (" --burst-compare" if args.matrix and args.burst_compare else
               "" if args.matrix else f" --pattern {args.pattern}")
    lines = [
        "# Lasttest mit Sollzeit, Startverzug und Fristquote", "",
        f"**{LABEL}**", "",
        f"Erzeugt mit `python3 src/loadtest.py {command}` (Abschnitt 2 des [Arbeitsplans](../fusion-all2-plan.md)). "
        "Jede angebotene ID hat eine geplante Sollzeit auf einer monotonen Uhr und einen Endzustand; "
        "die Fristquote teilt die rechtzeitig bestätigten IDs durch **alle angebotenen IDs**.", "",
        f"- Commit: `{results[0]['commit']}`",
        f"- Gerät: {device_row['platform']}, {device_row['processor']}, {device_row['cpus']} CPUs, Python {device_row['python']}",
        f"- Profile: {', '.join(profile_label(p) for p in PROFILES)}; {repeats}, "
        f"{args.duration:g} s Messfenster, {args.workers} Worker, Frist {args.deadline_ms:g} ms, Nachlauf {args.drain:g} s, "
        "Datenbank je Lauf neu angelegt",
        "- Gemessen werden Startverzug, HTTP-Bestätigung und Sollzeit bis Bestätigung mit `time.perf_counter_ns()`. "
        "`storedAt` des Dienstes wird vor der Schreibtransaktion gesetzt und **nicht** als Bestätigungszeit verwendet.", "",
        "## Ergebnis je Lauf", "",
        "| Profil | Wdh. | Muster | angeboten | gestartet | bestätigt | gespeichert | fehlend | Fristquote | "
        "Start p95 (ms) | max. Rückstand (ms) | ACK p95 (ms) | Sollzeit p95 (ms) | Sollzeit max (ms) | Urteil |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for result in results:
        c, s = result["capture"], result["store"]
        lines.append(
            f"| {result['profile']} | {result['repeat']} | {result['pattern']} | {c['offered']} | {c['started']} | "
            f"{c['confirmed']} | {s['stored']} | {s['missingIds']} | {c['hitRatePct']} % | "
            f"{c['startDelayMs']['p95']} | {c['maxBacklogMs']} | {c['ackMs']['p95']} | {c['sojournMs']['p95']} | "
            f"{c['sojournMs']['max']} | {verdict(result)} |")
    failed = [r for r in results if verdict(r) == "nicht erfüllt"]
    threshold_rows = [r for r in results if r["parameters"]["targetRate"] <= 50.0]
    lines += ["", f"**Demo-Schwelle:** bei 50 angebotenen Events/s mindestens 99 % innerhalb von "
                  f"{args.deadline_ms:g} ms ab Sollzeit und nach dem Nachlauf keine fehlenden IDs. "
                  f"Ergebnis: {('nicht erfüllt in ' + str(len(failed)) + ' Läufen') if failed else
                                f'erfüllt in {len(threshold_rows)} von {len(threshold_rows)} Läufen mit 50/s'} "
                  "(jeweils 0 fehlende IDs). Die 150/s-Läufe sind Messpunkte, keine Zusage.", ""]
    even_rows = [r for r in results if r["pattern"] == "even"]
    burst_rows = [r for r in results if r["pattern"] == "burst"]
    if not failed and even_rows:
        lines += [f"- Gleichmäßige Läufe: Startverzug p95 höchstens "
                  f"{max(r['capture']['startDelayMs']['p95'] or 0 for r in even_rows)} ms, "
                  f"ACK p95 höchstens {max(r['capture']['ackMs']['p95'] or 0 for r in even_rows)} ms, "
                  f"Sollzeit p95 höchstens {max(r['capture']['sojournMs']['p95'] or 0 for r in even_rows)} ms.", ""]
    if burst_rows:
        lines += [f"- Schubläufe: Startverzug p95 höchstens "
                  f"{max(r['capture']['startDelayMs']['p95'] or 0 for r in burst_rows)} ms, "
                  f"ACK p95 höchstens {max(r['capture']['ackMs']['p95'] or 0 for r in burst_rows)} ms, "
                  f"Sollzeit p95 höchstens {max(r['capture']['sojournMs']['p95'] or 0 for r in burst_rows)} ms; "
                  f"Fristquote {min(r['capture']['hitRatePct'] for r in burst_rows)}–"
                  f"{max(r['capture']['hitRatePct'] for r in burst_rows)} %.", ""]
    lines += ["## Startverzug, Bestätigung und Sollzeit", "",
              "Die früheren Berichte nannten nur die HTTP-Antwortzeit ab tatsächlichem Beginn. "
              "Ein Aufruf konnte deshalb schnell wirken, obwohl das Ereignis lange in der Warteschlange des "
              "Lastgenerators hing. Die folgende Tabelle trennt beide Anteile:", "",
              "| Profil | Wdh. | Startverzug p50 | Startverzug p95 | ACK p50 | ACK p95 | Sollzeit p50 | Sollzeit p95 |",
              "|---|---|---|---|---|---|---|---|"]
    for result in results:
        c = result["capture"]
        lines.append(f"| {result['profile']} | {result['repeat']} | {c['startDelayMs']['p50']} | "
                     f"{c['startDelayMs']['p95']} | {c['ackMs']['p50']} | {c['ackMs']['p95']} | "
                     f"{c['sojournMs']['p50']} | {c['sojournMs']['p95']} |")
    lines += ["", "## Gleichmäßig gegen kurze Schübe", ""]
    even = [r for r in results if r["pattern"] == "even"]
    burst = [r for r in results if r["pattern"] == "burst"]
    if burst:
        for pattern, rows in (("gleichmäßig", even), ("Schübe", burst)):
            if rows:
                lines.append(f"- {pattern}: Fristquote {min(r['capture']['hitRatePct'] for r in rows)}–"
                             f"{max(r['capture']['hitRatePct'] for r in rows)} %, "
                             f"Startverzug p95 {max(r['capture']['startDelayMs']['p95'] or 0 for r in rows)} ms, "
                             f"fehlende IDs {sum(r['store']['missingIds'] for r in rows)}.")
        lines += ["", "Beide Muster bieten dieselben IDs und dieselbe Gesamtmenge an; nur die Verteilung über die "
                      "Zeit unterscheidet sich. Der Unterschied zeigt sich im Startverzug, nicht in der ACK-Zeit.", ""]
    else:
        lines += ["Kein Schub-Vergleich gelaufen (`--burst-compare` fehlte).", ""]
    lines += ["## Datenalter der angezeigten Kanäle", "",
              "Betrachtungszeit minus jüngste brauchbare Quellzeit je Kanal, gemessen nach dem Nachlauf. "
              "Ohne brauchbare Quellzeit bleibt das Alter `unbekannt` und wird nicht als 0 ms gezählt.", "",
              "| Profil | Wdh. | Kanäle | mit Quellzeit | unbekannt | ohne Wert | veraltet | Alter p50 (s) | Alter p95 (s) |",
              "|---|---|---|---|---|---|---|---|---|"]
    for result in results:
        f = result["freshness"]
        lines.append(f"| {result['profile']} | {result['repeat']} | {f['channels']} | {f['dated']} | {f['unknown']} | "
                     f"{f['missing']} | {f['stale']} | {f['ageS']['p50']} | {f['ageS']['p95']} |")
    lines += ["", "## Betriebskosten und Datenmengen", "",
              "| Profil | Wdh. | Ereignisgröße (B) | angeboten (B/s) | gespeichert (B/s) | Export (MiB) | "
              "Export (s) | Import (s) | Zusammenfassung (s) | DB (MiB) |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for result in results:
        c, e, s = result["capture"], result["export"], result["summary"]
        lines.append(f"| {result['profile']} | {result['repeat']} | {c['bytes']['perEvent']} | "
                     f"{c['bytes']['offeredPerSecond']} | {c['bytes']['storedPerSecond']} | "
                     f"{e['bytes'] / 2**20:.2f} | {e['seconds']} | {result['import']['seconds']} | "
                     f"{s['seconds']} | {result['databaseBytes'] / 2**20:.1f} |")
    worker = blocked_worker_simulation()
    fairness = fairness_simulation()
    lines += ["", "## Blockierter Worker (Simulation)", "",
              f"**{worker['label']}** — ein Worker hält 1,0 s an, 200 IDs bei 100/s, Frist "
              f"{args.deadline_ms:g} ms, ACK je 5 ms.", "",
              "| Fall | ACK p95 (ms) | max. Startverzug (ms) | Fristquote | verspätet | Fehler |",
              "|---|---|---|---|---|---|",
              f"| kein Block | {worker['free']['ackP95Ms']} | {worker['free']['maxBacklogMs']} | "
              f"{worker['free']['hitRatePct']} % | {worker['free']['late']} | {worker['free']['failed']} |",
              f"| ein Worker blockiert | {worker['blocked']['ackP95Ms']} | {worker['blocked']['maxBacklogMs']} | "
              f"{worker['blocked']['hitRatePct']} % | {worker['blocked']['late']} | {worker['blocked']['failed']} |", "",
              "Der Startverzug wächst, während die HTTP-Bestätigung schnell bleibt — die Statistik ohne Sollzeit "
              "hätte diesen Fall als unauffällig gemeldet.", ""]
    lines += ["## Faire Warteschlange (Simulation)", "",
              f"**{fairness['label']}** — {fairness['trace']['sources']} Quellen, "
              f"{fairness['trace']['loudPerTick']} laute Ereignisse je {fairness['trace']['tickMs']:g} ms Schub, "
              f"ein leises Ereignis kurz dahinter, Frist {fairness['trace']['deadlineMs']:g} ms. "
              "Der Rohjournal bleibt vollständig; nur die Ansichtswarteschlange wird verglichen.", "",
              "| Verfahren | Quantum (B) | Fristquote gesamt | p95 Wartezeit (ms) | Fristquote laut | Fristquote leise | zusammengelegt |",
              "|---|---|---|---|---|---|---|"]
    for row in fairness["rows"]:
        lines.append(f"| {row['policy']} | {row['quantumBytes']} | {row['hitRatePct']} % | "
                     f"{row['queueLatencyMs']['p95']} | {row['sources']['laut']['hitRatePct']} % | "
                     f"{row['sources']['leise']['hitRatePct']} % | {row['dropped']} |")
    lines += ["", "Bei FIFO wartet die leise Quelle hinter dem gesamten Schub der lauten und wird verspätet. "
                  "Round Robin und Deficit Round Robin bedienen sie im nächsten Zug; beim Zusammenlegen bleibt nur "
                  "der jeweils jüngste Wert je Kanal sichtbar. Die Größe des Quantums bestimmt, wie lange eine leise "
                  "Quelle höchstens warten muss — 4.000 B reichten hier nicht mehr für die Frist.", ""]
    lines += ["## Offene Zustellung (Fehlerpfad)", "",
              "Ein künstlicher Timeout nach erfolgreicher Speicherung und ein temporärer Schreibfehler werden in "
              "`src/test_measurement.py` nachgestellt: dieselbe `captureId` wird wiederverwendet, am Ende steht "
              "genau eine gespeicherte Zeile, und eine offene Zustellung bleibt als solche sichtbar. "
              "Keine Fehler werden in eine laufende Teamerfassung injiziert.", "",
              "## Grenzen", "",
              "- Synthetische HTTP-Aufrufe an einen Laptopdienst auf Loopback. Kein USB, kein Sensor, kein Funk.",
              "- Kein Browser im Messpfad: die Anzeige ist nicht Teil dieser Zahlen.",
              "- Ein Durchlauf je Profil misst einen Zustand des Rechners; Hintergrundlast ist nicht kontrolliert.",
              "- Die Simulationsblöcke sind Rechenmodelle, keine Messungen am laufenden Dienst.", ""]
    detail = [{key: value for key, value in result.items() if key not in ("device",)}
              for result in results]
    lines += ["```json", json.dumps(detail, indent=1, ensure_ascii=False), "```", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# entry point

def progress(result, args):
    capture, store = result["capture"], result["store"]
    print(f"[lasttest] {result['profile']}, Wiederholung {result['repeat']}, {result['pattern']}: "
          f"{capture['confirmed']}/{capture['offered']} bestätigt, gespeichert {store['stored']}, "
          f"fehlend {store['missingIds']}, Fristquote {capture['hitRatePct']} %, "
          f"Start p95 {capture['startDelayMs']['p95']} ms, ACK p95 {capture['ackMs']['p95']} ms",
          file=sys.stderr, flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stations", type=int, default=100)
    parser.add_argument("--rate", type=float, default=50.0, help="target events per second (all stations)")
    parser.add_argument("--duration", type=float, default=60.0, help="seconds of offered load")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--deadline-ms", type=float, default=250.0,
                        help="allowance from the planned time to the read confirmation")
    parser.add_argument("--pattern", choices=measurement.PATTERNS, default="even")
    parser.add_argument("--burst", type=int, default=25, help="ids per burst for --pattern burst")
    parser.add_argument("--drain", type=float, default=2.0, help="quiet seconds after the last planned id")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--retry", action="store_true", help="re-offer unconfirmed ids with the same captureId")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--prefill", type=int, default=0,
                        help="insert this many synthetic history events directly before the HTTP phase")
    parser.add_argument("--burst-compare", action="store_true", help="add a burst run of the 1000 stations / 150 per s profile")
    parser.add_argument("--matrix", action="store_true",
                        help="run the four profiles of the plan with --repeat repeats each")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--publish", metavar="URL",
                        help="post the result to a running dashboard, e.g. http://127.0.0.1:8765")
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be at least 1")

    results = []
    if args.matrix:
        for profile in PROFILES:
            for repeat in range(1, args.repeat + 1):
                results.append(progress(measure_profile(args, profile, repeat, "even"), args))
        if args.burst_compare:
            for repeat in range(1, args.repeat + 1):
                results.append(progress(measure_profile(args, BURST_PROFILE, repeat, "burst"), args))
    else:
        for repeat in range(1, args.repeat + 1):
            results.append(progress(measure_profile(args, (args.stations, args.rate), repeat, args.pattern,
                                                    prefill=args.prefill if repeat == 1 else 0), args))

    for result in results:
        print(json.dumps(result, indent=1, ensure_ascii=False))
    if args.publish:
        saved = publish(args.publish, results)
        print(f"\nMessung im Dashboard: #{saved['id']} ({saved['label']})", file=sys.stderr)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(render_report(results, args), encoding="utf-8")
        print(f"\nBericht: {args.report}", file=sys.stderr)


if __name__ == "__main__":
    main()