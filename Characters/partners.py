"""Explicit handoffs to local optional tools. No startup servers and no implicit permission."""

from __future__ import annotations
# Embeddable Python does not add the script directory to sys.path.
import sys as _sys
from pathlib import Path as _Path
if __name__ == "__main__":
    _sys.path.insert(0, str(_Path(__file__).resolve().parent))

import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import webbrowser

from model import HERE, require, read_model
from check import inspect_files
from derive import new_folder

CONFIG = HERE.parent / "characters.local.json"
WEB = "https://humanoit.dev"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PALETTES = {"tide", "ember", "frost"}


def config():
    if not CONFIG.is_file():
        return {}
    obj = json.loads(CONFIG.read_text("utf-8-sig"))
    require(obj.get("schema") == 1, "Unsupported local character settings")
    return obj


def verified(path, checksum):
    with path.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    require(
        actual == checksum, "The selected component changed. Review its new release before running it."
    )
    return path


def environment():
    allowed = (
        "WINDIR",
        "SYSTEMROOT",
        "TMP",
        "TEMP",
        "HOMEDRIVE",
        "HOMEPATH",
        "USERPROFILE",
        "LOCALAPPDATA",
        "APPDATA",
        "COMSPEC",
        "PATH",
        "SYSTEMDRIVE",
        "PROGRAMFILES",
        "PROGRAMDATA",
        "OS",
        "PATHEXT",
        "PROCESSOR_ARCHITECTURE",
        "NUMBER_OF_PROCESSORS",
    )
    env = {k: os.environ[k] for k in allowed if k in os.environ}
    env["PYTHONUTF8"] = "1"
    return env


def blender_exe():
    explicit = config().get("blender", "") or os.environ.get("MAYAK_BLENDER", "")
    if not explicit:
        prefs = HERE.parent / "mayak.local.json"
        if prefs.is_file():
            explicit = json.loads(prefs.read_text("utf-8-sig")).get("MAYAK_BLENDER", "")
    if explicit:
        item = Path(explicit)
        if not item.is_absolute():
            item = (HERE.parent / item).resolve()
        if item.is_file() and item.name.lower() in ("blender.exe", "blender"):
            return item
        return None
    folder = Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Blender Foundation"
    return next((p for p in sorted(folder.glob("Blender */blender.exe"), reverse=True)
                 if p.is_file()), None)


def blender_parts():
    options = config()
    loc = Path(options.get("mpfb", ""))
    editor = blender_exe()
    require(
        editor is not None
        and editor.is_absolute()
        and editor.is_file()
        and loc.is_absolute()
        and (loc / "Profile/extensions/user_default/mpfb/blender_manifest.toml").is_file(),
        "Configure a Blender and MPFB profile first. See Characters/Guide.html.",
    )
    env = environment()
    for k, d in (
        ("CONFIG", "config"),
        ("EXTENSIONS", "extensions"),
        ("SCRIPTS", "scripts"),
        ("DATAFILES", "datafiles"),
    ):
        env["BLENDER_USER_" + k] = str(loc / "Profile" / d)
    return editor, loc, env


def build(palette="tide", folder=None):
    require(palette in PALETTES, "Unknown Warden palette")
    blender, loc, env = blender_parts()
    folder = Path(folder) if folder else new_folder("Warden-" + palette)
    require(folder.is_dir() and not any(folder.iterdir()), "Expected a new project folder")
    start = time.perf_counter()
    cmd = [
        blender,
        "--background",
        "--factory-startup",
        "--offline-mode",
        "--disable-autoexec",
        "--python-exit-code",
        "37",
        "--python",
        HERE / "Blender/mpfb_session.py",
        "--",
        "build",
        loc / "Warden",
        folder,
        palette,
    ]
    p = subprocess.run(
        cmd, cwd=HERE, env=env, creationflags=NO_WINDOW, capture_output=True, timeout=240
    )
    if p.returncode:
        log = folder / "blender.log"
        log.write_bytes(p.stdout + b"\n" + p.stderr)
        raise RuntimeError("Blender could not build the template. Local log: " + str(log))
    model = folder / "Warden.glb"
    info = inspect_files([model])["models"][0]
    require(
        info["readable"] and info["compat"]["available"] and info["compat"]["count"] == 52,
        "Generation failed verification",
    )
    return {
        "path": str(model),
        "blend": str(folder / "Warden.blend"),
        "info": info,
        "build_seconds": round(time.perf_counter() - start, 3),
        "palette": palette,
    }


