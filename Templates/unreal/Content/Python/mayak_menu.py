"""Small editor menu. Registration never builds, snapshots or accepts a proposal."""
import unreal as ue

MENU_NAME = "LevelEditor.MainMenu.Mayak"
ACTIONS = (
    ("Build", "1  Build new map", "Create a new map from this project's portable layout."),
    ("Snapshot", "2  Snapshot active map", "Save named actors' current transforms to MayakLive.json."),
    ("Review", "3  Review proposal", "Review the pending proposal. Apply, decline or defer the changes."),
)
registered = False


def run(action):
    try:
        if action == "Build":
            import mayak_build
            result = mayak_build.build()
            message = "New map saved\n" + result["level"]
            if result.get("warnings"):
                message += "\nSee the Output Log for warnings."
        elif action == "Snapshot":
            import mayak_snapshot
            result = mayak_snapshot.snapshot()
            message = "Captured %s objects in MayakLive.json." % len(result["items"])
            if result.get("unsupported"):
                message += "\nCheck unsupported transforms before transferring."
        elif action == "Review":
            import mayak_review
            mayak_review.review()
            return
        else:
            raise ValueError("Unknown Mayak menu action")
    except Exception as exc:
        ue.log_error("Mayak: " + str(exc))
        message = str(exc)
    ue.EditorDialog.show_message("Mayak", message, ue.AppMsgType.OK)


def install():
    global registered
    if registered:
        return
    menus = ue.ToolMenus.get()
    if not menus:
        raise RuntimeError("ToolMenus unavailable")
    parent = menus.extend_menu("LevelEditor.MainMenu")
    panel = parent.add_sub_menu("MayakWorkshops", "MayakWorkshops", "Mayak",
                                "Mayak", "Build and exchange scene layouts")
    for key, label, tip in ACTIONS:
        entry = ue.ToolMenuEntry(name="Mayak" + key, type=ue.MultiBlockType.MENU_ENTRY)
        entry.set_label(label)
        entry.set_tool_tip(tip)
        # Only fixed action names from ACTIONS enter these commands.
        entry.set_string_command(ue.ToolMenuStringCommandType.PYTHON, "",
                                 "import mayak_menu; mayak_menu.run(%r)" % key)
        panel.add_menu_entry("WorkshopActions", entry)
    menus.refresh_all_widgets()
    registered = True
    ue.log("MAYAK_MENU_READY")
