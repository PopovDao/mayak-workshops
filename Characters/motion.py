"""Proportional humanoid motion in glTF coordinates. XYZW, right-handed, Y up and meters."""

from __future__ import annotations
from math import isfinite, sqrt
import gzip
import json
import struct

from model import HERE, require, safety_graph, topology

BANK = HERE / "Library" / "movement.json.gz"
ZERO = (0.0, 0.0, 0.0)
ID = (0.0, 0.0, 0.0, 1.0)
UP = (0.0, 1.0, 0.0)


def plus(a, b):
    return a[0] + b[0], a[1] + b[1], a[2] + b[2]


def sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def mul(a, s):
    return a[0] * s, a[1] * s, a[2] * s


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a):
    return sqrt(dot(a, a))


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def unit(a):
    n = norm(a)
    require(1e-7 < n < 1e8, "A required bone has zero or invalid length")
    return mul(a, 1.0 / n)


def qnorm(q):
    n = sqrt(dot(q, q) + q[3] * q[3])
    require(1.0e-6 < n < 1e6, "Bad joint quaternion")
    return tuple(t / n for t in q)


def combine(a, b):
    x, y, z, w = a
    u, v, t, s = b
    return (
        w * u + x * s + y * t - z * v,
        w * v - x * t + y * s + z * u,
        w * t + x * v - y * u + z * s,
        w * s - x * u - y * v - z * t,
    )


def inv(q):
    return -q[0], -q[1], -q[2], q[3]


def turn(q, p):
    t = mul(cross(q, p), 2)
    return plus(plus(p, mul(t, q[3])), cross(q, t))


def align(a, b):
    a = unit(a)
    b = unit(b)
    if dot(a, b) < -0.999999:
        axis = unit(cross(a, UP if abs(a[1]) < 0.8 else (0.0, 0.0, 1.0)))
        return *axis, 0.0
    return qnorm((*cross(a, b), 1.0 + dot(a, b)))


def vector(n, field, default):
    v = tuple(n.get(field, default))
    require(
        len(v) == len(default)
        and all(type(u) in (int, float) and isfinite(u) and abs(u) <= 1e6 for u in v),
        "Invalid node transform",
    )
    return v


def pose(doc, bones, tracks=None):
    """Resolve rest or sampled transforms, including any armature object above the hips."""
    parents = safety_graph(doc)
    tracks = tracks or {}
    cache = {None: (ZERO, ID, 1.0)}

    def world(i):
        if i in cache:
            return cache[i]
        n = doc["nodes"][i]
        require("matrix" not in n, "Export the rig using decomposed TRS transforms")
        scale = vector(n, "scale", (1, 1, 1))
        require(
            min(scale) > 0 and max(scale) - min(scale) < max(scale) * 0.001,
            "Apply non-uniform or reflected scale before retargeting",
        )
        p, r, s = world(parents.get(i))
        pair = tracks.get(i, {})
        t = pair.get("translation", vector(n, "translation", ZERO))
        q = qnorm(pair.get("rotation", vector(n, "rotation", ID)))
        cache[i] = (plus(p, turn(r, mul(t, s))), qnorm(combine(r, q)), s * scale[0])
        return cache[i]

    result = {key: world(i) for key, i in bones.items()}
    result["parent"] = world(parents.get(bones["pelvis"]))
    return result


def direction(pose, a, b):
    return sub(pose[b][0], pose[a][0])


def hip_width(pose):
    x, _, z = direction(pose, "thigh_r", "thigh_l")
    return unit((x, 0.0, z))


def scale_ref(p):
    return (
        sum(
            norm(direction(p, a + s, b + s))
            for s in ["_l", "_r"]
            for a, b in [("thigh", "calf"), ("calf", "foot")]
        )
        * 0.5
    )


SEGMENTS = {
    a + s: b + s
    for s in ("_l", "_r")
    for a, b in (("upperarm", "lowerarm"), ("lowerarm", "hand"), ("thigh", "calf"), ("calf", "foot"))
}
JOINTS = [
    key for key in topology() if key.split("_")[0] not in ("thumb", "index", "middle", "pinky", "ring")
]


def read_bank(file=BANK):
    with gzip.open(file or BANK, "rb") as fp:
        raw = fp.read(12 * 1024 * 1024)
    bank = json.loads(raw)
    require(bank["version"] == 1 and bank["keys"] == JOINTS, "Incompatible motion library")
    return bank


