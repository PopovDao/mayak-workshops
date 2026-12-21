"""Standalone character file inspection. No application launch, texture decode or upload."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
MAX_FILE = 512 * 1024**2
MAX_JSON = 24 * 1024**2
COMPONENT = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
SHAPES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
MAX_VERTICES = 6_000_000
MAX_INDICES = MAX_VERTICES * 9


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def integer(v, high=2**32 - 1, low=0):
    if type(v) is not int or v < low or v > high:
        raise ValueError("Integer outside the supported range")
    return v


def item(seq, idx):
    if type(idx) is not int or not 0 <= idx < len(seq):
        raise ValueError("Index outside the supported range")
    return seq[idx]


def array(doc, k, limit=150000):
    v = doc.get(k, [])
    require(isinstance(v, list) and len(v) <= limit, "Invalid " + k + " array")
    return v


def reject_constant(value):
    raise ValueError("Non-finite JSON value")


def read_model(p):
    path = Path(p).resolve(strict=True)
    require(path.suffix.lower() == ".glb" and path.is_file(), "Select a binary .glb scene")
    size = path.stat().st_size
    require(32 <= size <= MAX_FILE, "The GLB must fit in 512 MiB")
    with path.open("rb") as f:
        magic, ver, total, count, kind = struct.unpack("<4sIII4s", f.read(20))
        require(
            (magic, ver, total, kind) == (b"glTF", 2, size, b"JSON"), "Expected a complete GLB 2.0 file"
        )
        require(4 <= count <= min(size - 28, MAX_JSON) and not count % 4, "Invalid JSON chunk length")
        doc = json.loads(f.read(count).decode("utf-8"), parse_constant=reject_constant)
        remaining, kind = struct.unpack("<I4s", f.read(8))
        start = f.tell()
    require(
        kind == b"BIN\0" and not remaining % 4 and remaining + start == size,
        "Expected one embedded BIN chunk",
    )
    require(
        isinstance(doc, dict) and doc.get("asset", {}).get("version") == "2.0",
        "Missing glTF 2.0 metadata",
    )
    buffers = array(doc, "buffers", 1)
    require(len(buffers) == 1 and "uri" not in buffers[0], "Embed the buffer in the GLB")
    length = integer(buffers[0].get("byteLength"), remaining, 1)
    require(remaining - length < 4, "Inconsistent GLB binary size")
    views = array(doc, "bufferViews")
    for v in views:
        require(v.get("buffer") == 0, "Only a single local buffer is supported")
        require(
            integer(v.get("byteOffset", 0)) + integer(v["byteLength"], length, 1) <= length,
            "Buffer view out of range",
        )
        if "byteStride" in v:
            require(integer(v["byteStride"], 252, 4) % 4 == 0, "Invalid byte stride")
    for im in array(doc, "images", 256):
        require("uri" not in im and "bufferView" in im, "Images must be embedded")
        item(views, im["bufferView"])
    require(
        not any(
            k in doc.get("extensionsRequired", [])
            for k in ("KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_mesh_quantization")
        ),
        "Export an uncompressed copy for inspection",
    )
    return path, doc, start, length, size


def layout(doc, index, start, kind, allowed, normalized=False):
    a = item(doc["accessors"], index)
    require("sparse" not in a, "Bake sparse geometry before checking vertex data")
    require(
        a.get("type") == kind and a.get("componentType") in allowed,
        "Unsupported component layout for " + kind,
    )
    ct = integer(a["componentType"])
    require(
        bool(a.get("normalized", False)) == (normalized and ct != 5126), "Incorrect normalized flag"
    )
    v = item(doc["bufferViews"], a.get("bufferView"))
    require("EXT_meshopt_compression" not in v.get("extensions", {}), "Use uncompressed data")
    offset = integer(a.get("byteOffset", 0))
    count = integer(a.get("count"), MAX_INDICES, 1)
    element = COMPONENT[ct] * SHAPES[kind]
    step = v.get("byteStride", element)
    abs_offset = v.get("byteOffset", 0) + offset + start
    require(step >= element and abs_offset % COMPONENT[ct] == 0, "Misaligned accessor")
    require(
        offset + (count - 1) * step + element <= v["byteLength"], "Accessor outside its buffer view"
    )
    return [abs_offset, step, ct], count


def names_for(doc, skin):
    nodes = doc["nodes"]
    ids = array(skin, "joints", 8192)
    require(ids and len(ids) == len(set(ids)), "Duplicate or missing bones in skin")
    return [str(item(nodes, i).get("name", "")) for i in ids]


@lru_cache(maxsize=1)
def profiles():
    return json.loads((HERE / "profiles.json").read_text("utf-8"))


def identity(names):
    specs = profiles()
    by_name = {
        n.replace("mixamorig:", "mixamorig", 1) if n.startswith("mixamorig:") else n for n in names
    }
    rows = []
    for tag, native in specs.items():
        targets = set(native["names"].values())
        matched = len(targets & by_name)
        rows.append((matched, tag, native))
    matched, tag, profile = max(rows, key=lambda r: r[0])
    if matched == 52:
        return {"profile": tag, "label": profile["naming"], "matched": 52, "exact": len(names) == 52}
    soma = {
        "Hips",
        "LeftShin",
        "RightShin",
        "Spine1",
        "LeftArm",
        "RightArm",
        "RightHand",
        "LeftHand",
        "Neck1",
        "Head",
    }
    if soma <= by_name:
        return {"profile": "soma", "label": "SOMA", "matched": len(soma), "exact": False}
    label = profile["naming"] if matched >= 16 else "Other"
    return {
        "profile": "custom",
        "label": label,
        "matched": matched if matched >= 16 else 0,
        "exact": False,
    }


def safety_graph(doc):
    nodes = array(doc, "nodes", 40000)
    parents = {}
    for i, node in enumerate(nodes):
        for ch in array(node, "children", len(nodes)):
            item(nodes, ch)
            require(ch not in parents and ch != i, "Ambiguous node hierarchy")
            parents[ch] = i
    done = set()
    for i in range(len(nodes)):
        chain = set()
        while i in parents and i not in done:
            require(i not in chain and len(chain) < 512, "Invalid scene hierarchy")
            chain.add(i)
            i = parents[i]
        done.update(chain)
    scenes = array(doc, "scenes", 1000)
    require(nodes and scenes, "Missing scene or nodes")
    item(scenes, doc.get("scene", 0))
    for s in scenes:
        for n in array(s, "nodes"):
            item(nodes, n)
    return parents


@lru_cache(maxsize=1)
def topology():
    return json.loads((HERE / "topology.json").read_text("utf-8"))


def skeleton(doc):
    """Return the canonical ID to node table only after verifying the entire hierarchy."""
    require(doc.get("skins"), "This file has no skin")
    ids = doc["skins"][0]["joints"]
    require(all(set(i["joints"]) == set(ids) for i in doc["skins"]), "Different rigs in the same file")
    require(any("skin" in node and "mesh" in node for node in doc["nodes"]), "Skin is unbound")
    names = names_for(doc, doc["skins"][0])
    tag = identity(names)["profile"]
    require(
        tag in profiles() and len(ids) in (52, 60),
        "Expected the 52-bone game rig or its 60-bone variant",
    )
    vocabulary = profiles()[tag]
    aliases = dict(vocabulary["names"])
    if len(ids) == 60:
        aliases.update(vocabulary["twists"])
    lookup = {
        name.replace("mixamorig:", "mixamorig", 1) if name.startswith("mixamorig:") else name: i
        for name, i in zip(names, ids)
    }
    require(
        len(lookup) == len(ids) and set(lookup) == set(aliases.values()),
        "Missing, duplicate or extra bone labels",
    )
    bones = {key: lookup[n] for key, n in aliases.items()}
    parents = safety_graph(doc)
    reverse = {v: k for k, v in bones.items()}
    for key, expected in topology().items():
        parent = parents.get(bones[key])
        while parent is not None and parent not in reverse:
            parent = parents.get(parent)
        require(reverse.get(parent) == expected, "Unexpected joint hierarchy near " + key)
    if len(ids) == 60:
        for key in vocabulary["twists"]:
            region, side = key.split("_twist_01_")
            require(
                parents.get(bones[key]) == bones[region + "_" + side], "Unexpected helper joint " + key
            )
    return tag, bones


def compatibility(doc):
    try:
        label, bones = skeleton(doc)
    except ValueError as error:
        return {"available": False, "reason": str(error)}
    trs = all("matrix" not in doc["nodes"][idx] for idx in bones.values())
    return {
        "available": True,
        "profile": label,
        "count": len(bones),
        "motion": trs and len(bones) == 52,
        "targets": [k for k in profiles() if k != label],
    }


def prepare(p):
    path, d, start, length, size = read_model(p)
    safety_graph(d)
    nodes = d["nodes"]
    meshes = array(d, "meshes", 12000)
    skins = array(d, "skins", 200)
    require(meshes, "No mesh to preview")
    mats = array(d, "materials", 2048)
    accessors = array(d, "accessors")
    limits = {}
    bound = set()
    for i, node in enumerate(nodes):
        if "mesh" in node:
            item(meshes, node["mesh"])
            if "skin" in node:
                skin = item(skins, node["skin"])
                m = node["mesh"]
                limits[m] = min(limits.get(m, 8192), len(skin["joints"]))
                bound.add(node["skin"])
    rig = []
    for i, skin in enumerate(skins):
        names = names_for(d, skin)
        if "inverseBindMatrices" in skin:
            _, n = layout(d, skin["inverseBindMatrices"], start, "MAT4", {5126})
            require(n >= len(names), "Incomplete bind matrices")
        rig.append({"joints": len(names), "bound": i in bound, **identity(names)})
    blocks = []
    triangles = vertices = indices = blend_shapes = weighted = 0
    other_modes = 0
    for mid, mesh in enumerate(meshes):
        prims = array(mesh, "primitives", 4096)
        require(prims, "Mesh without primitives")
        for prim in prims:
            require(len(blocks) < 4096, "Too many primitives")
            attrs = prim["attributes"]
            require(isinstance(attrs, dict), "Invalid mesh attributes")
            position, n = layout(d, attrs["POSITION"], start, "VEC3", {5126})
            vertices += n
            require(vertices <= MAX_VERTICES, "Inspection limit is 6 million vertex entries per file")
            block = {
                "position": position,
                "count": n,
                "limit": limits.get(mid, 0),
                "sets": [],
                "indices": None,
            }
            if "material" in prim:
                item(mats, prim["material"])
            count = n
            if "indices" in prim:
                ix, count = layout(d, prim["indices"], start, "SCALAR", {5121, 5123, 5125})
                indices += count
                require(indices <= MAX_INDICES, "Index budget exceeded")
                block["indices"] = [*ix, count]
            mode = integer(prim.get("mode", 4), 6)
            if mode == 4:
                require(count % 3 == 0, "Triangle list contains incomplete faces")
                triangles += count // 3
            elif mode in (5, 6):
                triangles += max(0, count - 2)
            else:
                other_modes += 1
            blend_shapes = max(blend_shapes, len(array(prim, "targets", 1024)))
            jointsets = {k[7:] for k in attrs if k.startswith("JOINTS_")}
            weightsets = {k[8:] for k in attrs if k.startswith("WEIGHTS_")}
            require(
                len(jointsets) <= 4
                and jointsets == weightsets == {str(k) for k in range(len(jointsets))},
                "Use 1–4 complete sets of joints and weights",
            )
            if jointsets:
                weighted += n
            for k in range(len(jointsets)):
                j, jc = layout(d, attrs["JOINTS_" + str(k)], start, "VEC4", {5121, 5123})
                w, wc = layout(d, attrs["WEIGHTS_" + str(k)], start, "VEC4", {5121, 5123, 5126}, True)
                require(jc == n == wc, "Vertex and skin attribute counts differ")
                block["sets"].append([j, w])
            blocks.append(block)
    clips = []
    for i, t in enumerate(array(d, "animations", 2048)):
        seconds = 0.0
        samplers = array(t, "samplers", 20000)
        for sampler in samplers:
            ix = integer(sampler.get("input"))
            channel = item(accessors, ix)
            item(accessors, sampler.get("output"))
            hi = channel.get("max", [0])[0]
            require(
                isinstance(hi, (int, float)) and math.isfinite(hi) and 0 <= hi <= 1e7,
                "Invalid clip duration",
            )
            seconds = max(seconds, float(hi))
        for channel in array(t, "channels", 20000):
            item(samplers, channel.get("sampler"))
            if "node" in channel["target"]:
                item(nodes, channel["target"]["node"])
        clips.append(
            {"name": str(t.get("name") or ("Clip " + str(i + 1)))[:180], "duration": round(seconds, 4)}
        )
    assets = d.get("asset", {})
    header = {
        "name": path.name,
        "bytes": size,
        "meshes": len(meshes),
        "primitives": len(blocks),
        "vertices": vertices,
        "weighted": weighted,
        "triangles": triangles,
        "other_modes": other_modes,
        "materials": len(mats),
        "textures": len(d.get("textures", [])),
        "images": len(d.get("images", [])),
        "shapes": blend_shapes,
        "rigs": rig,
        "clips": clips,
        "generator": str(assets.get("generator", ""))[:120],
        "copyright": str(assets.get("copyright", ""))[:1024],
    }
    header["compat"] = compatibility(d)
    return header, {"path": str(path), "size": size, "blocks": blocks}
