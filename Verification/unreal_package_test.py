"""Offline checks for the Unreal staging contract. Does not start or require Unreal."""
from pathlib import Path
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "studio"))
import projects as pj
import unreal_export as ex


def must_fail(fn, message):
    try:
        fn()
    except ValueError as error:
        if message not in str(error):
            raise
    else:
        raise AssertionError("Expected a refusal about " + message)


def main():
    template = ROOT / "Templates/unreal"
    with tempfile.TemporaryDirectory(prefix="mayak-stage-") as folder:
        root = Path(folder).resolve()
        project = root / "Sample"
        level = "/Game/Mayak/Maps/Workshop_1234567abcde"
        receipt = project / "MayakBuilt.json"
        material = "Content/Mayak/Materials/"
        scene = project / "Content/MayakSource/scene.json"
        pj.save(scene, {"name":"Test input"})
        descriptor = project / "Mayak.uproject"
        original = pj.read(template / descriptor.name)
        pj.save(descriptor, original)
        base = {"level":level, "source_file_hash":pj.filehash(scene), "warnings":[]}
        pj.save(receipt, base)
        for name in ["Content/" + level[6:] + ".umap", material + "M_MayakTintV1.uasset",
                     material + "MI_Mayak_1257AF.uasset", material + "Unrelated.uasset",
                     "Content/Mayak/Maps/Other.umap","Config/DefaultGame.ini",
                     "Content/Python/init_unreal.py", "Saved/Logs/ED.log"]:
            pj.save(project / name, "fixture")
        inputs = lambda: ex.inputs(project, template)
        assert inputs()[0] == level
        picked, assets, evidence = inputs()
        assert len(assets) == 3 and len(evidence) == 3
        before = {p:pj.filehash(p) for p in project.rglob("*") if p.is_file()}
        copy = root / "Work"
        ex.stage(project, copy, template, level, assets, before)
        selected = {p.relative_to(copy).as_posix() for p in copy.rglob("*") if p.is_file()}
        assert selected == {p.relative_to(project).as_posix() for p in assets} | {
            "Mayak.uproject", "Config/DefaultGame.ini", "Config/DefaultEngine.ini", "Config/DefaultInput.ini"}
        cfg = (copy / "Config/DefaultEngine.ini").read_text("utf8")
        assert cfg.count(picked + ".Workshop_1234567abcde") == 2
        assert "r.PSOPrecache.ProxyCreationStrategy=0" in cfg
        assert "EnhancedPlayerInput" in (copy / "Config/DefaultInput.ini").read_text("utf8")
        assert (copy / "Config/DefaultGame.ini").read_bytes() == (template / "Config/DefaultGame.ini").read_bytes()
        assert all(pj.filehash(p) == expected for p, expected in before.items())
        for changes, error in [({"level":"../outside.umap"}, "create a .umap"),
                               ({"level":level + " "}, "create a .umap"),
                               ({"warnings":["material"]}, "warnings"),
                               ({"source_file_hash":"stale"}, "layout changed")]:
            pj.save(receipt, dict(base, **changes))
            must_fail(inputs, error)
        pj.save(receipt, base)
        pj.save(descriptor, dict(original, Modules=[{"Name":"Custom"}]))
        must_fail(inputs, "standard Mayak")
        pj.save(descriptor, original)
        pj.save(assets[0], "changed")
        must_fail(lambda: ex.stage(project,root / "Other",template,level,assets,before),"changed while staging")
        def sky(*args):
            return 'MAYAK_FRAME_CHECK {"detail_detected":false}'
        must_fail(lambda: ex.frame_check("Start.png", None, root, sky), "Very little detail")
        must_fail(lambda: ex.frame_check("Start.png", None, root, lambda *a:""), "Could not measure")
    print("PASS Unreal package selection, settings, source preservation and eight refusal cases")


if __name__ == "__main__":
    main()
