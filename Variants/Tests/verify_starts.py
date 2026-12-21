"""Editor-only physics checks. Run in a disposable project with the dedicated fixture."""

import json
from pathlib import Path
import unreal as ue
import mayak_build


def main():
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if (
        not root.name.startswith("Probe_")
        or (root / "MayakGrid.marker").read_text("utf8").strip() != "Mayak start positions v1"
    ):
        raise ValueError("Requires a fresh scratch project")
    if ue.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError("Unexpected changes on entry")
    samples = json.loads((root / "StartSamples.json").read_text("utf8"))
    built = mayak_build.build()
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    player = next(a for a in actors if isinstance(a, ue.PlayerStart))
    capsule = player.get_component_by_class(ue.CapsuleComponent)
    half = capsule.get_scaled_capsule_half_height()
    radius = capsule.get_scaled_capsule_radius()

    def probe(x, y, z):
        a = ue.Vector(100 * z, 100 * x, 100 * y + half)
        b = ue.Vector(a.x, a.y, a.z - 18.0)
        hit = ue.SystemLibrary.capsule_trace_single_by_profile(
            world, a, b, radius, half, "Pawn", False, [player], ue.DrawDebugTrace.NONE
        )
        if hit is None:
            return False
        parts = hit.to_tuple()
        return bool(parts[0]) and not parts[1] and float(parts[3]) < 16.0 and parts[7].z > 0.7

    failed = [pos for pos in samples if not probe(*pos)]
    data = {
        "engine": ue.SystemLibrary.get_engine_version(),
        "objects": built["count"],
        "tested": len(samples),
        "supported": len(samples) - len(failed),
        "failures": failed,
        "radius_cm": radius,
        "half_height_cm": half,
        "rejected_void": not probe(125, 0.02, 125),
        "rejected_wall": not probe(-9, 0.02, 3),
    }
    (root / "CharacterReceipt.json").write_text(json.dumps(data, indent=2), encoding="utf8")
    if not samples or failed or not data["rejected_void"] or not data["rejected_wall"]:
        raise RuntimeError("Unexpected result for a start position")
    ue.log("MAYAK STARTS all supported")


if __name__ == "__main__":
    main()
