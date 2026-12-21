"""Character commands share the existing local stdio server; only catalog IDs cross the API."""

from __future__ import annotations
import sys
from pathlib import Path
from typing import Any, Literal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "studio"))
import bridge

sys.path.insert(0, str(ROOT / "Variants"))
import workshop as lab
import partners
import delivery
from model import require
from check import inspect_files
from derive import export_copy
from looks import variant

server = bridge.server


@server.tool(annotations=bridge.read_only)
def character_catalog() -> dict:
    """List local GLBs in the character library, inbox and recent results. Includes optional tool availability and clip labels. No API credentials or absolute paths."""
    meta = lab.catalog()
    return {
        "items": [{k: v for k, v in row.items() if k != "path"} for row in meta["items"]],
        "profiles": meta["profiles"],
        "clips": list(lab.TITLES),
        "native_available": meta["native"],
        "optional": meta["capabilities"],
        "inbox": "Characters/Inbox",
        "output": "Characters/Results",
        "humanoit": "Pair separately using the official editor. Export an embedded game-ready GLB to Inbox.",
    }


@server.tool(annotations=bridge.read_only)
def character_inspect(ids: list[str]) -> dict:
    """Check embedded geometry, rig topology, skin weights and animation metadata for 1 to 64 catalog IDs."""
    require(1 <= len(ids) <= 64, "Expected 1 to 64 IDs")
    return inspect_files([lab.get_item(k) for k in ids])


@server.tool(annotations=bridge.read_only)
def character_validate(asset_id: str) -> dict:
    """Run the optional local Khronos validator on one embedded catalog GLB, without external requests."""
    return partners.full_validation(lab.get_item(asset_id))


def created(result):
    path = Path(result["path"])
    row = next((item for item in lab.files() if Path(item["path"]) == path), None)
    require(row is not None, "Output missing from catalog")
    return {"id": row["id"], "file": path.relative_to(ROOT).as_posix(), "info": result["info"]}


@server.tool(annotations=bridge.additive)
def character_derive(
    asset_id: str,
    profile: Literal["keep", "godot", "mixamo", "ue5"] = "keep",
    clips: list[str] | None = None,
) -> dict:
    """Write a fresh GLB copy with changed bone labels or new preview motions. Motion requires a compatible 52-joint rig. Preserves original binary data. No existing asset is overwritten."""
    require(
        not clips or (len(clips) <= len(lab.TITLES) and set(clips) <= set(lab.TITLES)),
        "Unknown movement",
    )
    result = export_copy(lab.get_item(asset_id), "" if profile == "keep" else profile, clips or [])
    return {**created(result), "proof": result["proof"]}


@server.tool(annotations=bridge.additive)
def character_palette(palette: Literal["tide", "ember", "frost"], animated: bool = True) -> dict:
    """Create a new Warden GLB with one palette and optionally all 12 sample clips. No editor process."""
    return created(variant(palette, animated))


@server.tool(annotations=bridge.additive)
def character_package(asset_id: str, engine: Literal["godot", "unity", "unreal", "all"]) -> dict:
    """Write an import package into a new Results folder. Unity FBX uses background Blender. No game project is opened. Returns relative paths and checks."""
    result = delivery.output(lab.get_item(asset_id), engine)
    return {"folder": Path(result["folder"]).relative_to(ROOT).as_posix(), "package": result["package"]}


@server.tool(annotations=bridge.read_only)
def change_plan_many(
    name: str,
    candidates: list[list[dict[str, Any]]],
    expected: str | None = None,
    details: bool = False,
) -> dict:
    """Compare independent variants of one saved project without changing it. Each candidate uses change_plan ops. At most 256 variants and 8192 actions total. Use the base revision to guard later forks. By default each variant gives counts, hash and spawn warnings. Request details for full diffs, up to 16 variants."""
    if details and len(candidates) > 16:
        raise ValueError("Choose up to 16 detailed plans, or request summaries.")
    import plans

    result = plans.plans(name, candidates, expected=expected)
    if not details:
        for row in result["variants"]:
            if row["ok"]:
                row["counts"] = {key: len(value) for key, value in row.pop("diff").items()}
                row["warning_count"] = len(row["warnings"])
                row["warnings"] = row["warnings"][:3]
    return result


@server.tool(annotations=bridge.read_only)
def spawn_candidates(
    name: str, expected: str | None = None, view: list[float] | None = None, snap: bool = True
) -> dict:
    """Preview start positions in metres on a saved scene. Optional view is [minX,maxX,minY,maxY] for 2D or [minX,maxX,minZ,maxZ] for 3D. 'clear' means supported and clear under template bounds, 'gap' lacks flat support, 'block' overlaps an obstacle. Never guarantees playability or modifies the project."""
    import grid

    return grid.project_grid(name, expected=expected, view=view, snap=snap)


if __name__ == "__main__":
    server.run(transport="stdio")
