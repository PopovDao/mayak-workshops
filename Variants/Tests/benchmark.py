"""Benchmark identical in-memory plans with alternating order and full request overhead."""

import argparse
import datetime
import hashlib
import itertools
import math
import statistics
import time
import json
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

# Embedded Python isolates sys.path from the script location.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import api, pj, sc, gates, grow, spawns


def measure(fn):
    start = time.perf_counter_ns()
    value = fn()
    return (time.perf_counter_ns() - start) * 1e-6, value


def stats(times):
    return {
        "p50_ms": round(statistics.median(times), 4),
        "p95_ms": round(sorted(times)[math.ceil(0.95 * len(times)) - 1], 4),
        "raw_ms": [round(x, 4) for x in times],
    }


def levels(job, loops, classic=0):
    ref = None
    counts = {"reference": classic or loops, "python": loops, "rust": loops}
    results = {key: [] for key in counts}
    order = list(itertools.permutations(counts))
    for i in range(-1, loops):
        for key in order[(i + 1) % len(order)]:
            if i >= counts[key]:
                continue
            ms, out = measure(lambda: job(key))
            if out["backend"] != key:
                raise ValueError("Wrong backend " + out["backend"] + " expected " + key)
            agree = out["variants"]
            if ref is None:
                ref = agree
            if ref != agree:
                raise ValueError("Different output " + key)
            if i >= 0:
                results[key].append(ms)
    s = {key: stats(a) for key, a in results.items()}
    s["with_warnings"] = sum(1 for e in ref if e.get("warnings"))
    s["unique"] = len(set(e["new_hash"] for e in ref))
    s["compared"] = len(ref)
    return s


def command(sample, key):
    r = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", api.HERE / "plans.py", "Atrium", sample, "--backend", key],
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=90,
    )
    if r.returncode:
        raise ValueError((r.stdout + r.stderr).decode("utf8", "ignore")[-210:])
    return json.loads(r.stdout)


def run(file, reps, classic, cli):
    _, meta, doc = pj.load("Atrium")
    runs = {
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "python": platform.python_version(),
        "digest": sc.digest(doc),
        "module": hashlib.sha256(api.BINARY.read_bytes()).hexdigest(),
        "units": "milliseconds",
        "notes": "Clock includes validation of the base, fallback checks, conversion, hashing, spawn warnings and diffs. In-memory is one request. CLI also starts Python and reads all inputs and a second snapshot. Alternating order of the three implementations. One warm-up omitted per group. Timings include ambient load. P95 is nearest rank.",
        "jobs": {},
    }
    for size, n, kind in [
        (len(doc["items"]), 1, "gate"),
        (73, 16, "gate"),
        (73, 128, "gate"),
        (73, 128, "spawn"),
        (500, 1, "gate"),
        (500, 16, "gate"),
        (500, 128, "gate"),
        (500, 128, "spawn"),
    ]:
        page = grow(doc, size)
        variants = gates(n) if kind == "gate" else spawns(page, n)
        label = f"{kind}-{size}-{n}"
        row = levels(lambda key: api.plan_many(page, meta["target"], variants, key), reps, classic)
        row["items"] = len(page["items"])
        row["changes"] = len(variants[0])
        runs["jobs"][label] = row
        print(
            label,
            *[row[k]["p50_ms"] for k in ["reference", "python", "rust"]],
            "warnings",
            row["with_warnings"],
            flush=True,
        )
        file.write_text(json.dumps(runs, indent=2), encoding="utf8")
    if cli:
        with TemporaryDirectory() as td:
            for n, kind in [(1, "gate"), (128, "gate"), (128, "spawn")]:
                sample = Path(td) / "batch.json"
                sample.write_text(
                    api.pack(gates(n) if kind == "gate" else spawns(doc, n)), encoding="utf8"
                )
                name = f"cli-{kind}-73-{n}"
                row = levels(lambda key: command(sample, key), cli)
                runs["jobs"][name] = row
                print(name, *[row[k]["p50_ms"] for k in ["reference", "python", "rust"]], flush=True)
                file.write_text(json.dumps(runs, indent=2), encoding="utf8")
    assert sc.digest(pj.load("Atrium")[2]) == runs["digest"]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    p.add_argument("--repeat", default=21, type=int)
    p.add_argument("--classic", default=0, type=int)
    p.add_argument("--cli", default=15, type=int)
    a = p.parse_args()
    if (
        a.file.exists()
        or not 1 <= a.repeat <= 200
        or not 0 <= a.classic <= a.repeat
        or not 0 <= a.cli <= 100
    ):
        p.error("Use a fresh output name and valid repetition counts.")
    run(a.file, a.repeat, a.classic, a.cli)
