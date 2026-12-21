"""Reference byte scanner. Input is a serialized plan built by model.prepare."""

import json
import os
from math import isfinite
from struct import Struct

FIELDS = (
    "bad_positions",
    "bad_indices",
    "bad_joints",
    "bad_weights",
    "no_influence",
    "sum_mismatch",
    "over_four",
    "max_influences",
    "missing_skin",
    "missing_weights",
)
TYPES = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}
DENOM = {5121: 255.0, 5123: 65535.0, 5126: 1.0}


def _rows(file, layout, num, arity):
    offset, stride, ty = layout
    fmt = Struct("<" + str(arity) + TYPES[ty])
    size = stride * (num - 1) + fmt.size
    file.seek(offset)
    data = file.read(size)
    if len(data) != size:
        raise ValueError("File changed during inspection")
    if stride == fmt.size:
        return fmt.iter_unpack(data)
    return (fmt.unpack_from(data, k * stride) for k in range(num))


def _vertices(spec):
    stats = {k: 0 for k in FIELDS}
    with open(spec["path"], "rb") as f:
        if os.fstat(f.fileno()).st_size != spec["size"]:
            raise ValueError("File changed before inspection")
        for block in spec["blocks"]:
            n = block["count"]
            limit = block["limit"]
            pos = _rows(f, block["position"], n, 3)
            stats["bad_positions"] += sum(
                1 for x, y, z in pos if not (isfinite(x) and isfinite(y) and isfinite(z))
            )
            ix = block["indices"]
            if ix is not None:
                stats["bad_indices"] += sum(1 for (value,) in _rows(f, ix[:3], ix[3], 1) if value >= n)
            sets = block["sets"]
            if not sets:
                if limit:
                    stats["missing_weights"] += n
                continue
            if not limit:
                stats["missing_skin"] += n
            js = [_rows(f, j, n, 4) for j, w in sets]
            ws = [_rows(f, w, n, 4) for j, w in sets]
            den = [DENOM[w[2]] for j, w in sets]
            for joints, weights in zip(zip(*js), zip(*ws)):
                total = 0.0
                active = 0
                bad = False
                invalid = False
                for joint, weight, div in zip(joints, weights, den):
                    if div != 1.0:
                        weight = tuple(w / div for w in weight)
                    if limit and max(joint) >= limit:
                        invalid = True
                    for value in weight:
                        if value > 0:
                            active += 1
                        if not 0 <= value <= 1:
                            bad = True
                        total += value
                if invalid:
                    stats["bad_joints"] += 1
                if bad:
                    stats["bad_weights"] += 1
                if not active:
                    stats["no_influence"] += 1
                if not isfinite(total) or abs(total - 1.0) > 0.01:
                    stats["sum_mismatch"] += 1
                if active > 4:
                    stats["over_four"] += 1
                if active > stats["max_influences"]:
                    stats["max_influences"] = active
    return stats


def scan(plan: str) -> str:
    """Run a trusted internal plan. The sentinel is part of the protocol."""
    try:
        obj = json.loads(plan)
        if (
            obj.get("schema") != 1
            or not isinstance(obj["jobs"], list)
            or not 1 <= len(obj["jobs"]) <= 64
        ):
            return "invalid"
        result = []
        for spec in obj["jobs"]:
            if (
                not 32 <= spec["size"] <= 512 * 1024**2
                or not isinstance(spec["blocks"], list)
                or len(spec["blocks"]) > 4096
            ):
                return "invalid"
            result.append(_vertices(spec))
        return json.dumps({"schema": 1, "rows": result}, separators=(",", ":"))
    except (
        OSError,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        IndexError,
        OverflowError,
        RecursionError,
    ):
        return "invalid"
