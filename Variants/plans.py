"""Read-only bulk change plans. Every candidate compares with the same saved scene."""

from __future__ import annotations
# Embeddable Python does not add the script directory to sys.path.
import sys as _sys
from pathlib import Path as _Path
if __name__ == "__main__":
    _sys.path.insert(0, str(_Path(__file__).resolve().parent))


import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
from functools import lru_cache

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "studio"))
import projects as pj
import scene as sc

BINARY = HERE / "bin" / ("_native.pyd" if os.name == "nt" else "_native.so")
CONTRACT = "257fbd01bcc6bf26742c0a473062b9c8340d61274c7caa362cee44f1afb67782"
SAME = hashlib.sha256(Path(sc.__file__).read_bytes()).hexdigest() == CONTRACT


def pack(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def standard(base, ops, target):
    doc = sc.validate(sc.apply(base, ops), target)
    return {"diff": sc.diff(base, doc), "warnings": sc.checks(doc), "new_hash": sc.digest(doc)}


def narrow(items, by_id, two, ops):
    # Unchanged identity, item count, assets, dimension and spawn count.
    # The canonical implementation handles every operation outside this small profile.
    if type(ops) is not list or not 1 <= len(ops) <= 256:
        return
    edits = {}
    patch = []
    seen = set()
    for op in ops:
        if type(op) is not dict or op.keys() != {"op", "id", "values"} or op["op"] != "set":
            return
        key = op["id"]
        if type(key) is not str or key not in by_id or key in seen:
            return
        seen.add(key)
        idx = by_id[key]
        before = items[idx]
        values = op["values"]
        if type(values) is not dict or not values:
            return
        for field, x in values.items():
            if field == "position":
                if not sc.check3(x, -2000, 2000) or (two and x[2] != 0):
                    return
            elif field == "size":
                if not sc.check3(x, 0.015, 1500):
                    return
            elif field == "yaw":
                if not sc.numeric(x, -360, 360):
                    return
            elif field == "color":
                if type(x) is not str or not re.fullmatch("[0-9a-fA-F]{6}", x):
                    return
            elif field == "solid":
                if type(x) is not bool or (x and before["kind"] in ("mark", "lamp", "spawn")):
                    return
            else:
                return
        after = before | values
        if before != after:
            edits[key] = {
                k: {"from": before[k], "to": after[k]} for k in before if before[k] != after[k]
            }
        # Replacing 1 by 1.0 does not change a diff, but it changes the canonical hash.
        patch.append((idx, after))
    diff = {"added": [], "removed": [], "edited": dict(sorted(edits.items())), "scene": {}}
    return patch, diff


def packet(doc, patches):
    return pack({"base": doc, "rows": patches, "schema": 1})


@lru_cache(maxsize=1)
def load_native(name):
    spec = importlib.util.spec_from_file_location("mayak_layout._native", str(name))
    if spec is None or spec.loader is None:
        raise ImportError("Missing layout scanner")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.assess


def native(doc, patches, binary=BINARY):
    data = packet(doc, patches)
    sc.require(len(data) <= 16 * 1024**2, "Scene batch too large")
    rows = json.loads(load_native(binary)(data))
    sc.require(type(rows) is list and len(rows) == len(patches), "Incomplete native result")
    for row in rows:
        sc.require(
            type(row) is list
            and len(row) == 2
            and isinstance(row[0], str)
            and re.fullmatch("[a-f0-9]{64}", row[0])
            and type(row[1]) is list
            and all(type(k) is int and 0 <= k < len(doc["items"]) for k in row[1])
            and row[1] == sorted(set(row[1])),
            "Bad native result",
        )
    return rows


def sparse(doc, patches):
    """Accelerated Python path. Reuse untouched JSON and obstacle checks."""
    items = doc["items"]
    table = {it["id"]: i for i, it in enumerate(items)}
    encoded = [pack(it).encode() for it in items]
    prefix, _, suffix = pack(doc).encode().partition(b'"items":[')
    prefix += b'"items":['
    suffix = suffix[suffix.rindex(b'],"movement":') :]
    spawn = next(i for i, it in enumerate(items) if it["kind"] == "spawn")

    def collisions(parts):
        return [
            table[s.removeprefix("Check the spawn point near ")]
            for s in sc.checks({"dimension": doc["dimension"], "items": parts})
        ]

    fixed = collisions(items)
    rows = []
    for changes in patches:
        codes = encoded.copy()
        modified = set()
        for idx, item in changes:
            codes[idx] = pack(item).encode()
            modified.add(idx)
        if spawn in modified:
            full = items.copy()
            for idx, item in changes:
                full[idx] = item
            hits = collisions(full)
        else:
            hits = [idx for idx in fixed if idx not in modified]
            hits.extend(collisions([items[spawn]] + [item for _, item in changes]))
            hits.sort()
        key = hashlib.sha256(prefix + b",".join(codes) + suffix).hexdigest()
        rows.append([key, hits])
    return rows


def plan_many(doc, target, candidates, backend="auto", expected=None, binary=BINARY):
    sc.require(backend in ("reference", "python", "rust", "auto"), "Unknown backend")
    sc.require(type(candidates) is list and 1 <= len(candidates) <= 256, "Choose one to 256 candidates")
    sc.require(
        sum(len(ops) for ops in candidates if type(ops) is list) <= 8192,
        "At most 8192 actions per batch",
    )
    sc.validate(doc, target)
    key = sc.digest(doc)
    sc.require(
        expected is None or expected == key, "The scene has changed. Read the current revision first"
    )
    items = doc["items"]
    ids = {it["id"]: i for i, it in enumerate(items)}
    results = []
    quick = []
    patches = []
    for idx, ops in enumerate(candidates):
        entry = {"index": idx}
        opt = (
            narrow(items, ids, doc["dimension"] == "2d", ops)
            if SAME and backend != "reference"
            else None
        )
        if opt is None:
            try:
                entry.update(standard(doc, ops, target), ok=True)
            except sc.StudioError as exc:
                entry.update(ok=False, error=str(exc))
        else:
            changes, entry["diff"] = opt
            patches.append(changes)
            quick.append(entry)
        results.append(entry)
    choice = "reference"
    fallback = ""
    if patches:
        prefer_native = backend == "rust" or (backend == "auto" and len(patches) >= 8)
        if prefer_native:
            try:
                rows = native(doc, patches, binary)
                choice = "rust"
            except (ImportError, OSError, AttributeError, TypeError, RuntimeError, ValueError) as err:
                if backend == "rust":
                    raise
                fallback = type(err).__name__ + ": native planner not available"
                prefer_native = False
        if not prefer_native:
            rows = sparse(doc, patches)
            choice = "python"
        for entry, (checksum, indices) in zip(quick, rows, strict=True):
            entry.update(
                ok=True,
                new_hash=checksum,
                warnings=["Check the spawn point near " + items[j]["id"] for j in indices],
            )
    return {
        "base_hash": key,
        "backend": choice,
        "fallback": fallback,
        "accelerated": len(quick),
        "reference": len(results) - len(quick),
        "variants": results,
    }


def plans(name, candidates, expected=None, backend="auto"):
    _, meta, doc = pj.load(name)
    result = plan_many(doc, meta["target"], candidates, backend, expected)
    sc.require(
        sc.digest(pj.load(name)[2]) == result["base_hash"],
        "Source scene changed while planning. Read it again.",
    )
    return {"project": name, **result}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project")
    cli.add_argument(
        "candidates",
        type=Path,
        help="JSON array of action arrays. Each starts at the same base revision.",
    )
    cli.add_argument("--expected", help="Fail if the saved scene hash changed")
    cli.add_argument("--backend", choices=["auto", "reference", "python", "rust"], default="auto")
    cli.add_argument("--summary", action="store_true", help="Omit detailed patches from each result")
    args = cli.parse_args()
    try:
        data = plans(args.project, sc.read(args.candidates), args.expected, args.backend)
        if args.summary:
            for row in data["variants"]:
                if row["ok"]:
                    diff = row.pop("diff")
                    row["counts"] = {k: len(v) for k, v in diff.items()}
        print(json.dumps(data, ensure_ascii=True, separators=(",", ":"), allow_nan=False))
        return 0 if all(row["ok"] for row in data["variants"]) else 3
    except (ValueError, OSError, ImportError, TypeError, RuntimeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
