"""Conservative start suggestions at the current level. No writes to game projects."""

from __future__ import annotations
# Embeddable Python does not add the script directory to sys.path.
import sys as _sys
from pathlib import Path as _Path
if __name__ == "__main__":
    _sys.path.insert(0, str(_Path(__file__).resolve().parent))

import base64
import json
import math
import re
import sys
import time
from plans import pj, sc, plan_many, ROOT


def body(doc, point, target):
    w, h, _ = point["size"]
    if doc["dimension"] == "2d":
        h = max(6 / 64, min(550 / 64, h))
        radius = min(h * 0.4, w * 0.42)
    elif target == "unity":
        radius = min(h * 0.4, w * 0.44)
    elif target == "unreal":
        radius = max(0.42, w * 0.5)
        h = max(1.92, h)
    else:
        h = min(6, max(0.2, h))
        radius = min(h * 0.41, w * 0.43)
    return radius + 0.025, h + 0.025


class Support:
    """The template colliders are approximated conservatively; the editor remains authoritative."""

    def __init__(self, doc, target):
        self.flat = doc["dimension"] == "2d"
        self.spawn = next(q for q in doc["items"] if q["kind"] == "spawn")
        self.r, self.h = body(doc, self.spawn, target)
        self.floors = []
        self.blocks = []
        for e in doc["items"]:
            if not e["solid"]:
                continue
            w, h, d = e["size"]
            x, y, z = e["position"]
            angle = math.radians(e["yaw"])
            c, s = math.cos(angle), math.sin(angle)
            if e["kind"] == "box" and (not self.flat or abs(s) < 1e-10):
                self.floors.append((x, y + h / 2, z, w / 2, d / 2, c, s, e["id"]))
            self.blocks.append((x, y, z, w / 2, h / 2, d / 2, c, s, e["kind"], e["id"]))

    def heights(self, x, low, high):
        values = {
            round(top + 0.03, 4)
            for a, top, _, half, _, _, _, _ in self.floors
            if abs(x - a) <= half and low <= top + 0.03 <= high
        }
        return sorted(values, key=lambda y: abs(y - self.spawn["position"][1]))

    def test(self, pos):
        x, y, z = pos
        r = self.r
        h = self.h
        floor = ""
        for a, top, b, w, d, c, s, name in self.floors:
            if not -0.000001 <= y - top <= 0.15:
                continue
            if self.flat:
                if abs(x - a) + r <= w:
                    floor = name
                    break
            elif abs((x - a) * c - (z - b) * s) + r <= w and abs((x - a) * s + (z - b) * c) + r <= d:
                floor = name
                break
        if not floor:
            return "gap", ""
        for a, b, e, w, v, d, c, s, kind, name in self.blocks:
            if self.flat:
                dx = x - a
                dy = y + h * 0.5 - b
                # Project the actor's upright rectangle onto all four separating axes.
                if abs(dx) >= r + w * abs(c) + v * abs(s) or abs(dy) >= h * 0.5 + w * abs(s) + v * abs(
                    c
                ):
                    continue
                if abs(dx * c - dy * s) >= w + r * abs(c) + h * 0.5 * abs(s):
                    continue
                if abs(dx * s + dy * c) >= v + r * abs(s) + h * 0.5 * abs(c):
                    continue
            else:
                if b + v <= y or b - v >= y + h:
                    continue
                dx = x - a
                dz = z - e
                if kind == "pillar":
                    if dx * dx + dz * dz >= (w + r) ** 2:
                        continue
                elif abs(dx * c - dz * s) >= w + r or abs(dx * s + dz * c) >= d + r:
                    continue
            return "block", name
        return "clear", floor


def view_bounds(doc):
    side = 1 if doc["dimension"] == "2d" else 2
    rows = [e for e in doc["items"] if e["solid"] or e["kind"] == "spawn"]
    values = []
    for axis in [0, side]:
        low = min(e["position"][axis] - e["size"][axis] / 2 for e in rows)
        high = max(e["position"][axis] + e["size"][axis] / 2 for e in rows)
        mid = (low + high) / 2
        half = max(1, (high - low) * 0.52)
        values.extend([mid - half, mid + half])
    return values


