"""Calibration oracle for canonical *already validated* scene batches, never untrusted data."""

import hashlib
import json
import math


def assess(packet: str) -> str:
    try:
        d = json.loads(packet)
        if type(d) is not dict or d.get("schema") != 1:
            return "invalid"
        doc = d["base"]
        dim2 = doc["dimension"] == "2d"
        original = doc["items"]
        spawn = next(n for n, i in enumerate(original) if i["kind"] == "spawn")
        rows = []
        for changes in d["rows"]:
            items = original.copy()
            for n, obj in changes:
                if type(n) is not int or not 0 <= n < len(items):
                    return "invalid"
                items[n] = obj
            center = items[spawn]["position"]
            hits = []
            for idx, item in enumerate(items):
                if not item["solid"]:
                    continue
                x, y, z = (a - b for a, b in zip(center, item["position"]))
                w, h, depth = item["size"]
                angle = math.radians(item["yaw"])
                c, s = math.cos(angle), math.sin(angle)
                if dim2:
                    x, y = x * c - y * s, x * s + y * c
                else:
                    x, z = x * c - z * s, x * s + z * c
                if (
                    abs(x) < w / 2 + 0.21
                    and (dim2 or abs(z) < depth / 2 + 0.21)
                    and -h / 2 - 1.2 < y < h / 2 - 0.015
                ):
                    hits.append(idx)
            data = json.dumps(
                {**doc, "items": items},
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
                sort_keys=True,
            )
            rows.append([hashlib.sha256(data.encode("utf8")).hexdigest(), hits])
        return json.dumps(rows, separators=(",", ":"))
    except (
        ValueError,
        IndexError,
        UnicodeError,
        TypeError,
        KeyError,
        StopIteration,
        OverflowError,
        RecursionError,
    ):
        return "invalid"
