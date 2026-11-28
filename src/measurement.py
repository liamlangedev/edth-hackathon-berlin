"""Deadline measurement and queue comparisons for the local capture service.

Pure functions over monotonic nanosecond timestamps (``time.perf_counter_ns``).
Nothing here reads a clock, opens a socket or touches the database, so the same
inputs always produce the same numbers and the rules can be tested without a
running server.

Terms follow docs/fusion-all2-plan.md section 2:

``start delay``   start of the HTTP call minus the planned time of the id.
``acknowledgement`` end of the fully read response minus start of the call.
``sojourn``       end of the fully read response minus the planned time.
``deadline``      planned time plus a fixed allowance; the hit rate divides the
                  ids confirmed inside it by **all offered ids**, never by the
                  confirmed ones only.
``data age``      view time minus the newest usable source time; unknown source
                  time yields ``None`` (unknown), not ``0``.

A planned id always keeps a state: ``confirmed``, ``failed`` or ``not-started``.
A missed or unsuccessful id therefore cannot disappear from a report.
"""
import math

NS = 1_000_000_000

CONFIRMED = "confirmed"
FAILED = "failed"
NOT_STARTED = "not-started"
PATTERNS = ("even", "burst")
POLICIES = ("fifo", "latest", "round-robin", "drr")


# --------------------------------------------------------------------------
# plan

def schedule(total, rate, start_ns, pattern="even", burst=25):
    """Planned due times in ns, independent of how many workers are free.

    ``even`` spaces ``total`` ids at ``rate`` per second from ``start_ns``.
    ``burst`` keeps the same ids, total and mean rate but offers them in groups
    of ``burst`` at the same instant, one group per ``burst / rate`` seconds.
    """
    if total < 0:
        raise ValueError("total cannot be negative")
    if total and rate <= 0:
        raise ValueError("rate must be positive")
    if pattern not in PATTERNS:
        raise ValueError(f"pattern must be one of {', '.join(PATTERNS)}")
    if pattern == "burst" and burst < 1:
        raise ValueError("burst must be at least 1")
    due = []
    if pattern == "even":
        for i in range(total):
            due.append(start_ns + int(i * NS / rate))
        return due
    group = 0
    i = 0
    while i < total:
        group_start = start_ns + int(group * burst * NS / rate)
        for _ in range(min(burst, total - i)):
            due.append(group_start)
            i += 1
        group += 1
    return due


def outcome(index, due_ns):
    """One planned id with nothing observed yet."""
    return {"id": index, "due_ns": due_ns, "start_ns": None, "end_ns": None,
            "state": NOT_STARTED, "status": None, "error": None}


def observe(record, start_ns, end_ns, status):
    """Record a finished attempt on a planned id.

    ``status`` is the HTTP status of a fully read response. A non-2xx response is
    a failure but keeps its measured acknowledgement time, so a slow error is not
    mistaken for a fast one.
    """
    record["start_ns"] = start_ns
    record["end_ns"] = end_ns
    record["status"] = status
    if status is not None and 200 <= status < 300:
        record["state"] = CONFIRMED
    else:
        record["state"] = FAILED
    return record


def fail(record, start_ns, end_ns, error):
    """Record an attempt that never produced a readable response."""
    record["start_ns"] = start_ns
    record["end_ns"] = end_ns
    record["state"] = FAILED
    record["error"] = error
    return record


# --------------------------------------------------------------------------
# summary

def percentile(values, q):
    """Nearest-rank percentile: the smallest value that covers q of the sample."""
    ordered = sorted(values)
    if not ordered:
        return None
    rank = max(0, math.ceil(q * len(ordered)) - 1)
    return ordered[min(rank, len(ordered) - 1)]


def quantiles(values):
    """p50/p95/p99/max/mean plus the count the quantiles are based on."""
    if not values:
        return {"count": 0, "p50": None, "p95": None, "p99": None, "max": None, "mean": None}
    return {"count": len(values), "p50": percentile(values, 0.5), "p95": percentile(values, 0.95),
            "p99": percentile(values, 0.99), "max": max(values), "mean": sum(values) / len(values)}


def quantiles_ms(values_ns):
    """Quantiles of ns samples, reported in ms with one decimal."""
    block = quantiles(values_ns)
    for key in ("p50", "p95", "p99", "max", "mean"):
        block[key] = None if block[key] is None else round(block[key] / 1_000_000, 1)
    return block


