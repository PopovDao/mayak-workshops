"""Local fixture checks. These tests do not start or contact Twinmotion."""
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "studio"))
import twinmotion as tm


class Fixture:
    def __init__(self, names, imports=0):
        self.names = names
        self.imports = imports
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def use(self, name, **args):
        self.calls.append(name)
        if name == "ListDialogs":
            return {}
        if name == "ListImportItems":
            return {"totalCount": self.imports, "items": []}
        if name == "ListSceneObjects":
            return {"items": [{"name": n} for n in self.names], "totalCount":len(self.names)}
        raise AssertionError(name)


class Review(unittest.TestCase):
    def test_starter(self):
        for items, imports, fresh in [
                ([], 0, True), (list(tm.DEFAULTS), 0, True),
                (["Stone wall"], 0, False), ([], 1, False),
                (["Starting Ground","Starting Ground"], 0, False)]:
            self.assertEqual(tm.inspect(Fixture(items,imports))[0]["starter"], fresh)

    def test_verify_generated_file(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(tm.pj, "BASE", Path(temp)):
            job = Path(temp) / "Builds" / "Example"
            job.mkdir(parents=True)
            path = job / "Layout.glb"
            path.write_bytes(b"test fixture")
            proof = {"run": "one", "static_meshes": 72, "export_verify": {"ok": True},
                     "geometry_check": "PASS", "glb_sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
            (job / "Layout.json").write_text(json.dumps(proof),"utf8")
            (job / "request.json").write_text(json.dumps({"run":"one"}),"utf8")
            self.assertEqual(tm.validate_job(path)[1],72)
            path.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                tm.validate_job(path)
            with self.assertRaises(ValueError):
                tm.validate_job(Path(temp)/"Layout.glb")

    def test_never_clear_the_active_document(self):
        fixture = Fixture(["Object"])
        with patch.object(tm, "Twinmotion", return_value=fixture), \
             patch.object(tm, "validate_job", return_value=(Path("Layout.glb"), 72)):
            with self.assertRaisesRegex(ValueError, "starter"):
                tm.review(Path("Layout.glb"),apply=True)
        self.assertFalse(set(fixture.calls) - tm.READ)
        self.assertFalse({"NewProject","OpenProject","SaveProject","DeleteObjects"} & tm.WRITE)

    def test_no_arbitrary_calls(self):
        client = tm.Twinmotion()
        with self.assertRaises(ValueError):
            client.use("DeleteObjects")

    def test_camera(self):
        info = {"boundsCenterMeters":dict(x=0,y=-3,z=2.85),
                "boundsSizeMeters":dict(x=24,y=28,z=7.3)}
        pose = tm.camera_for(info)
        self.assertGreater(pose["locationMeters"]["y"],11)
        info["boundsCenterMeters"]["x"] = math.inf
        with self.assertRaises(ValueError):
            tm.camera_for(info)

    def test_unexpected_server(self):
        with patch.object(tm.Twinmotion, "_send", return_value={"serverInfo":{"name":"unknown"}}):
            with self.assertRaises(ValueError):
                with tm.Twinmotion():
                    self.fail("Server must be verified")


if __name__ == "__main__":
    unittest.main()
