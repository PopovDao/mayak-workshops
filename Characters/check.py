"""Reference implementation and optional batch worker for skin and geometry checks."""

from __future__ import annotations

import json
import os
import importlib.util
from functools import lru_cache
import sys

from model import HERE, prepare, require
from kernel import FIELDS, scan as reference_scan

SCHEMA = 1
NATIVE = HERE / "bin" / ("_native.pyd" if os.name == "nt" else "_native.so")


@lru_cache(maxsize=1)
def load_scanner(binary):
    spec = importlib.util.spec_from_file_location("mayak_characters._native", str(binary))
    if spec is None or spec.loader is None:
        raise ImportError("Missing native character scanner")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.scan


def evaluate(specs, binary=None):
    data = json.dumps(
        {"schema": SCHEMA, "jobs": specs}, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()
    require(len(data) <= 16 * 1024**2, "Scan plan too large. Split into smaller batches.")
    if binary is None:
        text = reference_scan(data.decode("utf-8"))
        require(text != "invalid", "Input changed before inspection or file was unreadable")
        return json.loads(text)["rows"]
    value = load_scanner(binary)(data.decode("utf-8"))
    require(value != "invalid", "Cannot scan this plan or file contents changed")
    result = json.loads(value)
    require(isinstance(result, dict) and result.get("schema") == SCHEMA, "Incorrect scanner version")
    stats = result.get("rows")
    require(isinstance(stats, list) and len(stats) == len(specs), "Incomplete native comparison")
    for o in stats:
        require(
            isinstance(o, dict)
            and set(o) == set(FIELDS)
            and all(type(v) is int and 0 <= v <= 2**34 for v in o.values()),
            "Bad native response",
        )
    return stats


def run_checks(specs, backend="auto", binary=NATIVE):
    require(backend in ("auto", "python", "rust"), "Use auto, python or rust")
    reason = ""
    substantial = sum(b["count"] for s in specs for b in s["blocks"]) >= 2500
    if backend == "auto" and substantial and not binary.is_file():
        reason = "Native scanner unavailable"
    if backend == "rust" or (backend == "auto" and substantial and binary.is_file()):
        try:
            return evaluate(specs, binary), "rust", ""
        except (OSError, RuntimeError, ValueError, ImportError, AttributeError, TypeError) as e:
            if backend == "rust":
                raise
            reason = str(e)[:250]
    return evaluate(specs), "python", reason


def issues(header, stats):
    result = []
    for k in (
        "bad_positions",
        "bad_indices",
        "bad_joints",
        "bad_weights",
        "missing_weights",
        "no_influence",
    ):
        if stats[k]:
            result.append({"kind": k, "count": stats[k], "severity": "error"})
    for k in ("missing_skin", "sum_mismatch", "over_four"):
        if stats[k]:
            result.append({"kind": k, "count": stats[k], "severity": "warning"})
    if not header["rigs"]:
        result.append({"kind": "static", "count": 1, "severity": "note"})
    if not header["clips"]:
        result.append({"kind": "bind_only", "count": 1, "severity": "note"})
    return result


def inspect_files(paths, backend="auto", binary=NATIVE):
    require(1 <= len(paths) <= 64, "Choose 1 to 64 GLB files")
    prepared = [prepare(p) for p in paths]
    stats, used, reason = run_checks([s for _, s in prepared], backend, binary)
    items = []
    for (header, spec), row in zip(prepared, stats):
        findings = issues(header, row)
        items.append(
            {
                **header,
                "details": row,
                "issues": findings,
                "readable": not any(v["severity"] == "error" for v in findings),
            }
        )
    return {"schema": SCHEMA, "backend": used, "fallback": reason, "models": items}


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(
        description="Inspect self-contained character GLBs without modifying them."
    )
    cli.add_argument("paths", nargs="+")
    cli.add_argument("--backend", choices=("auto", "python", "rust"), default="auto")
    opts = cli.parse_args()
    try:
        print(json.dumps(inspect_files(opts.paths, opts.backend), ensure_ascii=False, allow_nan=False))
    except Exception as e:
        print(str(e), file=sys.stderr)
        raise SystemExit(2)
