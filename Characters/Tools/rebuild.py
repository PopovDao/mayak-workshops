"""Rebuild an optional CPython-compatible module into an unused staging folder.

    python -B Characters/Tools/rebuild.py NEW_FOLDER
The script never replaces a running scanner. Review the staged module before activating.
"""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import json
import time

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"


def run(cmd, folder, env):
    subprocess.run(cmd, cwd=folder, env=env, check=True)


def rebuild(target):
    startup = time.monotonic()
    cargo = shutil.which("cargo")
    if not cargo:
        raise SystemExit("Install the Rust stable toolchain and C/C++ build tools first")
    destination = target.resolve()
    destination.mkdir(parents=True)
    env = dict(os.environ)
    env["PYO3_PYTHON"] = sys.executable
    env["CARGO_TARGET_DIR"] = str(destination / "build")
    flags = [
        "--remap-path-prefix=" + str(Path.home()) + "=/host",
        "--remap-path-prefix=" + str(ROOT) + "=/module",
    ]
    flags += ["--remap-path-prefix=" + str(ROOT.parent.parent) + "=/source", "--remap-path-prefix=" + str(destination) + "=/out"]
    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(flags)
    for args in [
        ["fmt", "--check"],
        ["clippy", "--locked", "--all-targets", "--", "-D", "warnings"],
        ["test", "--locked"],
        ["build", "--locked", "--release"],
    ]:
        run([cargo, *args], NATIVE, env)
    lib = (
        "kernel_rs.dll"
        if os.name == "nt"
        else ("libkernel_rs.dylib" if sys.platform == "darwin" else "libkernel_rs.so")
    )
    out = destination / "bin" / ("_native.pyd" if os.name == "nt" else "_native.so")
    out.parent.mkdir()
    shutil.copy2(destination / "build/release" / lib, out)
    with tempfile.TemporaryDirectory(prefix="mayak-test-") as td:
        check = Path(td)
        for name in ["Tests", "Library"]:
            shutil.copytree(
                ROOT / name, check / name, ignore=shutil.ignore_patterns("__pycache__", "*.blend")
            )
        for name in ["*.py", "*.json"]:
            for p in ROOT.glob(name):
                shutil.copy2(p, check / p.name)
        shutil.copytree(destination / "bin", check / "bin")
        run([sys.executable, "-B", "-X", "utf8", check / "Tests/test_files.py"], check, env)
        run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                check / "Tests/benchmark.py",
                "--runs",
                "7",
                "--out",
                destination / "benchmark.json",
                check / "Library/Warden-Motion.glb",
            ],
            check,
            env,
        )
    elapsed = time.monotonic() - startup
    result = {
        "module": out.name,
        "digest": hashlib.sha256(out.read_bytes()).hexdigest(),
        "seconds": round(elapsed, 3),
        "tests": True,
        "installed": False,
    }
    (destination / "build.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Verified staged file", out)
    print("Close the app first and retain a backup of the current module before replacing it.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    rebuild(parser.parse_args().destination)
