"""Build a release module in a new directory and verify it against the included sample scenes.

No installed binary or live project will be changed.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
NATIVE = ROOT / "native"


def run(command, cwd, env):
    subprocess.run(command, cwd=cwd, env=env, check=True)


def build(target):
    start = time.monotonic()
    cargo = shutil.which("cargo")
    if not cargo:
        raise SystemExit("Rust stable and the platform linker must be installed.")
    target = target.resolve()
    target.mkdir(parents=True)
    env = dict(os.environ, PYO3_PYTHON=sys.executable, CARGO_TARGET_DIR=str(target / "build"))
    flags = [
        "--remap-path-prefix=" + str(p) + "=" + v
        for p, v in [(Path.home(), "/host"), (ROOT, "/module"), (target, "/output")]
    ]
    flags += ["--remap-path-prefix=" + str(ROOT.parent.parent) + "=/source"]
    env["CARGO_ENCODED_RUSTFLAGS"] = chr(31).join(flags)
    for args in [
        ["fmt", "--check"],
        ["clippy", "--locked", "--all-targets", "--", "-D", "warnings"],
        ["test", "--locked"],
        ["build", "--locked", "--release"],
    ]:
        run([cargo, *args], NATIVE, env)
    source = (
        "score_rs.dll"
        if os.name == "nt"
        else ("libscore_rs.dylib" if sys.platform == "darwin" else "libscore_rs.so")
    )
    module = target / "bin" / ("_native.pyd" if os.name == "nt" else "_native.so")
    module.parent.mkdir()
    shutil.copy2(target / "build/release" / source, module)
    with tempfile.TemporaryDirectory(prefix="mayak-layout-") as td:
        sandbox = Path(td) / "Workshops"
        var = sandbox / "Variants"
        var.mkdir(parents=True)
        for source in ["studio", "Examples"]:
            shutil.copytree(
                ROOT.parent / source, sandbox / source, ignore=shutil.ignore_patterns("__pycache__")
            )
        for src in ROOT.glob("*.py"):
            shutil.copy2(src, var / src.name)
        shutil.copytree(ROOT / "Tests", var / "Tests", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(target / "bin", var / "bin")
        samples = ROOT / "Tests/Samples"
        for name, scene_path in [
            ("Ink", "scene.json"),
            ("Atrium", "scene.json"),
            ("AtriumUnity", "Assets/Mayak/scene.json"),
            ("AtriumUnreal", "Content/MayakSource/scene.json"),
        ]:
            project = sandbox / "Projects" / name
            (project / scene_path).parent.mkdir(parents=True)
            shutil.copy2(samples / (name + ".json"), project / "mayak.json")
            shutil.copy2(
                samples / ("side.json" if name == "Ink" else "gates.json"), project / scene_path
            )
        run([sys.executable, "-B", "-X", "utf8", var / "Tests/test_plans.py"], sandbox, env)
        run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                var / "Tests/benchmark.py",
                target / "benchmark.json",
                "--repeat",
                "3",
                "--classic",
                "1",
                "--cli",
                "0",
            ],
            sandbox,
            env,
        )
    receipt = {
        "seconds": round(time.monotonic() - start, 3),
        "tests": True,
        "installed": False,
        "digest": hashlib.sha256(module.read_bytes()).hexdigest(),
    }
    (target / "build.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("Verified staging module", module)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    build(parser.parse_args().target)
