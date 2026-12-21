"""Deterministic sets used to measure sparse layout edits, in metres."""

import copy
import random
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import plans as api  # re-exported for tests

__all__ = ["api", "sc", "pj", "grow", "spawns", "gates", "random_ops"]
from plans import sc, pj, ROOT


def grow(scene, n):
    edited = copy.deepcopy(scene)
    box = next(x for x in scene["items"] if x["kind"] == "box")
    while len(edited["items"]) < n:
        i = len(edited["items"])
        p = copy.deepcopy(box)
        p["id"] = "Extra_" + str(i)
        p["position"] = [i % 22 - 10, 0.2, 0 if scene["dimension"] == "2d" else i // 22]
        edited["items"].append(p)
    return sc.validate(edited)


def gates(n):
    source = sc.read(ROOT / "Examples/widen.json")
    result = []
    for i in range(n):
        half = 2.1 + 2.4 * (i / max(n - 1, 1))
        row = copy.deepcopy(source)
        for act in row:
            v = act["values"]
            if "position" in v:
                v["position"][0] = round(half * (1 if v["position"][0] > 0 else -1), 5)
            if "size" in v:
                v["size"][0] = round(v["size"][0] + (half - 3.55) * 2, 5)
        result.append(row)
    return result


def spawns(doc, n):
    point = next(item["id"] for item in doc["items"] if item["kind"] == "spawn")
    return [
        [
            {
                "op": "set",
                "id": point,
                "values": {
                    "position": [
                        (i % 16 - 8) * 0.85,
                        0.02,
                        0 if doc["dimension"] == "2d" else round(-5.6 + (i // 16) * 1.63, 4),
                    ]
                },
            }
        ]
        for i in range(n)
    ]


def random_ops(doc, n, seed):
    r = random.Random(seed)
    valid = []
    for _ in range(n):
        count = r.choice([1, 2, 4, 7, 8, 11, 1, 3, 1, 2])
        group = []
        for item in r.sample(doc["items"], min(count, len(doc["items"]))):
            pos = [
                r.uniform(-25, 25),
                r.uniform(-0.2, 1),
                r.uniform(-20, 20) if doc["dimension"] == "3d" else 0,
            ]
            size = [r.choice([0.015, 0.7, 1, 1.0, 50.3, 1500]) for k in range(3)]
            changes = {
                "position": pos,
                "size": size,
                "yaw": r.choice([-360, -90, 0.0, -0.0, 90, 160.4, 360, r.uniform(-360, 360)]),
                "color": "%06X" % r.randrange(2**24),
            }
            if item["kind"] in ("box", "pillar"):
                changes["solid"] = r.choice([True, False])
            params = {k: changes[k] for k in r.sample(list(changes), r.randint(1, len(changes)))}
            group.append({"op": "set", "id": item["id"], "values": params})
        valid.append(group)
    return valid
