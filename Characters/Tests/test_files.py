"""Self-contained contract and differential tests. No personal assets, editors or network."""

from __future__ import annotations
from pathlib import Path
import json
import random
import struct
import sys
import tempfile
import unittest
import hashlib
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import check
import derive
import kernel
import model
import motion
import looks

U8 = 5121
U16 = 5123
U32 = 5125
F32 = 5126
FMT = {U8: "B", U16: "H", U32: "I", F32: "f"}
MAX = {U8: 255, U16: 65535, F32: 1.0}


def fixture(dest, wtype=F32, jtype=U8, itype=U16, sets=1, mutation=None, alter=None):
    """Emit interleaved rows and packed triangle indices in an embedded GLB."""
    doc = {
        "asset": {"version": "2.0", "copyright": "Test model"},
        "scene": 0,
        "scenes": [{"nodes": [0, 1]}],
        "nodes": [{"mesh": 0, "skin": 0}, {"name": "Hips", "children": [2]}, {"name": "Child"}],
        "skins": [{"joints": [1, 2]}],
        "accessors": [],
        "bufferViews": [],
        "meshes": [{"primitives": [{"attributes": {}}]}],
    }
    primitive = doc["meshes"][0]["primitives"][0]
    fmt = "<3f" + ("4" + FMT[jtype] + "4" + FMT[wtype]) * sets
    stride = struct.calcsize(fmt)
    binary = bytearray()
    for i, (x, y, z) in enumerate([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]):
        row = [x, y, z]
        for k in range(sets):
            weights = [MAX[wtype], 0, 0, 0] if not k else [0] * 4
            if mutation and i == 0:
                if mutation == "nan":
                    row[0] = float("nan")
                if mutation == "infinite":
                    weights[0] = float("inf")
                if mutation == "negative":
                    weights[:2] = [-0.05, 1.05]
                if mutation == "zero":
                    weights = [0] * 4
                if mutation == "partial":
                    weights[0] = 0.97
                if mutation == "ok-sum":
                    weights[0] = 0.995
                if mutation == "eight":
                    weights = [0.125] * 4
            row.extend([8 if mutation == "joint" and i == 1 else 0, 1, 0, 1])
            row.extend(weights)
        binary.extend(struct.pack(fmt, *row))
    assert len(binary) == stride * 3
    doc["bufferViews"].append({"buffer": 0, "byteLength": len(binary), "byteStride": stride})

    def accessor(ty, component, off, view=0):
        a = {"type": ty, "count": 3, "componentType": component, "byteOffset": off, "bufferView": view}
        doc["accessors"].append(a)
        return len(doc["accessors"]) - 1

    attrs = primitive["attributes"]
    attrs["POSITION"] = accessor("VEC3", F32, 0)
    off = 12
    for k in range(sets):
        attrs["JOINTS_" + str(k)] = accessor("VEC4", jtype, off)
        off += 4 * model.COMPONENT[jtype]
        attrs["WEIGHTS_" + str(k)] = accessor("VEC4", wtype, off)
        if wtype != F32:
            doc["accessors"][-1]["normalized"] = True
        off += 4 * model.COMPONENT[wtype]
    ix = struct.pack("<3" + FMT[itype], 0, 1, 3 if mutation == "index" else 2)
    doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(ix)})
    binary.extend(ix)
    primitive["indices"] = accessor("SCALAR", itype, 0, 1)
    doc["buffers"] = [{"byteLength": len(binary)}]
    binary.extend(b"\x00" * (-len(binary) % 4))
    if alter:
        alter(doc)
    derive.write_new(dest, doc, binary)
    return dest


