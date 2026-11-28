"""Synthetic software load test of the local capture service (Phase 8).

SYNTHETIC — measures the laptop service only. It says nothing about radio
capacity, range or the behaviour of real stations.

    python src/loadtest.py --stations 100 --rate 50 --duration 60 --report docs/nachweise/lasttest.md
"""
import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import threading
import time
import tracemalloc
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from domain import iso  # noqa: E402
from server import Handler, ThreadingHTTPServer  # noqa: E402
from store import Store  # noqa: E402


def post(url, body, timeout=10):
    request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def get(url, timeout=120):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.read()


def percentile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(q * (len(ordered) - 1))))]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stations", type=int, default=100)
    parser.add_argument("--rate", type=float, default=50.0, help="target events per second (all stations)")
    parser.add_argument("--duration", type=float, default=60.0, help="seconds")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--prefill", type=int, default=0,
                        help="insert this many synthetic history events directly before the HTTP phase")
    args = parser.parse_args()

    temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    db_path = Path(temp.name) / "load.sqlite3"
    store = Store(db_path)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    httpd.store = store
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{httpd.server_port}"

    stations = [f"syn-{i:04d}" for i in range(args.stations)]
    run = post(base + "/api/runs", {"name": "SYNTHETISCHER LASTTEST", "mode": "test",
                                    "purpose": "Softwarelast, kein Funknachweis",
                                    "config": {"expectedStations": [
                                        {"id": s, "channels": [{"channel": "temperature", "unit": "°C", "maxAgeS": 30}]}
                                        for s in stations]}})
    session = post(base + "/api/sessions", {"adapter": "synthetic-load", "runId": run["id"]})

    prefill = None
    if args.prefill:
        # day-scale history written directly (not via HTTP) to measure evaluation cost
        import sqlite3
        from contextlib import closing
        from domain import content_key
        t_start = time.time() - args.prefill * 0.6
        rows = []
        for i in range(args.prefill):
            t = t_start + i * 0.6
            event = {"schemaVersion": 1, "kind": "telemetry", "nodeId": stations[i % len(stations)], "bootId": "prefill",
                     "messageId": f"p{i}", "generatedAt": iso(t),
                     "readings": [{"name": "temperature", "unit": "°C", "value": 20.0}]}
            rows.append((t, json.dumps(event), json.dumps([event["nodeId"], "prefill", f"p{i}"]), run["id"],
                         session["id"], t, t, content_key(event)))
        with closing(sqlite3.connect(db_path)) as db, db:
            db.executemany("INSERT INTO events(received,payload,duplicate,identity,run_id,session_id,stored,source_time,"
                           "time_quality,content,origin) VALUES(?,?,0,?,?,?,?,?,'reported',?,'prefill')", rows)
        timings = []
        for _ in range(3):
            t0 = time.perf_counter()
            get(f"{base}/api/runs/{run['id']}/summary")
            timings.append(round(time.perf_counter() - t0, 3))
        prefill = {"events": args.prefill, "summarySeconds": timings}

    total = int(args.rate * args.duration)
    latencies, errors, sent_ids = [], [], []
    lock = threading.Lock()
    start = time.perf_counter()

    def send(i):
        due = start + i / args.rate
        delay = due - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        station = stations[i % len(stations)]
        body = {"schemaVersion": 1, "kind": "telemetry", "nodeId": station, "bootId": "load",
                "messageId": str(i), "generatedAt": iso(time.time()),
                "readings": [{"name": "temperature", "unit": "°C", "value": 20 + (i % 50) / 10}],
                "sessionId": session["id"], "captureId": f"load:{i}"}
        t0 = time.perf_counter()
        try:
            post(base + "/api/events", body)
            elapsed = time.perf_counter() - t0
            with lock:
                latencies.append(elapsed)
                sent_ids.append(i)
        except Exception as error:  # noqa: BLE001 - every failure is a measurement
            with lock:
                errors.append(f"{i}: {error}")

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(send, range(total)))
    capture_seconds = time.perf_counter() - start

    stored = {row["event"]["messageId"] for row in store.run_events(run["id"])}
    missing = sorted(set(str(i) for i in range(total)) - stored, key=int)

    tracemalloc.start()
    t0 = time.perf_counter()
    summary = json.loads(get(f"{base}/api/runs/{run['id']}/summary"))
    summary_seconds = time.perf_counter() - t0
    _, summary_peak = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    t0 = time.perf_counter()
    exported = get(f"{base}/api/runs/{run['id']}/export")
    export_seconds = time.perf_counter() - t0
    _, export_peak = tracemalloc.get_traced_memory()
    tracemalloc.reset_peak()
    t0 = time.perf_counter()
    request = urllib.request.Request(base + "/api/import", data=exported, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        imported = json.load(response)
    import_seconds = time.perf_counter() - t0
    _, import_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    journal_t0 = time.perf_counter()
    get(f"{base}/api/runs/{run['id']}/journal?limit=100")
    journal_seconds = time.perf_counter() - journal_t0

    httpd.shutdown()
    httpd.server_close()
    db_size = os.path.getsize(db_path)
    result = {
        "label": "SYNTHETISCH — Softwarelast des Laptopdienstes, kein Funk- oder Hardwarenachweis",
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "device": {"platform": platform.platform(), "processor": platform.processor() or "unbekannt",
                   "python": platform.python_version(), "cpus": os.cpu_count()},
        "parameters": {"stations": args.stations, "targetRate": args.rate, "durationS": args.duration,
                       "workers": args.workers, "events": total},
        "capture": {"seconds": round(capture_seconds, 2), "achievedRate": round(len(latencies) / capture_seconds, 1),
                    "stored": len(stored), "missingIds": len(missing), "missingSample": missing[:10],
                    "errors": len(errors), "errorSample": errors[:5],
                    "latencyMs": {"p50": round(1000 * percentile(latencies, 0.5), 1) if latencies else None,
                                  "p95": round(1000 * percentile(latencies, 0.95), 1) if latencies else None,
                                  "max": round(1000 * max(latencies), 1) if latencies else None,
                                  "mean": round(1000 * statistics.mean(latencies), 1) if latencies else None}},
        "summary": {"seconds": round(summary_seconds, 3), "pythonPeakMiB": round(summary_peak / 2**20, 1),
                    "met": summary["result"]["met"], "denominator": summary["result"]["denominator"]},
        "journalPageSeconds": round(journal_seconds, 3),
        "export": {"bytes": len(exported), "seconds": round(export_seconds, 2),
                   "pythonPeakMiB": round(export_peak / 2**20, 1)},
        "import": {"events": imported["events"], "seconds": round(import_seconds, 2),
                   "pythonPeakMiB": round(import_peak / 2**20, 1)},
        "databaseBytes": db_size,
        "prefill": prefill,
    }
    print(json.dumps(result, indent=1, ensure_ascii=False))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        c, s, e, i = result["capture"], result["summary"], result["export"], result["import"]
        lines = [
            f"# Lasttest {result['date']}", "",
            f"**{result['label']}**", "",
            f"- Gerät: {result['device']['platform']}, {result['device']['processor']}, {result['device']['cpus']} CPUs, Python {result['device']['python']}",
            f"- Parameter: {args.stations} Stationen, Zielrate {args.rate:g}/s, {args.duration:g} s, {args.workers} parallele Sender, {total} Ereignisse",
            f"- Erreicht: {c['achievedRate']}/s in {c['seconds']} s; gespeichert {c['stored']}, fehlende IDs {c['missingIds']}, Fehler {c['errors']}",
            f"- Annahmelatenz: p50 {c['latencyMs']['p50']} ms, p95 {c['latencyMs']['p95']} ms, max {c['latencyMs']['max']} ms",
            f"- Zusammenfassung über alle Ereignisse: {s['seconds']} s, Python-Spitze {s['pythonPeakMiB']} MiB, erfüllt {s['met']}/{s['denominator']}",
            f"- Journalseite (100): {result['journalPageSeconds']} s",
            f"- Export: {e['bytes'] / 2**20:.1f} MiB in {e['seconds']} s (Python-Spitze {e['pythonPeakMiB']} MiB)",
            f"- Import desselben Exports: {i['events']} Ereignisse in {i['seconds']} s (Python-Spitze {i['pythonPeakMiB']} MiB)",
            f"- Datenbankgröße: {result['databaseBytes'] / 2**20:.1f} MiB",
            *([f"- Vorbefüllung {prefill['events']} Ereignisse direkt in SQLite; Zusammenfassung erster/zweiter/dritter Abruf: "
               f"{' / '.join(f'{x} s' for x in prefill['summarySeconds'])}"] if prefill else []), "",
            "```json", json.dumps(result, indent=1, ensure_ascii=False), "```", ""]
        args.report.write_text("\n".join(lines), encoding="utf-8")
    temp.cleanup()


if __name__ == "__main__":
    main()