def editor():
    blender, loc, env = blender_parts()
    cmd = [
        blender,
        "--factory-startup",
        "--offline-mode",
        "--disable-autoexec",
        "--python",
        HERE / "Blender/mpfb_session.py",
        "--",
        "editor",
        loc / "Warden",
    ]
    p = subprocess.Popen(
        cmd,
        cwd=HERE,
        env=env,
        creationflags=NO_WINDOW,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return {"pid": p.pid, "started": True}


def full_validation(path):
    opts = config()
    node = Path(opts.get("node", ""))
    lib = Path(opts.get("validator", ""))
    require(
        node.is_absolute() and node.is_file() and lib.is_absolute() and (lib / "index.js").is_file(),
        "Install the optional Khronos validator",
    )
    path = read_model(path)[0]
    cmd = [node, HERE / "validator.cjs", lib, path]
    p = subprocess.run(
        cmd, env=environment(), cwd=HERE, creationflags=NO_WINDOW, capture_output=True, timeout=150
    )
    if p.returncode:
        raise RuntimeError(p.stderr.decode("utf-8", errors="replace")[:270])
    return json.loads(p.stdout)[0]


def install():
    opts = config()
    h = opts.get("humanoit", {})
    node = Path(opts.get("node", ""))
    home = Path(h.get("home", ""))
    release = h.get("release", "")
    require(
        node.is_absolute() and node.is_file() and home.is_absolute() and re.fullmatch(r"[0-9a-f]{16}", release),
        "Humanoit is not configured",
    )
    local = home / "Companion" / release
    require(local.is_dir() and local.resolve() == local, "Check the Humanoit installation folder")
    verified(local / "install.mjs", h["installer"])
    verified(local / "mcp/server.mjs", h["mcp"])
    env = environment()
    env["HUMANOIT_HOME"] = str(home)
    return node, local, env


def status():
    """Query only public loopback status. No session, authorization or profile."""
    client = http.client.HTTPConnection("127.0.0.1", 5868, timeout=0.28)
    try:
        client.request("GET", "/v1/status?feature=mcp", headers={"Origin": WEB})
        response = client.getresponse()
        data = json.loads(response.read(4096))
        return (
            response.status == 200
            and isinstance(data, dict)
            and data.get("protocol") == 1
            and "service" in data
        )
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        client.close()


def connector(launch=False):
    """Run only in a visible user-owned console. Ctrl+C stops this process's child."""
    node, local, env = install()
    if status():
        print("Humanoit Companion is already running.")
        if launch:
            webbrowser.open(WEB + "/")
        return 0
    p = subprocess.Popen([node, local / "install.mjs"], cwd=local, env=env)
    try:
        since = time.monotonic()
        while p.poll() is None and time.monotonic() - since < 70:
            if status():
                if launch:
                    webbrowser.open(WEB + "/")
                print("Connect in the editor when ready. Ctrl+C stops this Companion.", flush=True)
                return p.wait()
            try:
                p.wait(timeout=0.4)
            except subprocess.TimeoutExpired:
                pass
        if p.poll() is None:
            raise RuntimeError("No response from Companion within 70 seconds")
        return p.returncode
    except KeyboardInterrupt:
        return 0
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait(10)


def launch_companion():
    install()
    if status():
        webbrowser.open(WEB + "/")
        return {"existing": True}
    python = Path(sys.executable)
    if python.stem.lower() == "pythonw":
        python = python.with_name("python.exe")
    cmd = [python, "-B", "-X", "utf8", HERE / "partners.py", "companion-open"]
    p = subprocess.Popen(cmd, cwd=HERE, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    return {"started": True, "pid": p.pid}


def official_mcp():
    node, local, env = install()
    return subprocess.call([node, local / "mcp/server.mjs", WEB], cwd=local, env=env)


def capabilities():
    opts = config()
    try:
        install()
        present = True
    except (OSError, ValueError, KeyError):
        present = False
    try:
        blender_parts()
        addon = True
    except (OSError, ValueError, KeyError):
        addon = False
    return {
        "humanoit": present,
        "companion": opts.get("humanoit", {}).get("version", "") if present else "",
        "mpfb": addon,
        "blender": blender_exe() is not None,
        "khronos": (Path(opts.get("validator", "")).is_absolute()
                    and (Path(opts["validator"]) / "index.js").is_file()
                    and Path(opts.get("node", "")).is_absolute() and Path(opts["node"]).is_file()),
    }


def engine_take(src, engine, clip="", folder=None):
    """A self-contained FBX take, plus a lossless GLB and its source attribution."""
    from derive import export_copy, read_checked, write_new

    require(engine in ("unity", "unreal"), "Choose Unity or Unreal")
    tags = {"unity": "mixamo", "unreal": "ue5"}
    desired = tags[engine]
    doc, blob, info = read_checked(src)
    require(info["compat"]["available"], "Choose a verified game rig")
    names = [c["name"] for c in info["clips"]]
    require(
        not clip
        or (clip == "*" and names and len(names) <= 64 and len(set(names)) == len(names))
        or (len(clip) < 180 and names.count(clip) == 1 and clip not in ("-", "*")),
        "Select a single clip present in the GLB",
    )
    folder = Path(folder) if folder else new_folder(engine + "-FBX")
    require(folder.is_dir() and not any(folder.iterdir()), "Use a new output folder")
    if info["compat"]["profile"] == desired:
        path = folder / ("Character-" + desired + ".glb")
        write_new(path, doc, blob)
    else:
        path = Path(export_copy(src, desired, folder=folder)["path"])
    output = folder / ("Mayak_" + engine.title() + ".fbx")
    editor, env = blender_exe(), environment()
    require(editor is not None, "Set MAYAK_BLENDER to your Blender executable for FBX export")
    cmd = [
        editor,
        "--background",
        "--factory-startup",
        "--offline-mode",
        "--disable-autoexec",
        "--python-exit-code",
        "37",
        "--python",
        HERE / "Blender/export_fbx.py",
        "--",
        path,
        output,
        engine,
        clip or "-",
    ]
    proc = subprocess.run(
        cmd, cwd=folder, capture_output=True, creationflags=NO_WINDOW, env=env, timeout=420
    )
    report = output.with_suffix(".json")
    if proc.returncode or not output.is_file() or not report.is_file():
        (folder / "blender.log").write_bytes(proc.stdout + b"\n" + proc.stderr)
        if output.is_file():
            output.rename(folder / "Unverified.fbx.partial")
        raise RuntimeError("FBX conversion incomplete. See " + str(folder / "blender.log"))
    record = json.loads(report.read_text("utf-8"))
    record["copyright"] = info.get("copyright", "")
    record["original"] = Path(src).name
    record["scope"] = (
        "Verified in Blender. Review avatar mapping, materials, root motion and hand contacts in the destination editor."
    )
    if clip.startswith("Mayak_") or (clip == "*" and any(k.startswith("Mayak_") for k in names)):
        record["motion_source"] = "Quaternius Universal Animation Library / CC0 1.0"
    report.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"path": str(output), "source": str(path), "report": record}


if __name__ == "__main__":
    mode = sys.argv[-1]
    if mode == "mcp":
        raise SystemExit(official_mcp())
    if mode in ("companion-open", "companion"):
        raise SystemExit(connector(mode == "companion-open"))
    raise SystemExit("Choose companion, companion-open or mcp")
