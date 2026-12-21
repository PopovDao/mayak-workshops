"""Build a portable Windows archive from the published source manifest.

Run with Python 3.12+ on Windows. Downloads only on explicit --fetch.
All inputs are pinned. No local project, config, Git metadata or build log is copied.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.3.0"
STEM = f"Mayak-Workshops-{VERSION}-windows-x64"
FOLDER = "Mayak-Workshops"
GODOT = "Godot_v4.7.2-stable_win64"
GODOT_RELEASE = "https://github.com/godotengine/godot-builds/releases/download/4.7.2-stable/"
FILES = {
    "godot-windows.zip": (
        GODOT_RELEASE + GODOT + ".exe.zip",
        "731980f9608d61333e5baf54a2ef17210acc7a538446c0cb9969f002aca1e953",
    ),
    "python-embed.zip": (
        "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip",
        "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964",
    ),
    "export-templates.tpz": (
        GODOT_RELEASE + "Godot_v4.7.2-stable_export_templates.tpz",
        "f298490b8d44d934be425a5a65a51bf15f422428b229a06a6e11d9ffea248011",
    ),
}
TEMPLATE = "windows_release_x86_64.exe"
TEMPLATE_HASH = "d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562"
EXCLUDED = {"Projects", "Assets", "Reports", "Cache", "Builds", "Runtime", ".git",
            ".godot", "__pycache__", ".venv", ".env", "mayak.local.json", "dist"}


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def ensure(test, why):
    if not test:
        raise ValueError(why)


def get_file(cache, key, fetch):
    address, digest = FILES[key]
    path = cache / key
    if not path.exists() and fetch:
        print("Fetching", key, flush=True)
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as output:
            tmp = Path(output.name)
            try:
                with urllib.request.urlopen(address, timeout=180) as response:
                    ensure(response.url.startswith("https://"), "Unexpected redirect")
                    shutil.copyfileobj(response, output, length=1024 * 1024)
            except BaseException:
                output.close()
                tmp.unlink(missing_ok=True)
                raise
        try:
            ensure(sha(tmp) == digest, f"Downloaded checksum mismatch for {key}")
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    ensure(path.is_file(), f"Missing {key}. Supply the cache file or add --fetch.")
    ensure(sha(path) == digest, f"Input checksum mismatch for {key}")
    return path


def source_files(root):
    manifest = root / "Packaging/source-files.txt"
    names = manifest.read_text("utf8").splitlines()
    ensure(names == sorted(set(names)), "Sort the file manifest and remove duplicates")
    for name in names:
        parts = PurePosixPath(name).parts
        ensure(re.fullmatch(r"[.A-Za-z0-9_/-]+", name) and not name.startswith("/")
               and ".." not in parts and parts[0] not in EXCLUDED
               and not {".git", ".godot", "__pycache__", ".venv", "mayak.local.json", "characters.local.json", "Inbox", "Captures", "Results", "target"}.intersection(parts)
               and name == "/".join(parts), f"Invalid distribution path {name}")
        src = root / name
        ensure(src.is_file() and src.resolve() == root.resolve() / name,
               f"Missing or linked input {name}")
        ensure(src.suffix not in (".exe", ".dll", ".pyd", ".so", ".blend", ".pck", ".log", ".pyc", ".import", ".uid"),
               f"Invalid source type {name}")
        yield src, name


def stage_sources(destination):
    for src, name in source_files(ROOT):
        if name.startswith(".github/") or name in (".gitattributes", ".gitignore"):
            continue
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, path)


def place_runtime(app, cache, override, fetch):
    runtime = app / "Runtime"
    for directory in ("Python", "Templates", "Godot"):
        (runtime / directory).mkdir(parents=True, exist_ok=False)
    with ZipFile(get_file(cache, "godot-windows.zip", fetch)) as z:
        for suffix in (".exe", "_console.exe"):
            (runtime / "Godot" / (GODOT + suffix)).write_bytes(z.read(GODOT + suffix))
    with ZipFile(get_file(cache, "python-embed.zip", fetch)) as z:
        for item in z.infolist():
            ensure(re.fullmatch(r"[a-zA-Z0-9_+.-]+", item.filename) and item.filename not in {".", ".."},
                   "Unexpected path in embeddable Python")
            (runtime / "Python" / item.filename).write_bytes(z.read(item))
    # Isolated module path. Do not import user site packages or the working directory.
    (runtime / "Python/python314._pth").write_text(
        "python314.zip\n.\n..\\..\\studio\n", encoding="ascii", newline="\n")
    template = runtime / "Templates" / TEMPLATE
    if override:
        shutil.copyfile(override, template)
    else:
        with ZipFile(get_file(cache, "export-templates.tpz", fetch)) as archive:
            template.write_bytes(archive.read("templates/" + TEMPLATE))
    ensure(sha(template) == TEMPLATE_HASH, "Unexpected Godot export template")
    return runtime / "Godot" / (GODOT + "_console.exe"), template


def export_hub(app, scratch, editor, template):
    # Use a separate clean source directory to keep imports, filesystem caches and build paths out.
    work = scratch / "Hub"
    shutil.copytree(app / "Hub", work)
    cfg = work / "export_presets.cfg"
    cfg.write_text(cfg.read_text("utf8").replace(
        'custom_template/release=""', 'custom_template/release="' + template.as_posix() + '"'
    ), encoding="utf8", newline="\n")
    for step, args in [
        ("import", ["--editor", "--quit-after", "60", "--max-fps", "60"]),
        ("export", ["--export-release", "Windows Desktop", str(app / "Mayak.exe")]),
    ]:
        run = subprocess.run([str(editor), "--headless", "--path", str(work),
                              "--audio-driver", "Dummy", *args],
                             capture_output=True, timeout=360, cwd=work)
        log = (run.stdout + run.stderr).decode("utf8", errors="replace")
        failed = re.search(r"(?im)^\s*(?:ERROR|SCRIPT ERROR|FATAL|Parse Error)\s*:", log)
        if run.returncode or failed:
            raise RuntimeError(f"Godot {step} failed.\n{log[-3500:]}")
    for path in (app / "Mayak.exe", app / "Mayak.pck"):
        ensure(path.stat().st_size > 16384, "Empty application export")


def compile_extensions(app, scratch):
    # Build only from the clean staged source, with the committed Cargo.lock files.
    for group, build in [("Characters", "Tools/rebuild.py"), ("Variants", "rebuild.py")]:
        stage = scratch / ("test-" + group)
        subprocess.run([sys.executable, "-B", "-X", "utf8", app / group / build, stage],
                       check=True, cwd=app, timeout=1200)
        target = app / group / "bin"
        target.mkdir()
        shutil.copyfile(stage / "bin/_native.pyd", target / "_native.pyd")


def smoke_check(app, native):
    import json
    run = subprocess.run([app / "Runtime/Python/python.exe", "-B", "-X", "utf8",
                          app / "Characters/verify.py", "--functional-only", "--json"],
                          cwd=app, timeout=180, capture_output=True)
    ensure(run.returncode == 0, (run.stdout + run.stderr).decode("utf-8", "replace")[-1000:])
    result = json.loads(run.stdout)
    backend = "rust" if native else "python"
    ensure(result["passed"] and all(result[k]["engine"] == backend for k in ("character", "layout")),
           "Portable Python preflight failed")
    print("Portable checks passed using", backend, flush=True)


def set_manifest(app):
    # Record exactly what ships. Keep timestamps and workstation metadata out of the archive.
    entries = []
    for path in sorted(app.rglob("*")):
        if path.is_file():
            name = path.relative_to(app).as_posix()
            entries.append(f"{sha(path)}  {name}\n")
    (app / "CONTENTS.sha256").write_text("".join(entries), encoding="ascii", newline="\n")


def archive(app, target):
    with ZipFile(target, "x", compression=ZIP_DEFLATED, compresslevel=6) as output:
        for path in sorted(app.rglob("*")):
            if path.is_file():
                item = ZipInfo(FOLDER + "/" + path.relative_to(app).as_posix(), (2026, 1, 1, 0, 0, 0))
                item.create_system = 0
                item.external_attr = 0x20
                item.compress_type = ZIP_DEFLATED
                with path.open("rb") as source, output.open(item, "w") as dest:
                    shutil.copyfileobj(source, dest, length=1024 * 1024)


def main():
    parser = argparse.ArgumentParser(description="Create a clean, manifest-only Windows package.")
    parser.add_argument("--cache", type=Path, required=True, help="Directory with verified upstream ZIPs")
    parser.add_argument("--template", type=Path, help="Use an extracted matching Windows template")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--fetch", action="store_true", help="Download missing dependencies over HTTPS")
    parser.add_argument("--native", action="store_true", help="Build and test both Rust modules from source")
    args = parser.parse_args()
    ensure(os.name == "nt", "Run on Windows x64")
    cache = args.cache.resolve()
    out = args.out.resolve()
    ensure(out != ROOT, "Choose a separate output directory")
    cache.mkdir(exist_ok=True, parents=True)
    out.mkdir(exist_ok=True, parents=True)
    bundle = out / (STEM + ".zip")
    sums = out / "SHA256SUMS.txt"
    ensure(not bundle.exists() and not sums.exists(), "Use a fresh output directory")
    with tempfile.TemporaryDirectory(prefix="stage-", dir=out) as folder:
        base = Path(folder)
        app = base / FOLDER
        stage_sources(app)
        print("Checking pinned runtimes", flush=True)
        godot, template = place_runtime(app, cache, args.template, args.fetch)
        print("Exporting the desktop application", flush=True)
        export_hub(app, base, godot, template)
        if args.native:
            print("Building optional Rust modules", flush=True)
            compile_extensions(app, base)
        smoke_check(app, args.native)
        set_manifest(app)
        print("Compressing the portable folder", flush=True)
        temporary = base / bundle.name
        archive(app, temporary)
        with ZipFile(temporary) as z:
            ensure(z.testzip() is None, "CRC mismatch in output")
        digest = sha(temporary)
        temporary.rename(bundle)
        sums.write_text(f"{digest}  {bundle.name}\n", encoding="ascii", newline="\n")
        print(bundle.name, bundle.stat().st_size, digest, flush=True)


if __name__ == "__main__":
    main()
