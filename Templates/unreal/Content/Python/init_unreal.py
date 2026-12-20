"""Add local actions when this generated workshop opens in Unreal Editor."""
import unreal

if hasattr(unreal, "ToolMenus"):
    try:
        import mayak_menu
        mayak_menu.install()
    except Exception as exc:
        # The same three scripts also work from Execute Python Script.
        unreal.log_warning("Mayak menu unavailable. See OPEN.md. " + str(exc))