def summarize(records, deadline_ns):
    """Counts and quantiles per state, always against all offered ids.

    ``hit_rate`` is ``confirmed_in_time / offered``. Failed and never started ids
    stay in the denominator, so an error cannot improve the hit rate.
    """
    offered = len(records)
    started = [r for r in records if r["start_ns"] is not None]
    confirmed = [r for r in records if r["state"] == CONFIRMED and r["end_ns"] is not None]
    # disjoint: a record is confirmed, failed or never started, never two of them
    failed = [r for r in records if r["state"] == FAILED and r["start_ns"] is not None]
    not_started = [r for r in records if r["start_ns"] is None]
    in_time = [r for r in confirmed if r["end_ns"] - r["due_ns"] <= deadline_ns]
    late = [r for r in confirmed if r["end_ns"] - r["due_ns"] > deadline_ns]
    ack_ns = [r["end_ns"] - r["start_ns"] for r in confirmed]
    sojourn_ns = [r["end_ns"] - r["due_ns"] for r in confirmed]
    start_delay_ns = [r["start_ns"] - r["due_ns"] for r in started]
    return {
        "offered": offered,
        "started": len(started),
        "confirmed": len(confirmed),
        "failed": len(failed),
        "notStarted": len(not_started),
        "inTime": len(in_time),
        "late": len(late),
        "accounted": len(confirmed) + len(failed) + len(not_started),
        "hitRate": (len(in_time) / offered) if offered else None,
        "hitRatePct": (round(100.0 * len(in_time) / offered, 2) if offered else None),
        "denominator": offered,
        "maxBacklogMs": round(max(start_delay_ns) / 1_000_000, 1) if start_delay_ns else None,
        "startDelayMs": quantiles_ms(start_delay_ns),
        "ackMs": quantiles_ms(ack_ns),
        "sojournMs": quantiles_ms(sojourn_ns),
        "pendingIds": [r["id"] for r in records if r["state"] != CONFIRMED],
    }


def by_source(records, deadline_ns):
    """Hit rate per source, for the fairness question of section 3."""
    groups = {}
    for record in records:
        groups.setdefault(record.get("source", "-"), []).append(record)
    out = {}
    for source, rows in sorted(groups.items()):
        block = summarize(rows, deadline_ns)
        out[source] = {"offered": block["offered"], "inTime": block["inTime"], "late": block["late"],
                       "failed": block["failed"] + block["notStarted"],
                       "hitRatePct": block["hitRatePct"]}
    return out


# --------------------------------------------------------------------------
# data freshness

def data_age(view_time, source_time, max_age=None):
    """View time minus the newest usable source time.

    ``None`` means the age is unknown, which is not the same as 0 s. An age above
    ``max_age`` (when given) is reported as is; callers label the freshness.
    """
    if source_time is None:
        return None
    age = max(0.0, float(view_time) - float(source_time))
    return age


def freshness_label(age, max_age):
    if age is None:
        return "time-unknown"
    return "fresh" if age <= max_age else "stale"


# --------------------------------------------------------------------------
# simulated queues (section 3): the raw journal stays complete, only the view
# or background queue is compared. These numbers are a simulation, never a
# measurement of the running service.

def _key(item):
    return (item["source"], item.get("channel", "-"))


def _order(items, index):
    return (items[index]["due_ns"], index)


def _next_turn(pending, items, policy, rotation, deficits, quantum):
    """Indices to process next, in order. One turn belongs to one source."""
    if policy in ("fifo", "latest"):
        return [min(pending, key=lambda i: _order(items, i))]
    sources = sorted({items[i]["source"] for i in pending})
    source = sources[rotation[0] % len(sources)]
    rotation[0] = (rotation[0] + 1) % len(sources)
    queue = sorted([i for i in pending if items[i]["source"] == source], key=lambda i: _order(items, i))
    if policy == "round-robin":
        return queue[:1]
    # deficit round robin: as many head items as the byte quantum covers, the
    # rest of the quantum is carried into this source's next turn
    deficit = deficits.get(source, 0) + quantum
    turn = []
    for index in queue:
        if deficit < items[index]["size"]:
            break
        deficit -= items[index]["size"]
        turn.append(index)
    if not turn:  # a quantum below one event still processes one event
        turn, deficit = queue[:1], 0
    deficits[source] = deficit
    return turn


