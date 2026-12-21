"""Measure the end-user Windows command including cmd, interpreter, JSON and return.
Pass a representative mix of local files. Only the report will be created.
"""

from __future__ import annotations
from pathlib import Path
import argparse
import hashlib
import json
import os
import platform
import re
import statistics
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]


def run_case(files, engine):
    # Reject cmd metacharacters in user-selected file names. Launch from the tools folder.
    if any(re.search(r'[&|<>^!%()"\r\n]', str(f)) for f in files):
        raise ValueError("Choose paths without shell metacharacters for this Windows CMD benchmark.")
    t = time.perf_counter_ns()
    r = subprocess.run(
        [
            os.environ["COMSPEC"],
            "/d",
            "/v:off",
            "/c",
            "characters.cmd",
            "inspect",
            "--backend",
            engine,
            *files,
        ],
        cwd=ROOT,
        capture_output=True,
        timeout=180,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if r.returncode:
        raise RuntimeError((r.stderr + r.stdout).decode("utf8", "replace")[-410:])
    value = json.loads(r.stdout)
    assert value["ok"] and value["result"]["backend"] == engine and not value["result"]["fallback"]
    return (time.perf_counter_ns() - t) / 1.0e6, value["result"]["models"]


def compare(files, n=15):
    paths = [Path(p).resolve(strict=True) for p in files]
    values = {"python": [], "rust": []}
    expected = None
    for i in range(-1, n):
        for tag in list(values) if i % 2 == 0 else list(reversed(values)):
            duration, payload = run_case(paths, tag)
            if expected is None:
                expected = payload
            if expected != payload:
                raise RuntimeError("Inspection reports differ")
            if i >= 0:
                values[tag].append(round(duration, 4))
    times = {tag: round(statistics.median(x), 3) for tag, x in values.items()}
    return {
        "files": len(paths),
        "input_sha256": [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths],
        "bytes": sum(p.stat().st_size for p in paths),
        "runs": n,
        "wall_ms": values,
        "p50_ms": times,
        "speedup": round(times["python"] / times["rust"], 3),
        "same_results": True,
        "python_version": platform.python_version(),
        "scope": "characters.cmd inspect via cmd /d. Fresh processes, alternate order, one initial warmup pair excluded, includes JSON parse. Disk cache retained.",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("files", nargs="+")
    p.add_argument("--runs", type=int, default=15)
    a = p.parse_args()
    if os.name != "nt" or a.output.exists() or not 1 <= a.runs <= 500:
        p.error("Choose an unused output, 1-500 runs, on Windows")
    report = compare(a.files, a.runs)
    with a.output.open("x", encoding="utf8") as h:
        json.dump(report, h, indent=2)
    print(report["p50_ms"], report["speedup"])
