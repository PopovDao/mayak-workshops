"""Data conversion shared by Unreal and external tests. Unreal distances are centimetres."""
from pathlib import Path
import math, json, hashlib, re

HERE=Path(__file__).resolve().parents[2]
SOURCE=HERE/"Content/MayakSource/scene.json"

def read_source():
    raw=SOURCE.read_bytes()
    data=json.loads(raw.decode("utf-8-sig"))
    validate(data)
    return data,hashlib.sha256(raw).hexdigest()

def validate(doc):
    def vector(v,low,high):
        return type(v) is list and len(v)==3 and all(type(t) in (int,float) and low<=t<=high and math.isfinite(t) for t in v)
    if doc.get("version")!=1 or doc.get("dimension")!="3d" or not 1<=len(doc["items"])<=500:
        raise ValueError("Expected a Mayak 3D scene v1")
    ids=set()
    starts=0
    for part in doc["items"]:
        name=part["id"]
        if not re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,47}",name) or name.lower() in ids:
            raise ValueError("Invalid or duplicate id")
        ids.add(name.lower())
        if not vector(part["position"],-2000,2000) or not vector(part["size"],.015,1500):
            raise ValueError("Invalid position or dimensions for "+name)
        if not re.fullmatch("[0-9a-fA-F]{6}",part["color"]) or not -360<=part["yaw"]<=360:
            raise ValueError("Invalid color or rotation")
        if part["kind"] not in ("spawn","box","lamp","pillar","mark"):
            raise ValueError("Unknown part "+name)
        starts+=int(part["kind"]=="spawn")
    if starts!=1:
        raise ValueError("Expected exactly one starting point")

def transform(item,lift=0.0):
    x,y,z=item["position"]
    w,h,d=item["size"]
    # The centre of PlayerStart is above the foot position.
    return ([100*z,100*x,100*y+lift],[d,w,h],item["yaw"])

def to_metres(position,scale,yaw,lift=0.0):
    x,y,z=position
    d,w,h=scale
    def n(x):return round(float(x),5)
    return {"position":[n(y*.01),n((z-lift)*.01),n(x*.01)],
            "size":[n(w),n(h),n(d)],"yaw":n(yaw)}

def rgb(hex_value):
    def linear(c):
        return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
    return [linear(int(hex_value[i:i+2],16)/255.)for i in [0,2,4]]

def check_proposal(packet,source,sha,snapshot):
    if not packet.get("source_file_hash")==sha==snapshot["source_file_hash"]:
        raise ValueError("Source changed since proposal")
    if snapshot.get("unsupported"):raise ValueError("Unsupported transforms")
    if not 1<=len(packet.get("edits",[]))<=256:raise ValueError("Unexpected proposal length")
    original={x["id"]:x for x in source["items"]}
    current={x["id"]:x for x in snapshot["items"]}
    modified=dict(original)
    seen=set()
    for e in packet["edits"]:
        key=e["id"]
        if key in seen or key not in current or key not in original:
            raise ValueError("Unknown or duplicate item")
        seen.add(key)
        if e["before"]["id"]!=key or e["after"]["id"]!=key or e["after"]["kind"]!=original[key]["kind"]:
            raise ValueError("Wrong identifier or kind")
        if not any(e[k] is True for k in ("move","resize","turn")):raise ValueError("No edits")
        updated=dict(original[key])
        for flag,prop in [("move","position"),("resize","size"),("turn","yaw")]:
            if type(e[flag])!=bool:raise ValueError("Expected a boolean")
            if not e[flag]:continue
            if flag=="resize" and updated["kind"]=="spawn":raise ValueError("PlayerStart size is fixed")
            if original[key][prop]!=e["before"][prop]:raise ValueError("Changed baseline")
            a=current[key][prop]
            b=e["before"][prop]
            equal=(abs((a-b+180)%360-180)<.001 if flag=="turn" else
                   len(a)==len(b)==3 and all(abs(x-y)<.00031 for x,y in zip(a,b)))
            if not equal:raise ValueError("Edited by hand: "+key+" "+prop)
            updated[prop]=e["after"][prop]
        modified[key]=updated
    validate({**source,"items":list(modified.values())})
    return modified
