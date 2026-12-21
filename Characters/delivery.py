"""Prepare reviewed, separate handoffs for each engine without touching a project."""

from pathlib import Path
import hashlib
import json
import time
from derive import new_folder, export_copy, read_checked, write_new
from model import require
from check import inspect_files
import partners

TAGS = {"godot": "godot", "unity": "mixamo", "unreal": "ue5"}


def output(src, engine="all", *, folder=None, clip="*"):
    """No background editor. Create new files only and identify exactly what was checked."""
    src = Path(src)
    require(engine in {*TAGS, "all"}, "Unsupported engine")
    selected = list(TAGS) if engine == "all" else [engine]
    result = {
        "source": src.name,
        "targets": {},
        "scope": "Files are ready to import. The destination project was not changed.",
    }
    original, blob, initial = read_checked(src)
    require(initial["compat"]["available"], "Requires a compatible 52- or 60-joint character")
    if not initial["clips"]:
        clip = ""
    if "unity" in selected:
        require(partners.blender_exe() is not None,"Set MAYAK_BLENDER for FBX export. See Characters/Guide.html.")
    dest = folder if folder else new_folder("Engines-" + src.stem)
    require(dest.is_dir() and not any(dest.iterdir()), "Choose an unused destination")
    start = time.perf_counter()
    result["source_copyright"] = initial["copyright"]
    result["input_bin_sha256"] = hashlib.sha256(blob).hexdigest()
    for key in selected:
        tag = TAGS[key]
        package = dest / key.capitalize()
        package.mkdir()
        if key == "unity":
            work = partners.engine_take(src, "unity", clip, folder=package)
            glb = Path(work["source"])
            file = Path(work["path"])
            total = len(work["report"].get("roundtrip_clips", {})) if clip == "*" else int(bool(clip))
            require(
                total == (len(initial["clips"]) if clip == "*" else int(bool(clip))),
                "Unexpected FBX animation count",
            )
        else:
            if initial["compat"]["profile"] == tag:
                glb = package / ("Character-" + tag + ".glb")
                write_new(glb, original, blob)
            else:
                glb = Path(export_copy(src, tag, folder=package)["path"])
            file = glb
            total = len(initial["clips"])
        info = inspect_files([glb])["models"][0]
        require(
            info["readable"]
            and info["compat"].get("profile") == tag
            and info["triangles"] == initial["triangles"]
            and info["clips"] == initial["clips"],
            "Output verification failed",
        )
        validation = partners.full_validation(glb) if partners.capabilities()["khronos"] else None
        if validation:
            with (package / "GLB-validation.json").open("x", encoding="utf8") as f:
                json.dump(validation, f, indent=2)
            require(
                validation["errors"] == 0,
                "Khronos found an error. See " + str(package / "GLB-validation.json"),
            )
        with file.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        result["targets"][key] = {
            "primary": file.relative_to(dest).as_posix(),
            "sha256": digest,
            "glb": glb.relative_to(dest).as_posix(),
            "profile": tag,
            "clips": total,
            "bones": info["compat"]["count"],
            "triangles": info["triangles"],
            "glb_errors": validation["errors"] if validation else None,
            "glb_warnings": validation["warnings"] if validation else None,
        }
    result["seconds"] = round(time.perf_counter() - start, 3)
    with (dest / "Package.json").open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    instructions = [
        "Mayak Characters",
        "",
        "Import only the primary asset for your engine. Keep this directory as a source copy.",
        "GLB files preserve the original mesh data. Renaming never changes the bind pose.",
        "The reports describe file checks. Test your own target rig and materials in the editor.",
        "",
    ]
    for k in selected:
        instructions.append(result["targets"][k]["primary"])
        if k == "unity":
            instructions += [
                "    Import the FBX. In Rig choose Humanoid, Create From This Model, then Apply.",
                "    Inspect the Avatar and clips. Rebuild any shader-specific material effects in the project.",
            ]
        if k == "godot":
            instructions += [
                "    Import the GLB. Open it as an inherited scene and inspect the AnimationPlayer.",
                "    For retargeting to another character, assign a SkeletonProfileHumanoid bone map.",
            ]
        if k == "unreal":
            instructions += [
                "    Import the GLB with Interchange and create its own skeleton.",
                "    Verify AnimSequence assets. Use IK Retargeter for a different skeleton.",
            ]
        instructions.append("")
    instructions.extend(
        [
            "Source statement",
            result["source_copyright"]
            or "No embedded copyright field. Verify original terms separately.",
            "Source rights and third-party terms remain in effect. Keep provenance alongside the assets.",
        ]
    )
    if any(c["name"].startswith("Mayak_") for c in initial["clips"]):
        instructions.append(
            "Motion library: Quaternius Universal Animation Library 1 and 2, CC0 1.0. Adapted for preview."
        )
    with (dest / "IMPORT.txt").open("x", encoding="utf-8") as f:
        f.write("\n".join(instructions) + "\n")
    return {"folder": str(dest), "package": result}
