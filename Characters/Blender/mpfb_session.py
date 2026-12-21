"""Entry point for the isolated MPFB profile. Run with Blender, never a user's startup file."""

import sys
from pathlib import Path

import bpy
import addon_utils


def activate():
    addon = addon_utils.enable("bl_ext.user_default.mpfb", default_set=True, persistent=False)
    if not addon:
        raise RuntimeError("MPFB could not be loaded from the dedicated Blender profile")
    print("MAYAK", bpy.app.version_string, addon.__name__, flush=True)


def create(kit):
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    from bl_ext.user_default.mpfb.services.targetservice import TargetService

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    detail = TargetService.get_default_macro_info_dict()
    detail.update(age=0.61, gender=0.92, muscle=0.82, weight=0.55)
    hero = HumanService.create_human(macro_detail_dict=detail)
    rig = HumanService.add_builtin_rig(hero, "mixamo", import_weights=True)
    if not rig or len(rig.data.bones) != 52:
        raise ValueError("This preset requires the 52-bone Mixamo rig")
    for item in (
        "rehmanpolanski_viking_pants",
        "rehmanpolanski_viking_boots",
        "donitz_monk_robe",
        "donitz_monk_robe_hood",
    ):
        desc = kit / "clothes" / item / (item + ".mhclo")
        HumanService.add_mhclo_asset(
            str(desc),
            hero,
            subdiv_levels=0,
            material_type="NONE",
            import_subrig=False,
            interpolate_weights=True,
        )
    bpy.context.view_layer.update()
    return rig


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    if args[0] == "editor":
        activate()
        if len(args) > 1:
            create(Path(args[1]))
        return
    if not bpy.app.background:
        raise RuntimeError("Use an isolated background session for batch creation")
    sys.path.insert(0, str(Path(__file__).parent))
    import warden

    mode, spec, folder, palette = args
    if mode == "build":
        activate()
        rig = create(Path(spec))
    elif mode == "restyle":
        bpy.ops.wm.open_mainfile(filepath=spec, load_ui=False, use_scripts=False)
        rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    else:
        raise ValueError("Expected an editor session or character build")
    warden.finish(rig, Path(folder), palette)


if __name__ == "__main__":
    main()
