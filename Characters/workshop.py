"""One local API used by Godot, the command line, and an additive MCP adapter."""

from __future__ import annotations
# Embeddable Python does not add the script directory to sys.path.
import sys as _sys
from pathlib import Path as _Path
if __name__ == "__main__":
    _sys.path.insert(0, str(_Path(__file__).resolve().parent))

import argparse
import base64
import hashlib
import json
import time
from pathlib import Path

from check import NATIVE, inspect_files
from derive import LIBRARY, RESULTS, export_copy, new_folder
from looks import variant
from model import HERE, profiles
import partners

INBOX = HERE / "Inbox"
ROOT = HERE.parent
TITLES = {name: name for name in ("Idle","Walk","Jog","Cast","Channel","Attack","Interact","Sprint","Hit","Dash","Block","Combo")}
FAMILIES = {"mixamo": "Mixamo", "godot": "Godot", "ue5": "UE5"}


def files():
    """Limits for auto-discovery are independent of the explicit file picker."""
    seen = set()
    records = []

    def add(path, label, note, group):
        if not path.is_file() or path.is_symlink() or path.suffix.lower() != ".glb":
            return
        real = path.resolve()
        if real != path.absolute() or real in seen:
            return
        seen.add(real)
        stable = group + "/" + (path.name if group != "result" else path.parent.name + "/" + path.name)
        code = hashlib.sha256(stable.encode()).hexdigest()[:16]
        records.append({"id": code, "path": str(real), "title": label, "note": note, "group": group})

    add(LIBRARY / "Warden-Motion.glb", "Warden", "12 animations", "preset")
    add(LIBRARY / "Warden.glb", "Base mesh", "52 joints, no clips", "preset")
    add(LIBRARY / "Warden-ember.glb", "Ember", "Alternate finish", "sample")
    if INBOX.is_dir():
        for path in sorted(INBOX.glob("*.glb"))[:80]:
            add(path, path.stem, "Inbox", "inbox")
    if RESULTS.is_dir():
        for path in sorted(RESULTS.glob("*/*.glb"), key=lambda p: p.stat().st_mtime, reverse=True)[:80]:
            add(path, path.stem, path.parent.name[:15], "result")
    return records


def get_item(code):
    for item in files():
        if item["id"] == code:
            return Path(item["path"])
    raise ValueError("Unknown character ID. Refresh the catalog first.")


def catalog():
    return {
        "items": files(),
        "capabilities": partners.capabilities(),
        "motions": TITLES,
        "profiles": FAMILIES,
        "results": str(RESULTS),
        "inbox": str(INBOX),
        "native": NATIVE.is_file(),
        "guide": str(HERE / "Guide.html"),
    }


def file_version(path, stamp=None):
    if stamp is None:
        stamp = path.stat()
    return str(path) + f"|{stamp.st_mtime_ns}|{stamp.st_size}|{stamp.st_ino}"


def detail(path, backend="auto"):
    path = Path(path).resolve(strict=True)
    stamp = path.stat()
    start = time.perf_counter()
    data = inspect_files([path], backend)
    info = data["models"][0]
    token = file_version(path, stamp)
    if token != file_version(path):
        raise ValueError("The model changed during inspection. Reopen the file.")
    signature = token if stamp.st_size <= 64 * 1024**2 else ""
    return {
        "path": str(path),
        "info": info,
        "backend": data["backend"],
        "fallback": data["fallback"],
        "signature": signature,
        "version": token,
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 3),
    }


def core(request):
    op = request["action"]
    if op == "catalog":
        return catalog()
    if op == "start":
        data = catalog()
        if data["items"]:
            start = detail(data["items"][0]["path"])
            data.update(start)
        return data
    if op == "inspect":
        return detail(request["path"], request.get("backend", "auto"))
    if op == "inspect_many":
        return inspect_files(request["paths"], request.get("backend", "auto"))
    if op in {"validate", "package", "export"} and request.get("version"):
        actual = file_version(Path(request["path"]).resolve(strict=True))
        if actual != request["version"]:
            raise ValueError("The file changed on disk. Reopen it before saving.")
    if op == "validate":
        path = Path(request["path"])
        report = partners.full_validation(path)
        folder = new_folder("Review-" + path.stem)
        file = folder / "Validation.json"
        with file.open("x", encoding="utf8") as f:
            json.dump(
                {"file": path.name, "validator": report, "checks": detail(path)["info"]},
                f,
                ensure_ascii=False,
                indent=2,
            )
        return {"report": report, "file": str(file)}
    if op == "package":
        import delivery

        return delivery.output(
            request["path"], request.get("engine", "all"), clip=request.get("clip", "*")
        )
    if op == "export":
        clips = list(request.get("clips", []))
        if clips == ["all"]:
            clips = list(TITLES)
        result = export_copy(request["path"], request.get("target", ""), clips)
    elif op == "look":
        result = variant(request["palette"], request.get("animated", True))
    elif op == "create":
        result = partners.build(request.get("palette", "tide"))
    elif op == "blender":
        return partners.editor()
    elif op == "humanoit":
        return partners.launch_companion()
    elif op == "open_folder":
        options = {"results": RESULTS, "inbox": INBOX, "source": LIBRARY, "shots": HERE / "Captures"}
        folder = options[request["which"]]
        folder.mkdir(parents=True, exist_ok=True)
        return {"folder": str(folder)}
    else:
        raise ValueError("Unknown character action")
    result.update(detail(result["path"]))
    result["items"] = files()
    return result


def api(req):
    try:
        return {"ok": True, "result": core(req)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:460] or type(exc).__name__}


def main():
    cli = argparse.ArgumentParser(
        description="Mayak Characters: check, preview, create and adapt GLBs locally"
    )
    cli.add_argument("--api", help=argparse.SUPPRESS)
    sub = cli.add_subparsers(dest="action")
    sub.add_parser("catalog")
    p = sub.add_parser("inspect")
    p.add_argument("paths", nargs="+")
    p.add_argument("--backend", choices=("auto", "python", "rust"), default="auto")
    p = sub.add_parser("validate")
    p.add_argument("path")
    p = sub.add_parser("package")
    p.add_argument("path")
    p.add_argument("--engine", choices=("godot", "unity", "unreal", "all"), default="all")
    p.add_argument(
        "--clip", default="*", help="Subselect one FBX take for Unity. Default exports all takes."
    )
    p = sub.add_parser("export")
    p.add_argument("path")
    p.add_argument("--target", choices=sorted(profiles()), default="")
    p.add_argument("--clips", nargs="+", choices=[*TITLES, "all"], default=[])
    p = sub.add_parser("create")
    p.add_argument("--palette", choices=sorted(partners.PALETTES), default="tide")
    p = sub.add_parser("look")
    p.add_argument("palette", choices=sorted(partners.PALETTES))
    p.add_argument("--plain", dest="animated", action="store_false")
    sub.add_parser("blender")
    sub.add_parser("humanoit")
    opts = vars(cli.parse_args())
    if opts.get("api"):
        opts = json.loads(base64.b64decode(opts["api"], validate=True))
    elif not opts.get("action"):
        cli.print_help()
        return 0
    elif opts.get("action") == "inspect":
        opts["action"] = "inspect_many"
    response = api(opts)
    print(json.dumps(response, ensure_ascii=True, separators=(",", ":"), allow_nan=False))
    return 0 if response["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
