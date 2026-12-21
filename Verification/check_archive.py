"""Check a portable ZIP without running or extracting anything inside it."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re
import stat
from zipfile import ZipFile

ROOT = "Mayak-Workshops/"
LIMIT = 2 * 1024**3
REQUIRED = {"Mayak.exe", "Mayak.pck", "README.md", "Guide.html", "studio.cmd", "studio/tool.py",
            "open-characters.cmd", "characters.cmd", "verify-workshops.cmd", "variants.cmd",
            "Characters/Library/Warden-Motion.glb", "Characters/Library/Warden.glb",
            "Characters/Library/Warden-ember.glb", "Characters/Guide.html", "Characters/verify.py",
            "Characters/workshop.py", "Characters/server.py", "Variants/grid.py", "Variants/plans.py",
            "Runtime/Python/python.exe", "Runtime/Templates/windows_release_x86_64.exe"}
EXCLUDE = {"projects", "reports", "assets", "cache", "builds", "local", ".git", ".godot",
           "__pycache__", ".venv", "mayak.local.json", "characters.local.json", ".env", "inbox", "captures", "results", "target"}


def ensure(test, message):
    if not test:
        raise ValueError(message)


def safe(name):
    path = PurePosixPath(name)
    ensure(re.fullmatch(r"[A-Za-z0-9_+./-]+", name) and not name.startswith("/")
           and ".." not in path.parts and "/".join(path.parts) == name
           and all(p and not p.endswith(".") for p in path.parts), "Invalid archive path")
    blocked=EXCLUDE.intersection(part.lower() for part in path.parts)
    if path.parts[:4] == ("Templates","unity","Assets","Mayak") and path.suffix == ".cs":
        blocked.discard("assets")
    ensure(not blocked,
           "A workstation directory was found in the bundle")
    ensure(not name.lower().endswith((".log",".key",".pem",".pfx",".kdbx",".bak",".url",".lnk")),
           "Unexpected file type")
    return name


def records(raw):
    rows = {}
    for line in raw.decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        ensure(match, "Invalid checksum record")
        key = safe(match[2])
        ensure(key not in rows, "Duplicate checksum record")
        rows[key] = match[1]
    return rows


def check(bundle, sums):
    expected = records(sums.read_bytes()).get(bundle.name)
    with bundle.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    ensure(expected and expected == actual, "Archive digest mismatch")
    with ZipFile(bundle) as z:
        files = {}
        total = 0
        seen = set()
        for info in z.infolist():
            total += info.file_size
            ensure(total <= LIMIT and len(files) < 4096, "Unexpected archive size")
            ensure(info.filename.startswith(ROOT) and not info.is_dir()
                   and not stat.S_ISLNK(info.external_attr >> 16), "Invalid archive member")
            name = safe(info.filename[len(ROOT):])
            ensure(name.casefold() not in seen, "Duplicate archive name")
            seen.add(name.casefold())
            files[name] = info
        ensure(REQUIRED <= files.keys(), "Missing desktop files")
        ensure("CONTENTS.sha256" in files, "Missing contents manifest")
        manifest = files.pop("CONTENTS.sha256")
        ensure(manifest.file_size < 2**20, "Unexpected manifest size")
        rows = records(z.read(manifest))
        ensure(rows.keys() == files.keys(), "Archive contents differ from the manifest")
        for name, info in files.items():
            with z.open(info) as f:
                digest = hashlib.file_digest(f,"sha256").hexdigest()
            ensure(rows[name] == digest, f"Digest mismatch for {name}")
        print(f"PASS {len(files)} files and outer SHA-256 {actual}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("sums", type=Path)
    args = parser.parse_args()
    check(args.archive, args.sums)
