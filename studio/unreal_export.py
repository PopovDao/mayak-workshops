"""Win64 Development packages for stock, generated Mayak maps in UE 5.9."""
from __future__ import annotations
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

import projects as pj
from scene import require

INPUT = """[/Script/Engine.InputSettings]
DefaultPlayerInputClass=/Script/EnhancedInput.EnhancedPlayerInput
DefaultInputComponentClass=/Script/EnhancedInput.EnhancedInputComponent
"""


def inside(root, relative):
    path = root / relative
    require(path.is_file() and path.resolve() == path and path.is_relative_to(root)
            and ".." not in path.parts, "Expected a regular local file: " + str(path))
    return path


def plain(root):
    require(root.resolve() == root and root.is_absolute(),
            "Use a real local directory, without links: " + str(root))
    return root


def inputs(project, template):
    """Return an allowlist. Never stage project code, settings, plugins or other maps."""
    plain(project)
    receipt = inside(project, "MayakBuilt.json")
    doc = pj.read(receipt)
    level = doc.get("level")
    require(isinstance(level, str) and re.fullmatch(r"/Game/Mayak/Maps/Workshop_[0-9a-f]{12}", level),
            "Select an Unreal project and create a .umap first.")
    source = inside(project, "Content/MayakSource/scene.json")
    require(doc.get("source_file_hash") == pj.filehash(source),
            "The layout changed. Review your edits and create a new .umap first.")
    require(not doc.get("warnings"), "Resolve the warnings in MayakBuilt.json first.")
    descriptor = inside(project, "Mayak.uproject")
    require(pj.read(descriptor) == pj.read(inside(template, "Mayak.uproject")),
            "This exporter accepts only the standard Mayak project. Use Unreal Editor for custom projects.")
    path = inside(project, "Content/" + level.removeprefix("/Game/") + ".umap")
    materials = plain(project / "Content/Mayak/Materials")
    assets = [inside(materials, p.name) for p in sorted(materials.glob("*.uasset"))
              if re.fullmatch(r"M_MayakTintV1|MI_Mayak_[0-9A-F]{6}", p.stem)]
    require(any(p.stem == "M_MayakTintV1" for p in assets) and len(assets) > 1,
            "No generated materials. This exporter needs visible Mayak geometry.")
    return level, [path, *assets], [receipt, source, descriptor]


def stage(project, copy, template, level, assets, hashes):
    config = copy / "Config"
    config.mkdir(parents=True)
    descriptor = copy / "Mayak.uproject"
    shutil.copyfile(template / descriptor.name, descriptor)
    shutil.copyfile(inside(template, "Config/DefaultGame.ini"), config / "DefaultGame.ini")
    cfg = inside(template, "Config/DefaultEngine.ini").read_text("utf-8-sig")
    require(cfg.count("/Engine/Maps/Entry") == 2, "Unexpected map configuration.")
    cfg = cfg.replace("/Engine/Maps/Entry", level + "." + level.split("/")[-1])
    # A cold DX12 start can otherwise draw the sky before the first geometry.
    # Set only in the throwaway copy, for this small prototype scene.
    cfg += "\n[SystemSettings]\nr.PSOPrecache.ProxyCreationStrategy=0\n"
    pj.save(config / "DefaultEngine.ini", cfg)
    pj.save(config / "DefaultInput.ini", INPUT)
    for path in assets:
        dest = copy / path.relative_to(project)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
        require(pj.filehash(dest) == hashes[path], "A source asset changed while staging.")
    return descriptor


def frame_check(image, godot, report, record):
    data = record([godot, "--headless", "--path", pj.BASE / "Hub", "--audio-driver", "Dummy",
                   "--script", pj.BASE / "Verification/frame_quality.gd", "--", image],
                  pj.BASE, report / "Image.log", 80)
    rows = [row.removeprefix("MAYAK_FRAME_CHECK ") for row in data.splitlines()
            if row.startswith("MAYAK_FRAME_CHECK ")]
    require(len(rows) == 1, "Could not measure the saved player frame. Check " + str(report))
    result = json.loads(rows[0])
    require(result.get("detail_detected") is True,
            "Very little detail in the first frame. Inspect the spawn, lighting and " + str(image))
    return result


