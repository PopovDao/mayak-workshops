"""Verified Warden variants. Only use material definitions exported for this exact preset."""

import hashlib
import json

from model import require, read_model
from check import inspect_files
from derive import LIBRARY, new_folder, write_new


def variant(key, animated=True, *, folder=None):
    path = LIBRARY / ("Warden-Motion.glb" if animated else "Warden.glb")
    palettes = json.loads((LIBRARY / "colors.json").read_text("utf-8"))
    require(key in palettes, "Unknown Warden palette")
    look = palettes[key]
    source, doc, start, _, _ = read_model(path)
    require(
        doc["materials"] == palettes["tide"]["materials"]
        and [m["name"] for m in look["materials"]] == [m["name"] for m in doc["materials"]]
        and doc.get("extensionsUsed", []) == look["used"],
        "Rebuild the Warden preset and palette library together",
    )
    with source.open("rb") as f:
        f.seek(start)
        data = f.read()
    doc["materials"] = look["materials"]
    folder = folder if folder else new_folder("Warden-" + key)
    output = folder / ("Warden-" + key + ".glb")
    write_new(output, doc, data)
    info = inspect_files([output])["models"][0]
    require(
        info["triangles"] == look["faces"]
        and info["readable"]
        and len(info["clips"]) == (12 if animated else 0),
        "Look verification failed",
    )
    with output.open("rb") as stream:
        stream.seek(read_model(output)[2])
        binary = hashlib.file_digest(stream, "sha256").hexdigest()
    require(binary == hashlib.sha256(data).hexdigest(), "The variant changed more than material data")
    return {"path": str(output), "info": info, "palette": key, "bin_sha256": binary}
