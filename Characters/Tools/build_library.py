"""Build the optional CC0 preview library from the two original Quaternius GLBs."""

from __future__ import annotations
import argparse
import gzip
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from model import read_model, layout, require
from motion import JOINTS, SEGMENTS, combine, inv, hip_width, scale_ref, pose, direction, unit, sub

SELECTION = [
    {
        "Idle": "Idle_Loop",
        "Walk": "Walk_Loop",
        "Jog": "Jog_Fwd_Loop",
        "Cast": "Spell_Simple_Shoot",
        "Channel": "Spell_Simple_Idle_Loop",
        "Attack": "Sword_Attack",
        "Interact": "Interact",
        "Sprint": "Sprint_Loop",
    },
    {
        "Hit": "Hit_Knockback",
        "Dash": "Shield_Dash",
        "Block": "Sword_Block",
        "Combo": "Sword_Heavy_Combo",
    },
]


def get_values(doc, data, ix, kind):
    (offset, stride, _), n = layout(doc, ix, 0, kind, {5126})
    st = struct.Struct({"VEC3": "<3f", "VEC4": "<4f", "SCALAR": "<f"}[kind])
    return [st.unpack_from(data, offset + i * stride) for i in range(n)]


def extract(path, select, out):
    path, doc, off, _, _ = read_model(path)
    with path.open("rb") as stream:
        stream.seek(off)
        blob = stream.read()
    alias = {"head": "Head", "spine_03": "spine_02", "spine_05": "spine_03"}
    ids = {n.get("name"): i for i, n in enumerate(doc["nodes"])}
    bones = {k: ids[alias.get(k, k)] for k in JOINTS}
    p = pose(doc, bones)
    if "axes" not in out:
        out["width"] = hip_width(p)
        out["length"] = scale_ref(p)
        out["axes"] = {k: unit(direction(p, k, end)) for k, end in SEGMENTS.items()}
    else:
        require(abs(out["length"] - scale_ref(p)) < 0.001, "Source rest proportions differ")
    clips = {c["name"]: c for c in doc["animations"]}
    for label, key in select.items():
        clip = clips[key]
        times = []
        tracks = []
        for c in clip["channels"]:
            ix = c["target"]["node"]
            if ix not in bones.values() and ix != ids["root"]:
                continue
            mode = c["target"]["path"]
            if mode not in ("translation", "rotation"):
                continue
            sam = clip["samplers"][c["sampler"]]
            samples = get_values(doc, blob, sam["input"], "SCALAR")
            if len(samples) > len(times):
                times = [t[0] for t in samples]
            values = get_values(doc, blob, sam["output"], "VEC4" if mode == "rotation" else "VEC3")
            tracks.append((ix, mode, values))
        require(
            all(len(t) == len(times) for _, _, t in tracks), "The source must be baked to uniform times"
        )
        frames = []
        for frame in range(len(times)):
            snapshot = {}
            for i, cmd, vs in tracks:
                snapshot.setdefault(i, {})[cmd] = vs[frame]
            m = pose(doc, bones, snapshot)
            row = [sub(m["pelvis"][0], p["pelvis"][0])]
            row.extend(combine(m[k][1], inv(p[k][1])) for k in JOINTS)
            frames.append([[round(v, 7) for v in value] for value in row])
        out["clips"][label] = {"time": times, "frames": frames, "original": key}


def create(first, second, out):
    record = {
        "version": 1,
        "credits": "Quaternius Universal Animation Library 1 and 2 / CC0 1.0",
        "keys": JOINTS,
        "clips": {},
    }
    extract(first, SELECTION[0], record)
    extract(second, SELECTION[1], record)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("xb") as stream:
        stream.write(gzip.compress(json.dumps(record, separators=(",", ":")).encode(), mtime=0))
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("out", type=Path)
    options = parser.parse_args()
    create(options.first, options.second, options.out)