def exercise(win, report, level, godot, record):
    log = report / "Game.log"
    player = inside(win, "Mayak.exe")
    record([player, "-unattended", "-NoSound", "-RenderOffscreen", "-windowed",
            "-ResX=1280", "-ResY=720", "-NoSplash", "-benchmark", "-fps=30",
            "-benchmarkseconds=4", "-abslog=" + log.as_posix(),
            "-ExecCmds=r.HighResScreenshotDelay 60,HighResShot 1280x720"],
           win, report / "Boot.log", 480, False)
    lines = log.read_text("utf8", errors="replace")
    require(all(k in lines for k in ("LoadMap: " + level, "Bringing World " + level,
                                      "Engine is initialized", "FEngineLoop::Tick.Benchmarking",
                                      "LogExit: Exiting.")) and
            not re.search(r"Fatal error:|: Error:|Assertion failed:|Ensure condition failed:", lines, re.I),
            "Check the packaged game startup log: " + str(log))
    captures = list((win / "Mayak/Saved/Screenshots/Windows").glob("HighresScreenshot*.png"))
    require(len(captures) == 1, "Missing startup frame. Check " + str(log))
    image = report / "Start.png"
    shutil.copyfile(captures[0], image)
    return frame_check(image, godot, report, record)


def package(project, editor, godot, label, record):
    """Package only the authored assets. Return the normal Mayak export receipt."""
    require(os.name == "nt" and editor.name.lower() == "unrealeditor.exe",
            "A Windows Unreal Editor installation is required.")
    template = plain(pj.PRE / "unreal")
    level, assets, evidence = inputs(project, template)
    before = {p: pj.filehash(p) for p in [*assets, *evidence]}
    uat = inside(editor.resolve().parents[2], "Build/BatchFiles/RunUAT.bat")
    # Windows can launch .bat through cmd.exe. Limit every dynamic argument to local paths.
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,100}", label), "Invalid output name.")
    for path in (pj.BASE, uat):
        require(re.fullmatch(r"[A-Za-z]:[\\\w .\-]+", str(path)),
                "For Unreal packaging, use a local path with letters, numbers, spaces, dots, underscores or hyphens.")
    require(shutil.disk_usage(pj.BASE).free >= 8 * 1024**3, "Allow at least 8 GiB of space for cooking.")
    archive = plain(pj.BASE / "Builds" / label)
    report = plain(pj.REPORT / "Packaged" / label)
    cache = plain(pj.BASE / "Cache/UnrealCook")
    require(not archive.exists(), "Output already exists.")
    report.mkdir(parents=True)
    cache.mkdir(exist_ok=True, parents=True)
    # TemporaryDirectory owns just this random subdirectory. Keep logs outside it.
    with tempfile.TemporaryDirectory(prefix="ue-", dir=cache, ignore_cleanup_errors=True) as root:
        work = plain(Path(root))
        require(work.parent == cache, "Unexpected staging directory.")
        descriptor = stage(project, work / "Mayak", template, level, assets, before)
        out = work / "Output"
        cook = report / "Cook.log"
        log = record([uat, "BuildCookRun", "-project=" + str(descriptor), "-installed", "-noP4",
                      "-unattended", "-utf8output", "-nocompileuat", "-skipbuildeditor", "-platform=Win64",
                      "-clientconfig=Development", "-cook", "-map=" + level, "-stage", "-package", "-pak",
                      "-archive", "-archivedirectory=" + str(out)], work, cook, 7200, False)
        require("BUILD SUCCESSFUL" in log, "Missing successful cook result. Check " + str(cook))
        win = plain(out / "Windows")
        require(win.is_dir() and not any(p.resolve() != p for p in win.rglob("*")),
                "Missing or linked Unreal output. Check " + str(cook))
        files = {p.relative_to(win).as_posix(): pj.filehash(p) for p in win.rglob("*") if p.is_file()}
        require("Engine/Binaries/Win64/UnrealGame.exe" in files and any(k.endswith(".pak") for k in files),
                "Missing Unreal runtime or assets. Check " + str(cook))
        detail = exercise(win, report, level, godot, record)
        require(all(pj.filehash(p) == h for p,h in before.items()), "Inputs changed. Review the map and try again.")
        # Copy only the pre-launch manifest. No runtime logs, screenshots or play-session data.
        ready = work / "Ready"
        for name, digest in files.items():
            dest = ready / "Windows" / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(inside(win, name), dest)
            require(pj.filehash(dest) == digest, "Output changed: " + name)
        player = archive / "Windows/Mayak.exe"
        result = {"target":"unreal", "kind":"windows", "scene":level, "configuration":"Development",
                  "path":str(archive), "exe":str(player), "smoke":True, "sha256":files["Mayak.exe"],
                  "map_sha256":before[assets[0]], "source_unchanged":True, "frame":str(report / "Start.png"),
                  "frame_check":detail, "logs":str(report), "files":len(files)}
        pj.save(report / "Files.json", files)
        pj.save(ready / "report.json", result)
        plain(archive.parent).mkdir(parents=True, exist_ok=True)
        require(plain(ready).parent == work and plain(archive).parent == pj.BASE / "Builds"
                and not archive.exists(), "Unsafe export destination.")
        ready.rename(archive)
    return result