def positions(view, floors, snap):
    sc.require(
        type(view) is list and len(view) == 4 and all(sc.numeric(x, -1e6, 1e6) for x in view),
        "Expected [min_x, max_x, min_y_or_z, max_y_or_z]",
    )
    x0, x1, z0, z1 = view
    sc.require(x0 < x1 and z0 < z1, "View extent must be positive")
    y = floors.spawn["position"][1]

    def axis(lo, hi, n):
        for i in range(n):
            v = lo + (hi - lo) * (i + 0.5) / n
            if snap:
                v = round(v * 4) / 4
            if lo <= v <= hi and -2000 <= v <= 2000:
                yield round(v, 4)

    result = []
    if floors.flat:
        groups = []
        for x in dict.fromkeys(axis(x0, x1, 46)):
            ys = floors.heights(x, max(-2000, z0), min(2000, z1))
            if not ys and z0 <= y <= z1:
                ys = [y]
            groups.append([[x, v, 0] for v in ys])
        for i in range(6):
            result.extend(g[i] for g in groups if len(g) > i)
    else:
        result = [
            [x, y, z] for z in dict.fromkeys(axis(z0, z1, 12)) for x in dict.fromkeys(axis(x0, x1, 16))
        ]
    return result[:256]


def preview(doc, target, view=None, snap=True, backend="auto"):
    start = time.perf_counter()
    sc.validate(doc, target)
    support = Support(doc, target)
    cells = positions(view if view is not None else view_bounds(doc), support, snap)
    sc.require(cells, "Move the view inside the scene or zoom out.")
    spawn = support.spawn
    variants = [[{"op": "set", "id": spawn["id"], "values": {"position": p}}] for p in cells]
    result = plan_many(doc, target, variants, backend)
    counts = {"clear": 0, "block": 0, "gap": 0}
    rows = []
    for p, check in zip(cells, result["variants"], strict=True):
        sc.require(check["ok"], "Invalid start position")
        if check["warnings"]:
            state, name = "block", check["warnings"][0].removeprefix("Check the spawn point near ")
        else:
            state, name = support.test(p)
        counts[state] += 1
        rows.append({"position": p, "state": state, "object": name})
    return {
        "rows": rows,
        "counts": counts,
        "spawn": spawn["id"],
        "backend": result["backend"],
        "fallback": result["fallback"],
        "height": spawn["position"][1],
        "radius": round(support.r, 4),
        "body": round(support.h, 4),
        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
        "flat": support.flat,
    }


def project_grid(name, ops=None, expected=None, view=None, snap=True):
    _, meta, source = pj.load(name)
    base = sc.digest(source)
    sc.require(expected is None or expected == base, "The project changed. Reopen the plan.")
    doc = sc.apply(source, ops) if ops else source
    report = preview(doc, meta["target"], view, snap)
    sc.require(sc.digest(pj.load(name)[2]) == base, "The saved scene changed while checking positions.")
    return {"project": name, "base_hash": base, **report}


def main():
    try:
        sc.require(len(sys.argv) == 3 and sys.argv[1] == "--api", "Use the workshops or MCP")
        arg = sys.argv[2]
        if arg.startswith("@"):
            token = arg[1:]
            sc.require(re.fullmatch("[0-9]+_[0-9]+", token), "Invalid request")
            request = sc.read(ROOT / "Cache/Inbox" / (token + ".json"))
        else:
            request = json.loads(base64.b64decode(arg, validate=True))
        sc.require(request.get("action") == "spawn-grid", "Invalid action")
        report = project_grid(
            request["name"], request["ops"], request["expected"], request["view"], request["snap"]
        )
        print(
            json.dumps(
                {"ok": True, "data": report}, ensure_ascii=True, separators=(",", ":"), allow_nan=False
            )
        )
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)[:500]}, ensure_ascii=True))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