class Contract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Mayak_")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "Sample folder with spaces"
        self.root.mkdir()
        self.base = derive.LIBRARY / "Warden.glb"
        self.motion = derive.LIBRARY / "Warden-Motion.glb"

    def group(self):
        folder = self.root / str(len(list(self.root.iterdir())))
        folder.mkdir()
        return folder

    def compare(self, files):
        baseline = check.inspect_files(files, "python")["models"]
        if check.NATIVE.is_file():
            accelerated = check.inspect_files(files, "rust")["models"]
            self.assertEqual(baseline, accelerated)
        return baseline

    def test_preview_revision(self):
        import workshop

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "hero.glb"
            path.write_bytes((ROOT / "Library/Warden.glb").read_bytes())
            snap = workshop.detail(path)
            self.assertTrue(snap["version"] and snap["signature"])
            path.write_bytes((ROOT / "Library/Warden-Motion.glb").read_bytes())
            for op in ["export", "validate", "package"]:
                value = workshop.api({"action": op, "path": str(path), "version": snap["version"]})
                self.assertFalse(value["ok"])
                self.assertIn("changed", value["error"])

    def test_packed_and_interleaved(self):
        cases = []
        for w in (U8, U16, F32):
            for j in (U8, U16):
                for ix in (U8, U16, U32):
                    for levels in (1, 2, 4):
                        cases.append(
                            fixture(self.root / f"{w}-{j}-{ix}-{levels}.glb", w, j, ix, levels)
                        )
        rows = self.compare(cases)
        self.assertEqual(len(rows), 54)
        self.assertTrue(all(d["readable"] and d["details"]["max_influences"] == 1 for d in rows))

    def test_bad_numbers(self):
        bad = {
            "nan": "bad_positions",
            "joint": "bad_joints",
            "index": "bad_indices",
            "zero": "no_influence",
            "infinite": "bad_weights",
            "negative": "bad_weights",
            "partial": "sum_mismatch",
            "eight": "over_four",
            "ok-sum": None,
        }
        cases = [
            fixture(self.root / (key + ".glb"), mutation=key, sets=2 if key == "eight" else 1)
            for key in bad
        ]
        for (key, field), row in zip(bad.items(), self.compare(cases)):
            if field:
                self.assertEqual(row["details"][field], 1, key)
            else:
                self.assertFalse(row["details"]["sum_mismatch"])
            self.assertEqual(row["readable"], key in ("partial", "eight", "ok-sum"))

    def test_static_or_missing(self):
        a = fixture(self.root / "static.glb", sets=0, alter=lambda d: d["nodes"][0].pop("skin"))
        b = fixture(self.root / "bound.glb", sets=0)
        c = fixture(self.root / "orphan.glb", alter=lambda d: d["nodes"][0].pop("skin"))
        rows = self.compare([a, b, c])
        self.assertTrue(rows[0]["readable"])
        self.assertEqual(rows[1]["details"]["missing_weights"], 3)
        self.assertEqual(rows[2]["details"]["missing_skin"], 3)

    def test_unsafe_or_unsupported(self):
        corruptions = [
            lambda d: d["buffers"][0].update(uri="data:external"),
            lambda d: d.update(images=[{"uri": "texture.png"}]),
            lambda d: d["nodes"][2].update(children=[1]),
            lambda d: d["skins"][0].update(joints=[1, 1]),
            lambda d: d["bufferViews"][0].update(byteLength=9999),
            lambda d: d["bufferViews"][0].update(byteStride=13),
            lambda d: d["accessors"][1].update(count=7),
            lambda d: d["accessors"][0].update(sparse={}),
            lambda d: d["accessors"][0].update(byteOffset=17),
            lambda d: d.update(extensionsRequired=["KHR_draco_mesh_compression"]),
            lambda d: d["meshes"][0]["primitives"][0]["attributes"].pop("WEIGHTS_0"),
            lambda d: d["nodes"][0].update(mesh=-1),
        ]
        for i, f in enumerate(corruptions):
            path = fixture(self.root / f"corrupt-{i}.glb", alter=f)
            with self.assertRaises(ValueError, msg=str(i)):
                model.prepare(path)
        path = fixture(self.root / "short.glb")
        path.write_bytes(path.read_bytes()[:-4])
        with self.assertRaises(ValueError):
            model.prepare(path)
        with self.assertRaises(ValueError):
            check.inspect_files([])
        with self.assertRaises(ValueError):
            check.inspect_files([path] * 65)

    def test_random_chunks(self):
        path = fixture(self.root / "seed.glb", sets=2)
        initial = path.read_bytes()
        _, _, offset, length, _ = model.read_model(path)
        rng = random.Random(772)
        for batch in range(6):
            paths = []
            for i in range(50):
                p = self.root / f"m_{batch}_{i}.glb"
                blob = bytearray(initial)
                for _ in range(1 + rng.randrange(7)):
                    blob[offset + rng.randrange(length)] = rng.randrange(256)
                p.write_bytes(blob)
                paths.append(p)
            self.assertEqual(len(self.compare(paths)), 50)

    def test_fallback(self):
        result = check.inspect_files([self.base], "auto", self.root / "missing.pyd")
        self.assertEqual(result["backend"], "python")
        self.assertTrue(result["fallback"])
        with patch.object(check, "load_scanner", return_value=lambda s: "{}"):
            result = check.inspect_files([self.base], "auto", self.base)
            self.assertEqual(result["backend"], "python")
            self.assertIn("version", result["fallback"])
        tiny = fixture(self.root / "small.glb")
        self.assertEqual(check.inspect_files([tiny])["backend"], "python")
        with self.assertRaises(ValueError):
            check.inspect_files([tiny], "unknown")

    def test_kernel_contract(self):
        path = fixture(self.root / "temp.glb")
        spec = model.prepare(path)[1]
        path.write_bytes(path.read_bytes()[:-1])
        values = [
            "",
            "{}",
            "[]",
            '"bad"',
            '{"schema":1,"jobs":[]}',
            json.dumps({"schema": 1, "jobs": [spec]}),
        ]
        for plan in values:
            self.assertEqual(kernel.scan(plan), "invalid")
            if check.NATIVE.is_file():
                self.assertEqual(check.load_scanner(check.NATIVE)(plan), "invalid")

    def test_roundtrip_profiles(self):
        before = hashlib.sha256(self.motion.read_bytes()).hexdigest()
        status = check.inspect_files([self.motion])["models"][0]
        p = self.motion
        doc, blob, _ = derive.read_checked(p)
        for name in ("godot", "ue5", "mixamo"):
            out = derive.export_copy(p, name, folder=self.group())
            p = Path(out["path"])
            new, binary, view = derive.read_checked(p)
            self.assertEqual(binary, blob)
            for k in ["meshes", "skins", "accessors", "animations", "asset", "bufferViews"]:
                self.assertEqual(doc[k], new[k])
            self.assertEqual(view["clips"], status["clips"])
            self.assertEqual(view["compat"]["profile"], name)
        self.assertEqual(doc, new)
        self.assertEqual(before, hashlib.sha256(self.motion.read_bytes()).hexdigest())

    def test_real_motion(self):
        info = motion.read_bank()
        self.assertEqual(len(info["clips"]), 12)
        out = derive.export_copy(self.base, "godot", ["Walk", "Cast"], folder=self.group())
        p = Path(out["path"])
        doc, blob, meta = derive.read_checked(p)
        src, orig, _ = derive.read_checked(self.base)
        self.assertEqual(blob[: len(orig)], orig)
        self.assertEqual(src["asset"], doc["asset"])
        self.assertEqual([c["name"] for c in meta["clips"]], ["Mayak_Walk", "Mayak_Cast"])
        self.assertAlmostEqual(meta["clips"][0]["duration"], 4 / 3, 3)
        for c in doc["animations"]:
            self.assertEqual(len(c["channels"]), 23)
        for failed in (["Unknown"], ["Walk"], ["Jog", "Jog"]):
            with self.assertRaises(ValueError):
                derive.export_copy(p, "ue5", failed, folder=self.group())
        with self.assertRaises(ValueError):
            derive.export_copy(p, "godot", folder=self.group())
        with self.assertRaises(ValueError):
            derive.export_copy(p, "soma", folder=self.group())
        with self.assertRaises(ValueError):
            derive.export_copy(fixture(self.root / "other.glb"), "godot", folder=self.group())

    def test_protection(self):
        doc, blob, info = derive.read_checked(self.base)
        _, ids = model.skeleton(doc)
        self.assertEqual(len(ids), 52)
        nodes = doc["nodes"]
        l, r = ids["hand_l"], ids["hand_r"]
        nodes[l]["name"], nodes[r]["name"] = nodes[r]["name"], nodes[l]["name"]
        public = self.root / "wrong-links.glb"
        derive.write_new(public, doc, blob)
        self.assertFalse(model.prepare(public)[0]["compat"]["available"])
        with self.assertRaises(ValueError):
            derive.export_copy(public, "godot", folder=self.group())
        self.assertFalse(info["clips"])
        folder = self.group()
        path = folder / "Character-godot.glb"
        path.write_bytes(b"Must not be replaced")
        with self.assertRaises(ValueError):
            derive.export_copy(self.base, "godot", folder=folder)
        self.assertEqual(path.read_bytes(), b"Must not be replaced")

    def test_palettes(self):
        hashes = set()
        for key in ("tide", "ember", "frost"):
            result = looks.variant(key, True, folder=self.group())
            hashes.add(result["bin_sha256"])
            self.assertEqual(len(result["info"]["clips"]), 12)
        self.assertEqual(len(hashes), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
