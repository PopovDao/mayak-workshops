"""Compare independent copies with and without the native module on Windows.
Run from a trusted, freshly extracted Mayak release after studio.cmd seed.
Use the embedded interpreter for the same Python version on both sides.
No editor, GPU or drawing time is included. The original project is read only.
"""

import argparse
import base64
import datetime
import hashlib
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stats(arr):
    return {
        "median_ms": round(statistics.median(arr), 4),
        "p95_ms": round(sorted(arr)[math.ceil(0.95 * len(arr)) - 1], 4),
        "samples_ms": arr,
    }


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument(
        "--workshops", type=Path, default=Path(__file__).resolve().parents[2]
    )
    arg.add_argument("--out", type=Path, required=True)
    arg.add_argument("--repeat", type=int, default=21)
    opt = arg.parse_args()
    if opt.out.exists() or not (3 <= opt.repeat <= 80) or not opt.out.parent.is_dir():
        arg.error("Supply a fresh file with an existing parent and 3–80 repetitions")
    root = opt.workshops.resolve()
    if os.name != "nt":
        arg.error("This particular experiment uses the Windows launchers")
    sys.path.insert(0, str(root / "Variants/Tests"))
    sys.path.insert(0, str(root / "Variants"))
    import grid
    from fixtures import grow, pj, sc, spawns

    _, meta, doc = pj.load("Atrium")
    if len(doc["items"]) != 73 or meta["target"] != "godot3d":
        raise ValueError("Use the original 73-item Atrium template")
    common = [p.relative_to(root) for p in (root / "studio").glob("*.py")]
    common += [
        Path(p)
        for p in (
            "Variants/plans.py",
            "Variants/grid.py",
            "variants.cmd",
            "Projects/Atrium/mayak.json",
        )
    ]
    native = Path("Variants/bin/_native.pyd")
    installer = Path(sys.executable)
    env = os.environ.copy()
    env["PATH"] = str(installer.parent) + os.pathsep + env.get("PATH", "")
    result = {
        "date": datetime.datetime.now(datetime.UTC).isoformat(),
        "python": platform.python_version(),
        "clock": "wall to decoded JSON, ms",
        "runs": opt.repeat,
        "native_sha256": digest(root / native),
        "source": sc.digest(doc),
        "jobs": {},
        "method": "Unchanged code, independent copies, Python fallback without native module vs native. Order alternates with one warmup pair excluded. Grid uses the same API and flags as the UI with default test bounds, no drawing or parent UI overhead. Plan includes cmd.exe and report decoding. The 500-item case expands the template synthetically. Values paired by iteration. P95 nearest rank.",
    }
    with tempfile.TemporaryDirectory(prefix="mayak-requests-") as tmp:
        roots = {k: Path(tmp) / k for k in ["python", "rust"]}
        for name, folder in roots.items():
            for rel in common + ([native] if name == "rust" else []):
                path = folder / rel
                path.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(root / rel, path)
                assert digest(path) == digest(root / rel)
        for n in [73, 500]:
            scene = grow(doc, n)
            expected = sc.digest(scene)
            test = {
                "action": "spawn-grid",
                "name": "Atrium",
                "ops": [],
                "expected": expected,
                "view": grid.view_bounds(scene),
                "snap": True,
            }
            token = base64.b64encode(
                json.dumps(test, separators=(",", ":")).encode()
            ).decode()
            for folder in roots.values():
                (folder / "Projects/Atrium/scene.json").write_text(
                    json.dumps(scene), encoding="utf-8"
                )
                (folder / "positions.json").write_text(
                    json.dumps(spawns(scene, 128)), encoding="utf-8"
                )
            for op in ["grid", "plan"]:
                times = {k: [] for k in roots}
                inner = {k: [] for k in roots}
                accepted = None
                for i in range(-1, opt.repeat):
                    for k in list(roots) if i % 2 == 0 else list(reversed(roots)):
                        folder = roots[k]
                        args = (
                            [
                                installer,
                                "-B",
                                "-X",
                                "utf8",
                                folder / "Variants/grid.py",
                                "--api",
                                token,
                            ]
                            if op == "grid"
                            else [
                                os.environ["COMSPEC"],
                                "/d",
                                "/v:off",
                                "/c",
                                "variants.cmd",
                                "Atrium",
                                "positions.json",
                            ]
                        )
                        before = time.perf_counter_ns()
                        r = subprocess.run(
                            args,
                            cwd=folder,
                            env=env,
                            check=False,
                            stdin=subprocess.DEVNULL,
                            timeout=35,
                            capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW,
                        )
                        if r.returncode:
                            raise RuntimeError(
                                (r.stdout + r.stderr).decode("utf-8", "replace")[-380:]
                            )
                        reply = json.loads(r.stdout.decode("utf-8-sig"))
                        elapsed = round((time.perf_counter_ns() - before) / 1e6, 4)
                        payload = reply["data"] if op == "grid" else reply
                        assert (
                            payload.pop("backend") == k
                            and payload["base_hash"] == expected
                        )
                        payload.pop("fallback", None)
                        internal = payload.pop("elapsed_ms", None)
                        if accepted is None:
                            accepted = payload
                        if accepted != payload:
                            raise ValueError("Inconsistent grid or plan")
                        if i >= 0:
                            times[k].append(elapsed)
                            if internal is not None:
                                inner[k].append(internal)
                label = f"{op}-{n}"
                rows = accepted["rows"] if op == "grid" else accepted["variants"]
                assert len(rows) > 0 and (op != "plan" or len(rows) == 128)
                if op == "plan":
                    assert all(row["ok"] for row in rows)
                evidence = {
                    "same_results": True,
                    "items": n,
                    "candidates": len(rows),
                    "source": expected,
                    "wall": {k: stats(t) for k, t in times.items()},
                    "rust_faster": sum(
                        a > b for a, b in zip(times["python"], times["rust"])
                    ),
                    "times_faster": round(
                        statistics.median(times["python"])
                        / statistics.median(times["rust"]),
                        3,
                    ),
                }
                if op == "grid":
                    evidence["inside"] = {k: stats(t) for k, t in inner.items()}
                result["jobs"][label] = evidence
                print(
                    label,
                    len(rows),
                    evidence["wall"]["python"]["median_ms"],
                    evidence["wall"]["rust"]["median_ms"],
                    evidence["times_faster"],
                    evidence["rust_faster"],
                    flush=True,
                )
    assert sc.digest(pj.load("Atrium")[2]) == result["source"]
    with opt.out.open("x", encoding="utf8") as f:
        json.dump(result, f, indent=2)


if __name__ == "__main__":
    main()
