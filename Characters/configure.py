"""Set up optional local integrations without downloading or launching anything."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ROOT / "characters.local.json"
MPFB = "c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad"
SUITS = "437f4d7ab92b698c1fb1047e7d62b22c11f195b2473e936118661dc8e6b7eb7a"


def checksum(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def check(test, message):
    if not test:
        raise ValueError(message)


def executable(value, name):
    path = Path(value).expanduser().resolve(strict=True)
    check(
        path.is_file() and path.name.lower() in {name, name + ".exe"},
        "Select the " + name + " executable",
    )
    return str(path)


def extract(path, dest, allow=None):
    with zipfile.ZipFile(path) as z:
        names = set()
        for item in z.infolist():
            if item.is_dir() or (allow is not None and item.filename not in allow):
                continue
            name = PurePosixPath(item.filename)
            check(
                str(name) == item.filename
                and not name.is_absolute()
                and not {".", ".."}.intersection(name.parts)
                and not re.search(r"[:\\]", item.filename)
                and not stat.S_ISLNK(item.external_attr >> 16),
                "Invalid archive path",
            )
            output = dest / name
            check(
                output.resolve().is_relative_to(dest.resolve()),
                "Invalid output location",
            )
            output.parent.mkdir(parents=True, exist_ok=True)
            with z.open(item) as src, output.open("xb") as target:
                shutil.copyfileobj(src, target)
            if allow is not None:
                check(
                    checksum(output) == allow[item.filename],
                    "Wardrobe checksum mismatch",
                )
            names.add(item.filename)
        check(allow is None or names == set(allow), "Incomplete wardrobe")


def install_profile(mpfb, suits, destination):
    location = destination.expanduser().resolve()
    check(not location.exists(), "Use an empty new path for the Blender profile")
    check(not location.is_relative_to(ROOT), "Choose a profile outside the workshop")
    check(checksum(mpfb) == MPFB, "Expected the MPFB 2.0.18 archive")
    check(checksum(suits) == SUITS, "Expected the Suits 02 CC0 archive")
    wardrobe = read(ROOT / "Characters/Notices/Wardrobe.json")
    location.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="mayak-profile-", dir=location.parent
    ) as staging:
        kit = Path(staging) / "Kit"
        for leaf in ("config", "scripts", "datafiles"):
            (kit / "Profile" / leaf).mkdir(parents=True)
        extract(mpfb, kit / "Profile/extensions/user_default/mpfb")
        extract(suits, kit / "Warden", wardrobe["installed"])
        check(
            (
                kit / "Profile/extensions/user_default/mpfb/blender_manifest.toml"
            ).is_file(),
            "Missing extension metadata",
        )
        kit.rename(location)
    return str(location)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--blender", help="Blender executable for FBX or a dedicated MPFB profile"
    )
    p.add_argument("--node", help="Node.js executable for the validator or Companion")
    p.add_argument(
        "--validator", type=Path, help="Installed gltf-validator package directory"
    )
    p.add_argument(
        "--companion",
        type=Path,
        help="Trusted, installed Humanoit Companion release folder",
    )
    p.add_argument(
        "--profile", type=Path, help="Existing or new dedicated Mayak MPFB profile root"
    )
    p.add_argument("--mpfb-zip", type=Path, help="Official MPFB 2.0.18 archive")
    p.add_argument("--suits-zip", type=Path, help="MakeHuman Suits 02 CC0 archive")
    p.add_argument(
        "--update",
        action="store_true",
        help="Back up and extend existing local settings",
    )
    args = p.parse_args()
    if not any(
        (
            args.blender,
            args.node,
            args.validator,
            args.companion,
            args.profile,
            args.mpfb_zip,
            args.suits_zip,
        )
    ):
        p.print_help()
        return 0
    check(SETTINGS.resolve() == SETTINGS, "Use a regular local settings file")
    old = checksum(SETTINGS) if SETTINGS.is_file() else None
    check(
        not old or args.update,
        "Settings exist. Use --update to retain a backup and add integrations.",
    )
    data = read(SETTINGS) if old else {"schema": 1}
    check(isinstance(data, dict) and data.get("schema") == 1, "Invalid settings format")
    if args.blender:
        data["blender"] = executable(args.blender, "blender")
    if args.node:
        data["node"] = executable(args.node, "node")
    if args.validator or args.companion:
        check(data.get("node"), "Supply --node for this integration")
        executable(data["node"], "node")
    if args.validator:
        path = args.validator.expanduser().resolve(strict=True)
        check(
            (path / "index.js").is_file()
            and read(path / "package.json").get("name") == "gltf-validator",
            "Expected gltf-validator with index.js and package.json",
        )
        data["validator"] = str(path)
    if args.companion:
        install = args.companion.expanduser().resolve(strict=True)
        check(
            install.parent.name == "Companion"
            and re.fullmatch("[a-f0-9]{16}", install.name),
            "Choose the installed Companion/<release> folder",
        )
        about = read(install / "package.json")
        data["humanoit"] = {
            "home": str(install.parent.parent),
            "release": install.name,
            "version": str(about.get("version", "")),
            "installer": checksum(install / "install.mjs"),
            "mcp": checksum(install / "mcp/server.mjs"),
        }
    if args.mpfb_zip or args.suits_zip:
        check(
            args.mpfb_zip and args.suits_zip and args.profile and data.get("blender"),
            "Supply the Blender location, both ZIPs and a new --profile path",
        )
        data["mpfb"] = install_profile(args.mpfb_zip, args.suits_zip, args.profile)
    elif args.profile:
        path = args.profile.expanduser().resolve(strict=True)
        check(
            (
                path / "Profile/extensions/user_default/mpfb/blender_manifest.toml"
            ).is_file()
            and (path / "Warden/clothes").is_dir(),
            "Expected a Mayak MPFB profile and wardrobe",
        )
        data["mpfb"] = str(path)
    payload = json.dumps(data, indent=2, ensure_ascii=True) + "\n"
    if old:
        backup = (
            ROOT / "Cache/Settings" / ("characters-" + str(time.time_ns()) + ".json")
        )
        backup.parent.mkdir(parents=True, exist_ok=True)
        check(
            backup.parent.resolve() == backup.parent,
            "Use a local Cache/Settings folder",
        )
        check(checksum(SETTINGS) == old, "Settings changed during setup")
        with backup.open("xb") as f:
            f.write(SETTINGS.read_bytes())
        check(checksum(backup) == old, "Settings changed during backup")
        with tempfile.TemporaryDirectory(dir=ROOT) as staging:
            changed = Path(staging) / "settings.json"
            changed.write_text(payload, encoding="ascii")
            check(checksum(SETTINGS) == old, "Settings changed during setup")
            os.replace(changed, SETTINGS)
    else:
        with SETTINGS.open("x", encoding="ascii") as stream:
            stream.write(payload)
    print(
        "Saved characters.local.json. Reopen Characters to refresh the optional tools."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        print("Setup failed:", str(exc), file=sys.stderr)
        raise SystemExit(2) from exc
