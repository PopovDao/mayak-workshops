"""Run in a new Unreal Python project. Never run against the user's Content."""

import json
import pathlib
import traceback
import unreal as u

root = pathlib.Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
report = {"unreal": u.SystemLibrary.get_engine_version(), "assets": []}


def verify(ok, text):
    if not ok:
        raise RuntimeError(text)


def check():
    marker = root / "CharacterProbe.marker"
    verify(
        marker.is_file() and marker.read_text().strip() == "Mayak FBX compatibility test",
        "Use an isolated project",
    )
    f = root / "Mayak_Unreal.fbx"
    verify(f.is_file(), "File missing")
    destination = "/Game/MayakCheck"
    verify(not u.EditorAssetLibrary.does_directory_exist(destination), "Probe directory must be new")
    job = u.AssetImportTask()
    for n, v in dict(
        automated=True, replace_existing=False, save=True, destination_path=destination, filename=str(f)
    ).items():
        job.set_editor_property(n, v)
    options = u.FbxImportUI()
    for n, v in dict(
        import_mesh=True,
        import_as_skeletal=True,
        import_animations=True,
        import_textures=False,
        import_materials=True,
        create_physics_asset=False,
        mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH,
        automated_import_should_detect_type=False,
    ).items():
        options.set_editor_property(n, v)
    job.set_editor_property("options", options)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([job])
    paths = u.EditorAssetLibrary.list_assets(destination, recursive=True, include_folder=False)
    report["submitted"] = len(job.get_editor_property("imported_object_paths"))
    models = []
    clips = []
    for path in paths:
        obj = u.EditorAssetLibrary.load_asset(path)
        report["assets"].append([str(path), obj.get_class().get_name()])
        if isinstance(obj, u.SkeletalMesh):
            models.append(obj)
        if isinstance(obj, u.AnimSequence):
            clips.append(obj)
    verify(len(models) == 1 and clips, "Expected SkeletalMesh and animation")
    model = models[0]
    clip = clips[0]
    report["duration"] = clip.get_play_length()
    report["materials"] = len(model.get_editor_property("materials"))
    report["skeleton_match"] = clip.get_editor_property("skeleton") == model.get_editor_property(
        "skeleton"
    )
    report["height_cm"] = float(model.get_bounds().box_extent.z * 2)
    verify(report["skeleton_match"], "Mismatched animation skeleton")
    ext = u.AnimPoseExtensions
    opt = u.AnimPoseEvaluationOptions()
    space = u.AnimPoseSpaces.WORLD
    poses = [ext.get_anim_pose_at_time(clip, report["duration"] * i / 12, opt) for i in range(13)]
    labels = [str(x) for x in ext.get_bone_names(poses[0])]
    report["joints"] = len(labels)
    report["required_labels"] = {
        name: name in labels for name in ("head", "pelvis", "foot_l", "hand_r")
    }
    for name in ("foot_l", "hand_r"):
        points = [ext.get_bone_pose(p, name, space).translation for p in poses]
        report["travel_cm_" + name] = max((p - points[0]).length() for p in points)
    verify(
        125 < report["height_cm"] < 240 and report["materials"] == 9,
        "Unexpected scale or material slots",
    )
    verify(1.2 < report["duration"] < 1.5, "Timing mismatch")
    verify(
        all(report["required_labels"].values())
        and report["travel_cm_foot_l"] > 5
        and report["travel_cm_hand_r"] > 2,
        "Missing motion",
    )
    report["passed"] = True


try:
    check()
except Exception:
    report["error"] = traceback.format_exc()
    u.log_error(report["error"])
finally:
    (root / "CharacterReceipt.json").write_text(json.dumps(report, indent=2), encoding="utf8")
