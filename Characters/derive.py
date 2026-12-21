"""Create additive, verified GLB derivatives. Never rewrite input files or project data."""

from __future__ import annotations
import datetime
import hashlib
import json
from pathlib import Path
import re
import secrets
import struct

from check import inspect_files
from model import HERE, MAX_FILE, MAX_JSON, profiles, read_model, require, skeleton

LIBRARY = HERE / "Library"
RESULTS = HERE / "Results"


def new_folder(label, root=RESULTS):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    clean = re.sub(r"[^\w-]", "_", label)[:40]
    dest = root / (
        datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + clean + "-" + secrets.token_hex(3)
    )
    dest.mkdir()
    return dest


def read_checked(src):
    path = Path(src).resolve(strict=True)
    stamp = path.stat()
    status = inspect_files([path])["models"][0]
    require(status["readable"], "Correct the geometry or joint errors before creating a copy")
    path, doc, offset, length, size = read_model(path)
    with path.open("rb") as f:
        f.seek(offset)
        data = f.read(size - offset)
    now = path.stat()
    require(
        now.st_mtime_ns == stamp.st_mtime_ns
        and size == now.st_size == stamp.st_size
        and len(data) == size - offset,
        "File changed during inspection. Close the exporter and try again.",
    )
    return doc, data, status


def write_new(path, doc, blob):
    require(len(blob) % 4 == 0, "Expected a padded binary chunk")
    raw = json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    raw += b" " * (-len(raw) % 4)
    size = 28 + len(raw) + len(blob)
    require(size <= MAX_FILE and len(raw) <= MAX_JSON, "Result is above the file size limit")
    with path.open("xb") as f:
        f.write(struct.pack("<4sIII4s", b"glTF", 2, size, len(raw), b"JSON"))
        f.write(raw)
        f.write(struct.pack("<I4s", len(blob), b"BIN\0"))
        f.write(blob)


def export_copy(src, target="", motions=(), *, folder=None, bank=None):
    """Only labels change during mapping. Motion explicitly appends local rotation tracks."""
    src = Path(src)
    require(not target or target in profiles(), "Unknown profile")
    require(target or motions, "Choose a naming profile or at least one clip")
    doc, data, original = read_checked(src)
    tag, bones = skeleton(doc)
    source_digest = hashlib.sha256(data).hexdigest()
    before = len(data)
    new_clips = []
    if motions:
        import motion

        data = bytearray(data)
        new_clips = motion.apply(doc, data, bones, motions, bank)
    chosen = target or tag
    if target:
        require(target != tag or motions, "Already uses this profile")
        table = profiles()[target]
        table = {**table["names"], **table["twists"]}
        occupied = {n.get("name") for i, n in enumerate(doc["nodes"]) if i not in bones.values()}
        require(not {table[k] for k in bones} & occupied, "A non-joint node already has a target name")
        for k, i in bones.items():
            doc["nodes"][i]["name"] = table[k]
    folder = Path(folder) if folder else new_folder(src.stem)
    require(folder.is_dir(), "The destination is not a directory")
    out = folder / ("Character-" + chosen + ("-motion" if new_clips else "") + ".glb")
    require(not out.exists() and out.resolve() != src.resolve(), "Destination must be new")
    write_new(out, doc, data)
    try:
        result = inspect_files([out])["models"][0]
        _, newdoc, start, _, size = read_model(out)
        require(result["readable"] and skeleton(newdoc) == (chosen, bones), "Rig verification failed")
        require(newdoc["asset"] == doc["asset"], "Source attribution changed")
        require(len(result["clips"]) == len(original["clips"]) + len(new_clips), "Clip count mismatch")
        require(result["details"] == original["details"], "Skin or geometry changed")
        with out.open("rb") as f:
            f.seek(start)
            copied = hashlib.sha256(f.read(before)).hexdigest()
        require(
            copied == source_digest and (new_clips or size - start == before),
            "Original binary data changed",
        )
    except Exception:
        # Only this operation's new derivative can be incomplete.
        out.unlink(missing_ok=True)
        raise
    note = {
        "source": src.name,
        "output": out.name,
        "from": tag,
        "to": chosen,
        "bone_count": len(bones),
        "original_bin_sha256": source_digest,
        "verified_unchanged_bytes": before,
        "new_clips": new_clips,
        "source_copyright": original["copyright"],
        "scope": "Bone labels only. Bind pose, skeleton and all channels are preserved. Verify the avatar in the target editor.",
    }
    if new_clips:
        note.update(
            scope="Added preview motion with proportional retargeting. Existing clips and mesh bytes remain untouched.",
            motion_source="Quaternius Universal Animation Library, CC0. Verify hand and foot contact before production use.",
        )
    with out.with_suffix(".json").open("x", encoding="utf-8") as f:
        json.dump(note, f, ensure_ascii=False, indent=2)
    return {"path": str(out), "info": result, "proof": note}
