"""Alternate backends, check parity every time and include fresh CLI wall time."""

from __future__ import annotations
import argparse
import datetime
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
import model


def timed(fn):
    t = time.perf_counter_ns()
    value = fn()
    return (time.perf_counter_ns() - t) / 1e6, value


def stats(xs):
    data = sorted(xs)
    return {
        "p50_ms": round(statistics.median(xs), 3),
        "p95_ms": round(data[math.ceil(0.95 * len(data)) - 1], 3),
        "min_ms": round(data[0], 3),
        "raw_ms": [round(x, 4) for x in xs],
    }


def cli(paths, tag):
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", ROOT / "check.py", "--backend", tag, *paths],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        capture_output=True,
        timeout=160,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace"))
    data = json.loads(result.stdout)
    if data["backend"] != tag or data["fallback"]:
        raise RuntimeError("Unexpected backend")
    return data["models"]


def compare(paths, reps):
    paths = [Path(p).resolve(strict=True) for p in paths]
    tags = ("python", "rust")
    wall = {}
    for k in tags:
        ms, r = timed(lambda: cli(paths, k))
        wall[k] = round(ms, 3)
        if k == tags[0]:
            expected = r
        elif expected != r:
            raise AssertionError("First launches differ")
    result = {
        "files": len(paths),
        "size": sum(h["bytes"] for h in expected),
        "vertices": sum(h["vertices"] for h in expected),
        "clips": sum(len(h["clips"]) for h in expected),
        "first_cli_ms": wall,
        "runs": reps,
        "layers": {},
    }
    specs = [model.prepare(p)[1] for p in paths]
    per_tag = {}
    for label, fn in [
        ("cli", lambda k: cli(paths, k)),
        ("loaded", lambda k: check.inspect_files(paths, k)["models"]),
        ("kernel", lambda k: check.run_checks(specs, k)[0]),
    ]:
        reference = expected if label != "kernel" else [h["details"] for h in expected]
        values = {tag: [] for tag in tags}
        for it in range(-1, reps):
            for tag in tags if it % 2 == 0 else tags[::-1]:
                dt, value = timed(lambda: fn(tag))
                if value != reference:
                    raise AssertionError(label + " mismatch on " + tag)
                if it >= 0:
                    values[tag].append(dt)
        per_tag = {k: stats(values[k]) for k in tags}
        per_tag["speedup"] = round(
            statistics.median(values["python"]) / statistics.median(values["rust"]), 3
        )
        per_tag["saved_ms"] = round(
            statistics.median(values["python"]) - statistics.median(values["rust"]), 3
        )
        result["layers"][label] = per_tag
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", nargs="+")
    p.add_argument("--runs", type=int, default=15)
    p.add_argument("--out", type=Path)
    p.add_argument("--individual", action="store_true", help="Also measure each GLB separately")
    a = p.parse_args()
    if not 1 <= a.runs <= 1000:
        p.error("Expected between 1 and 1000 repetitions")
    groups = {"batch": a.files}
    if a.individual and len(a.files) > 1:
        groups.update({str(i) + " " + Path(f).name: [f] for i, f in enumerate(a.files, 1)})
    meta = {
        "measured_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "host": platform.system() + " " + platform.machine(),
        "python": platform.python_version(),
        "native_sha256": hashlib.sha256(check.NATIVE.read_bytes()).hexdigest(),
        "notes": "Times in ms. First observations are not a flushed disk cache. One warmup pair excluded per layer. Matching results required for every trial.",
        "samples": {},
    }
    for key, ps in groups.items():
        meta["samples"][key] = compare(ps, a.runs)
    text = json.dumps(meta, ensure_ascii=False, indent=2)
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
