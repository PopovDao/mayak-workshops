"""Render the generated camera in an unattended, separate Unreal Editor process."""
from pathlib import Path
import json
import re
import time
import unreal as ue
import mayak_mapping as mapping


def run():
    command = ue.SystemLibrary.get_command_line()
    request = re.search(r"(?:^|\s)-MayakCapture=([a-f0-9]{16})(?:\s|$)", command)
    if not request or "-unattended" not in command:
        raise RuntimeError("Use studio.cmd native-frame from the workshop")
    if ue.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError("Unsaved map edits")
    latest = json.loads((mapping.HERE / "MayakBuilt.json").read_text("utf8"))
    level = latest["level"]
    if not re.fullmatch(r"/Game/Mayak/Maps/Workshop_[a-f0-9]{12}", level):
        raise RuntimeError("No generated map selected")
    levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    if not levels.load_level(level):
        raise RuntimeError("Could not reopen " + level)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    cameras = [a for a in actors if isinstance(a, ue.CameraActor)
               and a.get_actor_label() == "Mayak_Camera"]
    if len(cameras) != 1:
        raise RuntimeError("This map needs one Mayak_Camera")
    home = (mapping.HERE / "Saved/MayakShots").resolve()
    if not home.is_relative_to(mapping.HERE.resolve()):
        raise RuntimeError("Invalid capture folder")
    home.mkdir(exist_ok=True, parents=True)
    out = home / (request.group(1) + ".png")
    if out.exists():
        raise FileExistsError("Refusing to overwrite a previous capture")
    # Let the level reach the viewport so the first visible shader permutations
    # are requested before we ask the editor to finish compiling them.
    start = time.monotonic()
    state = {"ticks": 0}

    def on_tick(_delta):
        try:
            elapsed = time.monotonic()-start
            if elapsed < 300:
                state["ticks"] += 1
                if state["ticks"] < 8 or elapsed < 2.5:
                    return
                if "task" not in state:
                    ue.AutomationLibrary.finish_loading_before_screenshot()
                    state["task"] = ue.AutomationLibrary.take_high_res_screenshot(
                        1440, 864, out.as_posix(), camera=cameras[0], delay=8.0, force_game_view=True)
                    return
                if not (state["task"].is_task_done() and out.is_file()):
                    return
            if out.is_file() and out.stat().st_size > 1024:
                ue.log("MAYAK_NATIVE_FRAME " + level)
            else:
                ue.log_error("Mayak camera capture timed out")
        except Exception as exc:
            ue.log_error("Mayak camera error " + str(exc))
        ue.unregister_slate_post_tick_callback(state["handle"])
        ue.EditorPythonScripting.set_keep_python_script_alive(False)

    state["handle"] = ue.register_slate_post_tick_callback(on_tick)
    ue.EditorPythonScripting.set_keep_python_script_alive(True)


if __name__ == "__main__":
    run()
