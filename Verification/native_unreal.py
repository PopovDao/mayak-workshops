"""Injected by native-check into an isolated scratch project. No normal project uses this file."""
import json
from pathlib import Path
import unreal as ue
import mayak_build
import mayak_mapping as mapping
import mayak_snapshot
import mayak_review


def check(test, reason):
    if not test:
        raise RuntimeError(reason)


def run():
    import mayak_menu
    check(mayak_menu.registered, 'Mayak editor menu was not registered')
    workspace = mapping.HERE
    guard = workspace / "fixture.txt"
    project_dir = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    check(project_dir == workspace.resolve() and workspace.name.startswith("Probe_")
          and guard.is_file() and guard.read_text("utf8").strip()=="Mayak native verification v1",
          "Disposable project required")
    if ue.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError("Scratch editor must start without unsaved map edits")
    created = mayak_build.build()
    levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    path = created["level"]
    check(path.startswith("/Game/Mayak/Maps/Workshop_"), "No map created")
    check(levels.new_level("/Game/Mayak/Maps/EmptyFirst"), "Could not open scratch map")
    check(levels.load_level(path), "First map reload failed")
    snapshot, by_id = mayak_snapshot.collect()
    (workspace/"Baseline.json").write_text(json.dumps(snapshot,indent=2),"utf8")
    manual = by_id["ProofBlock"]
    original = manual.get_actor_location()
    conflict = ue.Vector(original.x, original.y, original.z+35.0)
    manual.set_actor_location(conflict, False, True)
    refused = False

    def should_not_show(_):
        raise RuntimeError("Stale proposal reached confirmation")

    try:
        mayak_review._review_with(should_not_show)
    except ValueError as exc:
        refused = "Edited by hand: ProofBlock position" in str(exc)
    check(refused and abs(manual.get_actor_location().z-conflict.z)<0.01,
          "Manual change lost or conflict did not prevent proposal")
    manual.set_actor_location(original, False, True)
    mayak_review._review_with(lambda summary: ue.AppReturnType.CANCEL)
    check((workspace/"MayakProposal.json").is_file(), "Cancel consumed the proposal")
    mayak_review._review_with(lambda summary: ue.AppReturnType.YES)
    check(not (workspace/"MayakProposal.json").exists(), "Proposal did not complete")
    check(levels.save_current_level(), "Second map save failed")
    check(levels.new_level("/Game/Mayak/Maps/EmptyLast"), "Cannot switch out of the saved level")
    check(levels.load_level(path), "Second map reload failed")
    mayak_snapshot.snapshot()
    proof = dict(engine="unreal",menu=True,reopened=True,conflict=True,scene=path,
                 version=ue.SystemLibrary.get_engine_version(),warnings=created.get("warnings",[]))
    (workspace/"ProbeResult.json").write_text(json.dumps(proof,indent=2),"utf8")
    ue.log("MAYAK_NATIVE_OK "+proof["version"])


if __name__=="__main__":
    run()
