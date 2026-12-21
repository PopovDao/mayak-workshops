"""Read-only differential tests for the independent layout planner and point suggestions."""

import copy
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

# Embedded Python isolates sys.path from the script location.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import api, sc, pj, grow, spawns, random_ops, gates
import grid


class PlanSuite(unittest.TestCase):
    tested = 0

    def compare(self, doc, target, cases):
        original = api.pack(doc)
        ops = api.pack(cases)
        a = api.plan_many(doc, target, cases, "reference")
        for key in (["python", "rust", "auto"] if api.BINARY.is_file() else ["python", "auto"]):
            b = api.plan_many(doc, target, cases, key)
            self.assertEqual(a["base_hash"], b["base_hash"])
            for i, (left, right) in enumerate(zip(a["variants"], b["variants"], strict=True)):
                self.assertEqual(left, right, (key, i, cases[i]))
            self.assertEqual(api.pack(doc), original)
            self.assertEqual(api.pack(cases), ops)
        PlanSuite.tested += len(cases)
        return a

    def test_core_options(self):
        for key in ("Ink", "Atrium", "AtriumUnity", "AtriumUnreal"):
            _, meta, doc = pj.load(key)
            self.compare(doc, meta["target"], random_ops(doc, 128, len(key) * 8948))
            self.compare(doc, meta["target"], spawns(doc, 64))

    def test_compare_to_existing_command(self):
        _, m, d = pj.load("Atrium")
        ops = gates(16)
        batch = self.compare(d, m["target"], ops)
        for idx, item in enumerate(batch["variants"]):
            old = pj.plan("Atrium", ops[idx])
            self.assertEqual(old["base_hash"], batch["base_hash"])
            self.assertTrue(all(item[k] == old[k] for k in ("new_hash", "diff", "warnings")))
        v = api.plans("Atrium", ops, expected=batch["base_hash"])
        self.assertEqual(v["variants"], batch["variants"])

    def test_error_contract(self):
        _, m, doc = pj.load("Ink")
        rid = doc["items"][0]["id"]

        def change(what):
            return [{"op": "set", "id": rid, "values": what}]

        examples = [
            None,
            [],
            [None],
            {},
            [{}],
            ["bad"],
            [{"op": "other"}],
            [{"op": "remove", "id": rid}],
            [{"op": "set", "id": "NotHere", "values": {"yaw": 0}}],
            [{"op": "clone", "id": rid, "as": "QQ"}],
            [{"op": "add", "id": "NEW", "kind": "box"}],
            [{"op": "scene", "values": {"theme": "night", "movement": {"speed": 4.8}}}],
            [{"op": "scene", "values": {"movement": True}}],
            [{"op": "clone", "id": "Pier", "as": "pier"}],
            [{"op": "add", "id": "CON", "kind": "box"}],
            [
                {"op": "add", "id": "Hello", "kind": "box", "values": {"solid": False}},
                {"op": "remove", "id": "Hello"},
            ],
            [{"op": "set", "id": "Dock", "values": {"position": [4, 1, 0]}}] * 257,
        ]
        examples.extend(
            change(x)
            for x in [
                {},
                {"asset": "x"},
                {"kind": "lamp"},
                {"solid": True},
                {"solid": 1},
                {"solid": None},
                {"color": "aaZZaa"},
                {"color": "123456"},
                {"color": False},
                {"yaw": -360.001},
                {"yaw": True},
                {"position": [0, 0, 0.01]},
                {"position": [0, 0, 0]},
                {"position": [0, 0]},
                {"position": [0, 2001, 0]},
                {"position": [0, False, 0]},
                {"size": [0, 0, 0]},
                {"size": [1, 1500.1, 2]},
                {"size": [1, 1, 0.015]},
            ]
        )
        examples.append(change({"yaw": 365}) + change({"yaw": 240}))
        self.compare(doc, m["target"], examples)
        for args in ([], [[]] * 257):
            with self.assertRaises(sc.StudioError):
                api.plan_many(doc, m["target"], args)
        with self.assertRaises(sc.StudioError):
            api.plans("Ink", examples, expected="expired")
        with self.assertRaises(sc.StudioError):
            grid.project_grid("Ink", expected="expired")

    def test_numerical_edges(self):
        for key in ("Atrium", "Ink"):
            _, meta, page = pj.load(key)
            scene = copy.deepcopy(page)
            scene["title"] = "Lighthouse - multilingual test" + " · café 🍃"
            point = scene["items"][0]
            scene["items"] = [point, sc.part("box", "X", [0.0, 0.0, 0.0], [1.0, 1.0, 1.0])]
            cases = []
            for rot in [0.0, -0.0, -90, 90, 180, 270, 360, -360, 45.2]:
                for v in [-1.7, -0.71, -0.0, 0.485, 0.71, 1e-9, 2.5e-5]:
                    for n in (math.nextafter(v, -math.inf), v, math.nextafter(v, math.inf)):
                        cases.append(
                            [
                                {
                                    "op": "set",
                                    "id": point["id"],
                                    "values": {"position": [n, n, 0], "yaw": -0.0},
                                },
                                {"op": "set", "id": "X", "values": {"yaw": rot}},
                            ]
                        )
            self.compare(scene, meta["target"], cases)
            with self.assertRaises(sc.StudioError):
                api.plan_many(
                    scene,
                    meta["target"],
                    [[{"op": "set", "id": "X", "values": {"yaw": 10}}]],
                    expected="old",
                )

    def test_big(self):
        _, _, d = pj.load("Atrium")
        doc = grow(d, 500)
        self.compare(doc, "godot3d", gates(32) + spawns(doc, 40) + random_ops(doc, 48, 79002))
        self.compare(doc, "godot3d", [[{"op": "add", "kind": "box", "id": "ExtraPost"}]])

    def test_declines_on_schema_change(self):
        _, m, d = pj.load("Atrium")
        row = gates(10)
        with patch.object(api, "SAME", False):
            self.assertEqual(api.plan_many(d, m["target"], row)["backend"], "reference")
        with tempfile.TemporaryDirectory() as folder:
            opts = api.plan_many(d, m["target"], row, "auto", binary=Path(folder) / "_native.pyd")
            self.assertEqual(opts["backend"], "python")
            self.assertTrue(opts["fallback"])

    def test_grid(self):
        for key in ("Ink", "Atrium", "AtriumUnity", "AtriumUnreal"):
            _, meta, d = pj.load(key)
            plans = []
            for backend in (["reference", "python", "rust"] if api.BINARY.is_file() else ["reference", "python", "auto"]):
                report = grid.preview(d, meta["target"], backend=backend)
                self.assertGreater(report["counts"]["clear"], 0)
                self.assertGreater(report["counts"]["block"], 0)
                self.assertEqual(len(report["rows"]), sum(report["counts"].values()))
                self.assertLessEqual(len(report["rows"]), 256)
                self.assertEqual(
                    len(report["rows"]), len({tuple(t["position"]) for t in report["rows"]})
                )
                plans.append(report["rows"])
            self.assertTrue(plans[0] == plans[1] == plans[2])
            for view in ([0, 1], [-2, 2, 5, 4], [2, 1, -5, 5], [0, 1, False, 0], [-9011, -9000, 0, 1]):
                with self.assertRaises(sc.StudioError):
                    grid.preview(d, meta["target"], view)
        _, m, doc = pj.load("Atrium")
        d = copy.deepcopy(doc)
        d["items"] = d["items"][:2]
        d["items"].append(sc.part("box", "Ceiling", [0, 1.6, 0], [4, 0.2, 4]))
        support = grid.Support(d, m["target"])
        self.assertEqual(support.test([0, 0.02, 0]), ("block", "Ceiling"))
        self.assertEqual(support.test([0, 0.02, -5])[0], "clear")
        self.assertEqual(support.test([11.92, 0.02, -5])[0], "gap")
        self.assertEqual(support.test([0.0, 1.9, -5])[0], "gap")


if __name__ == "__main__":
    suite = unittest.main(verbosity=2, exit=False)
    print("MAYAK LAYOUT", PlanSuite.tested, "candidates x 3 modes against the original")
    raise SystemExit(0 if suite.result.wasSuccessful() else 1)
