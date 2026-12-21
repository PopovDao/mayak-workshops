"""Convert one validated, embedded character GLB to a single- or multi-take FBX in a new folder."""

import bpy
import json
import math
import sys
from pathlib import Path


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def active(arm):
    return [o for o in bpy.context.scene.objects if o.type == "MESH" and o.find_armature() == arm]


def report(arm):
    meshes = active(arm)
    check(len(meshes) > 0, "Expected at least one skinned mesh")
    result = {
        "joints": len(arm.data.bones),
        "meshes": len(meshes),
        "triangles": 0,
        "invalid_faces": 0,
        "materials": set(),
        "unbound": 0,
        "no_faces": 0,
        "bad_coordinates": 0,
    }
    for ob in meshes:
        data = ob.data
        data.calc_loop_triangles()
        result["triangles"] += len(data.loop_triangles)
        result["invalid_faces"] += sum(t.area <= 1e-12 for t in data.loop_triangles)
        result["materials"].update(m.name for m in data.materials if m)
        ids = {g.index for g in ob.vertex_groups if g.name in arm.data.bones}
        used = set(i for t in data.loop_triangles for i in t.vertices)
        result["no_faces"] += len(data.vertices) - len(used)
        result["bad_coordinates"] += sum(not all(math.isfinite(v) for v in x.co) for x in data.vertices)
        result["unbound"] += sum(
            not any(g.group in ids and g.weight > 0 for g in v.groups)
            for v in data.vertices
            if v.index in used
        )
    result["materials"] = sorted(result["materials"])
    check(
        result["triangles"] > 0 and result["unbound"] == 0 and result["bad_coordinates"] == 0,
        "Invalid vertices or skin bindings",
    )
    return result


def armature():
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    check(len(arms) == 1, "FBX export expects a single character armature")
    return arms[0]


def main():
    input_file, out, tag, clip = sys.argv[sys.argv.index("--") + 1 :]
    out = Path(out)
    src = Path(input_file)
    check(not out.exists() and out.suffix.lower() == ".fbx", "An unused .fbx filename is required")
    check(tag in ("unity", "unreal"), "Unsupported target")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.render.fps_base = 1
    bpy.ops.import_scene.gltf(filepath=str(src), disable_bone_shape=True)
    arm = armature()
    original = report(arm)
    if arm.animation_data:
        for tr in arm.animation_data.nla_tracks:
            tr.mute = True
    all_takes = clip == "*"
    expected_lengths = {
        a.name: int(round(a.frame_range[1] - a.frame_range[0])) + 1 for a in bpy.data.actions
    }
    if clip == "-":
        arm.animation_data_clear()
        for p in arm.pose.bones:
            p.matrix_basis.identity()
        scene.frame_start = 0
        scene.frame_end = 1
    else:
        action = next(iter(bpy.data.actions), None) if all_takes else bpy.data.actions.get(clip)
        check(action is not None, "This take is unavailable in Blender")
        an = arm.animation_data_create()
        an.action = action
        possible = [slot for slot in action.slots if slot.target_id_type == "OBJECT"]
        check(len(possible) == 1, "Select a single-armature animation")
        an.action_slot = possible[0]
        scene.frame_start = int(math.floor(action.frame_range[0] + 0.0001))
        scene.frame_end = max(scene.frame_start + 1, int(round(action.frame_range[1])))
    scene.frame_set(scene.frame_start)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [arm, *active(arm)]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.context.view_layer.update()
    check(
        bpy.ops.export_scene.fbx(
            filepath=str(out),
            use_selection=True,
            object_types={"MESH", "ARMATURE"},
            axis_forward="-Z",
            axis_up="Y",
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_UNITS",
            use_space_transform=True,
            bake_space_transform=False,
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            use_custom_props=False,
            add_leaf_bones=False,
            use_armature_deform_only=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            path_mode="COPY",
            embed_textures=True,
            bake_anim=clip != "-",
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=all_takes,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
        )
        == {"FINISHED"},
        "FBX export failed",
    )
    result = {
        "target": tag,
        "source": src.name,
        "take": clip,
        "fps": 30,
        "frames": scene.frame_end - scene.frame_start + 1 if clip != "-" else 0,
        "before": original,
        "blender": bpy.app.version_string,
    }
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(out), use_anim=clip != "-", automatic_bone_orientation=False)
    arm = armature()
    rt = report(arm)
    result["roundtrip"] = rt
    check(
        rt["joints"] == original["joints"] and rt["triangles"] == original["triangles"],
        "Unexpected FBX geometry change",
    )
    check(len(rt["materials"]) == len(original["materials"]), "Unexpected FBX material count")
    if all_takes:
        recovered = {
            a.name.split("|")[-1]: int(round(a.frame_range[1] - a.frame_range[0])) + 1
            for a in bpy.data.actions
        }
        result["roundtrip_clips"] = recovered
        result["frames"] = None
        check(set(recovered) == set(expected_lengths), f"Clip list changed {list(recovered)}")
        check(
            all(abs(recovered[k] - v) <= 1 for k, v in expected_lengths.items()),
            "Animation timing mismatch",
        )
    elif clip != "-":
        action = arm.animation_data.action if arm.animation_data else None
        check(action is not None, "Lost animation")
        n = int(round(action.frame_range[1] - action.frame_range[0])) + 1
        result["roundtrip_frames"] = n
        check(abs(n - result["frames"]) <= 1, "Animation duration changed")
    out.with_suffix(".json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("MAYAK FBX", tag, clip, rt["joints"], rt["triangles"], flush=True)


if __name__ == "__main__":
    main()