def simulate_queue(arrivals, deadline_ns, service_ns_per_byte=2_000_000, quantum=4_000, policy="fifo"):
    """Single-server queue over a fixed arrival trace.

    ``arrivals`` items: ``{"id", "source", "channel", "due_ns", "size"}`` with
    ``size`` in bytes. The server costs ``service_ns_per_byte`` per byte.

    ``fifo`` keeps everything in arrival order. ``latest`` coalesces per
    source+channel: a newer pending value drops the older pending one, because
    only the current state is rendered; the raw journal keeps both. Both
    ``round-robin`` and ``drr`` rotate over sources, ``drr`` by a byte quantum so
    a source with large events cannot dominate the queue.

    Returns per-source hit rates against the offered per-source ids, queue
    latency quantiles and the number of items coalesced away.
    """
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {', '.join(POLICIES)}")
    items = [dict(a, dropped=False, delivered_ns=None) for a in sorted(arrivals, key=lambda a: (a["due_ns"], a["id"]))]
    if not items:
        return {"policy": policy, "offered": 0, "dropped": 0, "delivered": 0,
                "hitRatePct": None, "queueLatencyMs": quantiles_ms([]), "sources": {}}
    rotation, deficits = [0], {}
    pending, next_arrival = [], 0
    now = items[0]["due_ns"]
    while next_arrival < len(items) or pending:
        while next_arrival < len(items) and items[next_arrival]["due_ns"] <= now:
            index = next_arrival
            next_arrival += 1
            if policy == "latest":
                for other in [p for p in pending if _key(items[p]) == _key(items[index])]:
                    items[other]["dropped"] = True
                pending = [p for p in pending if _key(items[p]) != _key(items[index])]
            pending.append(index)
        if not pending:
            now = items[next_arrival]["due_ns"]
            continue
        for chosen in _next_turn(pending, items, policy, rotation, deficits, quantum):
            pending.remove(chosen)
            finish = now + items[chosen]["size"] * service_ns_per_byte
            items[chosen]["delivered_ns"] = finish
            now = finish
    delivered = [item for item in items if not item["dropped"]]
    in_time = [item for item in delivered if item["delivered_ns"] - item["due_ns"] <= deadline_ns]
    sources = {}
    for item in items:
        block = sources.setdefault(item["source"], {"offered": 0, "delivered": 0, "dropped": 0,
                                                    "inTime": 0, "late": 0, "bytes": 0})
        block["offered"] += 1
        if item["dropped"]:
            block["dropped"] += 1
            continue
        block["delivered"] += 1
        block["bytes"] += item["size"]
        if item["delivered_ns"] - item["due_ns"] <= deadline_ns:
            block["inTime"] += 1
        else:
            block["late"] += 1
    for block in sources.values():
        # coalesced values are not promised to render, so they are no deadline miss
        block["hitRatePct"] = round(100.0 * block["inTime"] / block["delivered"], 2) if block["delivered"] else None
    return {
        "policy": policy,
        "offered": len(items),
        "delivered": len(delivered),
        "dropped": sum(1 for item in items if item["dropped"]),
        "inTime": len(in_time),
        "hitRatePct": round(100.0 * len(in_time) / len(delivered), 2) if delivered else None,
        "queueLatencyMs": quantiles_ms([item["delivered_ns"] - item["due_ns"] for item in delivered]),
        "sources": sources,
    }


def simulate_pool(due_ns, workers, ack_ns, blocked_workers=0, blocked_until_ns=0):
    """Worker pool with planned due times: the start delay of a blocked pool.

    A blocked worker cannot take the next id, so the other workers fall behind
    while every finished request keeps its fast acknowledgement. Returns the
    same records ``summarize`` expects.
    """
    if workers < 1:
        raise ValueError("workers must be at least 1")
    due = list(due_ns)
    ready = [0] * workers
    blocked = [blocked_until_ns if worker < blocked_workers else 0 for worker in range(workers)]
    records = []
    for index, due_at in enumerate(due):
        worker = min(range(workers), key=lambda w: max(ready[w], blocked[w]))
        start = max(due_at, ready[worker], blocked[worker])
        end = start + ack_ns
        ready[worker] = end
        records.append(observe(outcome(index, due_at), start, end, 201))
    return records