def append_vec(doc, data, seq, kind):
    while len(data) % 4:
        data.append(0)
    offset = len(data)
    packer = struct.Struct({"VEC4": "<4f", "VEC3": "<3f", "SCALAR": "<f"}[kind])
    for v in seq:
        data.extend(packer.pack(*v))
    view = {"buffer": 0, "byteOffset": offset, "byteLength": len(data) - offset}
    acc = {
        "bufferView": len(doc["bufferViews"]),
        "componentType": 5126,
        "count": len(seq),
        "type": kind,
    }
    if kind == "SCALAR":
        acc.update(min=seq[0], max=seq[-1])
    doc["bufferViews"].append(view)
    doc["accessors"].append(acc)
    return len(doc["accessors"]) - 1


def preparation(doc, bones, bank):
    require(len(bones) == 52, "This motion library targets the 52-joint layout")
    parents = safety_graph(doc)
    for k in JOINTS:
        ancestor = topology()[k]
        if ancestor:
            require(
                parents.get(bones[k]) == bones[ancestor], "Extra transform between game joints: " + k
            )
    p = pose(doc, bones)
    sy = scale_ref(p)
    require(0.08 <= sy <= 10, "Verify scene scale in meters before adding motion")
    require(p["head"][0][1] > p["pelvis"][0][1], "Upright Y-up humanoid expected")
    match = align(bank["width"], hip_width(p))
    correct = {}
    for k in JOINTS:
        additional = ID
        if k in SEGMENTS:
            additional = align(direction(p, k, SEGMENTS[k]), turn(match, bank["axes"][k]))
        if k.startswith("hand_"):
            additional = correct["lowerarm_" + k[-1]][0]
        correct[k] = (additional, combine(inv(match), combine(additional, p[k][1])))
    return p, match, correct, sy / bank["length"]


def support_height(rest, rotations, hips):
    """Measure the lower of the four support landmarks relative to their rest heights."""
    low = float("inf")
    for side in ("_l", "_r"):
        current = hips
        parent = "pelvis"
        for name in ("thigh", "calf", "foot", "ball"):
            child = name + side
            current = plus(
                current,
                turn(combine(rotations[parent], inv(rest[parent][1])), direction(rest, parent, child)),
            )
            if name in ("foot", "ball"):
                low = min(low, current[1] - rest[child][0][1])
            parent = child
    return low


def contact_adjustment(rest, rotations, hips, length):
    # Preserve airtime and blend the correction out when both feet are clearly off the ground.
    floor = support_height(rest, rotations, hips)
    strength = min(1.0, max(0.0, (0.065 - floor / length) / 0.043))
    return plus(hips, (0.0, -max(floor, -0.085 * length) * strength, 0.0))


def apply(doc, data, bones, titles, file=None):
    """Append new tracks without touching the original vertices, weights or clips."""
    library = read_bank(file)
    titles = list(titles)
    require(1 <= len(titles) <= 12 and len(set(titles)) == len(titles), "Choose unique clips")
    clips = doc.setdefault("animations", [])
    names = {s.get("name", "") for s in clips}
    require(all(t in library["clips"] for t in titles), "Unknown movement")
    require(not any("Mayak_" + t in names for t in titles), "Selected motion already exists")
    p, match, correct, ratio = preparation(doc, bones, library)
    parent_pos, parent_rot, parent_scale = p["parent"]
    require(1e-7 < parent_scale < 1e7, "Invalid armature scale")
    rest = p["pelvis"][0]
    ids = {k: bones[k] for k in JOINTS}
    for title in titles:
        item = library["clips"][title]
        t = append_vec(doc, data, [[float(x)] for x in item["time"]], "SCALAR")
        tracks = {k: [] for k in JOINTS}
        translations = []
        for movement in item["frames"]:
            target = plus(rest, mul(turn(match, movement[0]), ratio))
            rotations = {None: parent_rot}
            for key, delta in zip(JOINTS, movement[1:], strict=True):
                rotations[key] = qnorm(combine(combine(match, delta), correct[key][1]))
                q = qnorm(combine(inv(rotations[topology()[key]]), rotations[key]))
                seq = tracks[key]
                if seq and dot(seq[-1], q) + seq[-1][3] * q[3] < 0:
                    q = tuple(-f for f in q)
                seq.append(q)
            target = contact_adjustment(p, rotations, target, scale_ref(p))
            translations.append(mul(turn(inv(parent_rot), sub(target, parent_pos)), 1.0 / parent_scale))
        animation = {"name": "Mayak_" + title, "samplers": [], "channels": []}
        tracks["offset"] = translations
        for key, values in tracks.items():
            is_root = key == "offset"
            index = append_vec(doc, data, values, "VEC3" if is_root else "VEC4")
            target = {
                "node": ids["pelvis" if is_root else key],
                "path": "translation" if is_root else "rotation",
            }
            animation["channels"].append({"sampler": len(animation["samplers"]), "target": target})
            animation["samplers"].append({"input": t, "output": index, "interpolation": "LINEAR"})
        clips.append(animation)
    doc["buffers"][0]["byteLength"] = len(data)
    return ["Mayak_" + t for t in titles]
