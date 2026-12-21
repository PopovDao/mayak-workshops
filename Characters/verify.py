"""A non-destructive local check. No project opens, browser pairing or external requests."""

from __future__ import annotations
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "Variants"))
import grid
import plans
import workshop as kit
from check import inspect_files
import partners


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify(manifest=True):
    start = time.monotonic()
    data = {"passed": False, "warnings": []}
    p = ROOT / "CONTENTS.sha256"
    if manifest and (ROOT / "Mayak.exe").is_file():
        require(p.is_file(), "Missing CONTENTS.sha256 in portable release")
    if manifest and p.is_file():
        sys.path.insert(0, str(ROOT / "Verification"))
        from check_archive import records, REQUIRED
        installed = records(p.read_bytes())
        require(REQUIRED <= installed.keys(), "Incomplete distribution manifest")
        differing = []
        for name, expected in installed.items():
            path = ROOT / name
            if path.resolve() != path or not path.is_file() or digest(path) != expected:
                differing.append(name)
        require(not differing, "Changed or missing files: " + ", ".join(differing[:8]))
        data["files_checked"] = len(installed)
    else:
        data["files_checked"] = 0
    caps = kit.catalog()
    data["optional"] = caps["capabilities"]
    data["catalog_entries"] = len(caps["items"])
    assets = [HERE / "Library" / p for p in ["Warden.glb", "Warden-Motion.glb"]]
    actual = inspect_files(assets)
    standard = inspect_files(assets, "python")
    require(standard["models"] == actual["models"], "Geometry checks differ")
    hero = actual["models"][1]
    require(
        hero["readable"] and hero["compat"]["count"] == 52 and len(hero["clips"]) == 12,
        "Animated example failed",
    )
    data["character"] = {
        "engine": actual["backend"],
        "clips": len(hero["clips"]),
        "triangles": hero["triangles"],
    }
    if actual["fallback"]:
        data["warnings"].append("Geometry uses Python")
    if caps["capabilities"]["khronos"]:
        quality = partners.full_validation(assets[1])
        require(quality["errors"] == 0, "GLB validator found errors")
        data["khronos"] = {k: quality[k] for k in ("errors", "warnings")}
    sample = HERE / "Example"
    package = read(sample / "Package.json")
    data["examples"] = {}
    for key, entry in package["targets"].items():
        require(digest(sample / entry["primary"]) == entry["sha256"], "Unexpected " + key + " example")
        data["examples"][key] = entry["clips"]
    scene = read(ROOT / "Variants/Tests/Samples/gates.json")
    candidates = read(ROOT / "Variants/Gates.json")
    group = plans.plan_many(scene, "godot3d", candidates)
    ref = plans.plan_many(scene, "godot3d", candidates, "reference")
    require(group["variants"] == ref["variants"], "Batch plans differ from the original")
    points = grid.preview(scene, "godot3d")
    baseline = grid.preview(scene, "godot3d", backend="python")
    require(
        points["rows"] == baseline["rows"] and points["counts"]["clear"] > 0, "Point suggestions differ"
    )
    data["layout"] = {
        "engine": group["backend"],
        "variants": len(candidates),
        "spots": len(points["rows"]),
    }
    if group["fallback"]:
        data["warnings"].append("Layout uses Python")
    if caps["capabilities"]["humanoit"]:
        partners.install()  # checks paths and checksums only
    data["passed"] = True
    data["seconds"] = round(time.monotonic() - start, 3)
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json", action="store_true")
    p.add_argument(
        "--functional-only", action="store_true", help="Do not verify installed file checksums"
    )
    a = p.parse_args()
    try:
        report = verify(not a.functional_only)
    except Exception as exc:
        report = {"passed": False, "error": str(exc)}
    if a.json:
        print(json.dumps(report, ensure_ascii=True))
    elif report["passed"]:
        c = report["character"]
        q = report["layout"]
        print(f"Mayak OK   {report['seconds']} s")
        print(f"{report['files_checked']} distribution hashes checked" if report["files_checked"] else "Functional checks only")
        print(f"{c['triangles']} triangles, {c['clips']} clips, {c['engine']}")
        print(f"{q['variants']} layouts, {q['spots']} start positions, {q['engine']}")
        print("Sample packages verified:", ", ".join(report["examples"]))
        for problem in report["warnings"]:
            print("Warning:", problem)
    else:
        print("Check failed:", report["error"])
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
