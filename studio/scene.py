"""Portable, data-only scene contract. Distances in metres. Right X, up Y, forward Z."""
from __future__ import annotations
import copy, hashlib, json, math, re
from pathlib import Path

TARGETS = ("godot2d","godot3d","unity","unreal")
KINDS={"box","spawn","mark","pillar","lamp","mesh","sprite"}
THEMES=("dawn","dusk","night")
ID=re.compile("[a-zA-Z][a-zA-Z0-9_]{0,47}")
KEY=re.compile("[A-Za-z][A-Za-z0-9_-]{0,54}")
DEVICES={"con","prn","nul","aux","com0","lpt0",*(f"{x}{n}" for x in ("com","lpt")for n in range(1,10))}
SPEED={"speed":5.5,"jump":8.4,"gravity":22.0,"dash":11.0}
LABELS={"godot2d":"Godot 2D","godot3d":"Godot 3D","unity":"Unity 6","unreal":"Unreal Engine 5"}
class StudioError(ValueError):pass

def require(ok,msg):
    if not ok:raise StudioError(msg)

def valid_key(name):
    require(type(name)==str and KEY.fullmatch(name) and name.lower() not in DEVICES,"Start the project ID with an ASCII letter. Use up to 55 letters, digits, hyphens or underscores")
    return name

def title(text):
    require(isinstance(text,str) and 0<len(text.strip())<=68 and all(i.isprintable() for i in text) and not any(t in text for t in '<>/\\:"|?*'),"Check the project title. Use at most 68 characters")
    return text.strip()

def read(path):
    p=Path(path)
    require(p.exists() and p.is_file() and p.stat().st_size<=4194304,"Document missing or larger than 4 MB")
    try:return json.loads(p.read_text("utf-8-sig"))
    except (ValueError, UnicodeError) as e:raise StudioError("Invalid JSON in "+p.name) from e

def dump(value):
    return json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n"

def digest(doc):
    return hashlib.sha256(json.dumps(doc,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')).encode("utf8")).hexdigest()

def numeric(x,low,high):
    return type(x) in (int,float) and low<=x<=high and math.isfinite(x)

def check3(x,a,b):
    return isinstance(x,list) and len(x)==3 and all(numeric(i,a,b) for i in x)

def part(typ,id,pos,size,color="8AB0BF",yaw=0,solid=None,asset=""):
    return dict(id=id,kind=typ,position=list(pos),size=list(size),color=color,yaw=yaw,solid=typ in ("box","pillar") if solid is None else solid,asset=asset)

def validate(doc,target=None):
    require(type(doc)==dict and set(doc)=={"version","dimension","title","theme","scenery","movement","items"},"Check scene fields")
    require(type(doc['version'])==int and doc["version"]==1 and doc["dimension"] in ("2d","3d"),"Unknown format")
    title(doc["title"])
    dimension=doc["dimension"]
    require(type(doc["scenery"]) is bool,"scenery must be a boolean")
    if target is not None:
        require(target in TARGETS,"Unknown engine")
        require(dimension==("2d" if target=="godot2d" else "3d"),"Automatic conversion from a 2D side view to a 3D scene is unavailable")
    require(doc["theme"] in THEMES,"Theme must be dawn, dusk or night")
    req=doc["movement"]
    require(type(req)==dict and set(req)==set(SPEED),"Specify speed, jump, gravity and dash")
    for k in SPEED:
        require(numeric(req[k],.1,90.),"Invalid movement parameter "+k)
    items=doc["items"]
    require(type(items)==list and 1<=len(items)<=500,"Provide between 1 and 500 objects")
    names=set()
    markers=0
    for i in items:
        require(type(i)==dict and set(i)=={"kind","id","position","size","color","yaw","solid","asset"},"Invalid object or unexpected field")
        key=i["id"]
        require(type(key)==str and ID.fullmatch(key) and key.lower() not in DEVICES,"Invalid object name")
        require(key.casefold() not in names,"Duplicate ID "+key)
        names.add(key.casefold())
        kind=i["kind"]
        require(type(kind)==str and kind in KINDS,"Unknown object type")
        require(check3(i["position"],-2000,2000) and check3(i["size"],.015,1500),key+" • check position and size")
        if dimension=="2d":require(i["position"][2]==0 and kind not in ["mesh","pillar"],key+" • use a 2D shape and Z=0")
        else:require(kind!="sprite",key+" • import a GLB for 3D")
        require(numeric(i["yaw"],-360,360) and type(i['solid'])==bool,key+" • invalid rotation or obstacle flag")
        require(type(i["color"])==str and re.fullmatch("[0-9a-fA-F]{6}",i["color"]),key+" • use a six-digit hexadecimal color")
        if kind in ("spawn","lamp","mark"):require(not i['solid'],key+" • marker points cannot block movement")
        if kind=="spawn":markers+=1
        if kind in ("mesh","sprite"):
            ext="glb" if kind=="mesh" else "png"
            require(type(i["asset"])==str and re.fullmatch(r"[a-f0-9]{64}\."+ext,i["asset"]),"Missing asset key")
            require(target not in ("unity","unreal"),"This scene contains external models. Prepare them separately for Unity or Unreal or explicitly transfer only the layout")
        else:require(i["asset"]=="",key+" • only models and sprites accept asset files")
    require(markers==1,"Use exactly one spawn point")
    return doc

def apply(doc,ops):
    require(isinstance(ops,list) and 0<len(ops)<=256,"Provide between 1 and 256 actions")
    out=copy.deepcopy(validate(doc))
    for o in ops:
        require(type(o)==dict and isinstance(o.get("op"),str),"Unknown action")
        action=o["op"]
        changes=o.get("values",{})
        require(type(changes)==dict,"values must be an object")
        if action in ["set","remove","add","clone"]:
            name=o.get("id")
            require(type(name)==str and ID.fullmatch(name),"Specify an id")
            item=next((k for k in out["items"] if k["id"]==name),None)
            allowed={"op","id","values"}
            if action=="add":
                allowed.add("kind")
                require(item is None and type(o.get("kind"))==str,"Duplicate object or missing type")
                item=part(o["kind"],name,[0,0,0],[1,1,1])
                out["items"].append(item)
            else:require(item is not None,"Object not found "+name)
            if action=="remove":
                require(set(o)=={"op","id"},"Specify only the id to remove an object")
                out["items"].remove(item)
                continue
            if action=="clone":
                allowed.add("as")
                require(isinstance(o.get("as"),str),"Specify a new id in the as field to duplicate an object")
                item={**copy.deepcopy(item),"id":o["as"]}
                out["items"].append(item)
            require(set(o)<=allowed and set(changes)<={"position","size","yaw","color","solid","asset"},"Unknown patch field")
            if action=="set":require(bool(changes),"Empty change")
            item.update(changes)
        elif action=="scene":
            require(set(o)=={"op","values"} and changes and set(changes)<={"theme","movement","scenery"},"Specify theme or movement")
            if "movement" in changes:
                require(isinstance(changes["movement"],dict),"movement must be an object")
                out["movement"].update(changes["movement"])
            if "scenery" in changes:out["scenery"]=changes["scenery"]
            if "theme" in changes:out["theme"]=changes["theme"]
        else:raise StudioError("Unknown action "+action)
    return validate(out)

def diff(before,after):
    a,b=({x["id"]:x for x in doc["items"]}for doc in (before,after))
    return {"added":sorted(set(b)-set(a)),"removed":sorted(set(a)-set(b)),
            "edited":{k:{p:{"from":a[k][p],"to":b[k][p]}for p in a[k] if a[k][p]!=b[k][p]}for k in sorted(a.keys()&b.keys())if a[k]!=b[k]},
            "scene":{k:after[k] for k in ('movement','theme','scenery') if before[k]!=after[k]}}

def native(i,target):
    x,y,z=i["position"]
    w,h,d=i["size"]
    if target=="godot2d":return {"position":[64*x,-64*y],"size":[64*w,64*h],"rotation":i['yaw']}
    if target=="godot3d":return {"position":[x,y,-z],"size":[w,h,d],"rotation":-i["yaw"]}
    if target=="unity":return {"position":[x,y,z],"size":[w,h,d],"rotation":i["yaw"]}
    if target=="unreal":return {"position":[100*z,100*x,100*y],"size":[100*d,100*w,100*h],"rotation":i["yaw"]}
    raise StudioError("Unknown engine")

def flatten(doc):
    out=copy.deepcopy(doc)
    changes=[]
    for i in out["items"]:
        if i["kind"]=="mesh":
            changes.append(i["id"])
            i.update({"kind":"box","asset":""})
    return out,changes

def checks(doc):
    p=next(i["position"] for i in doc["items"] if i["kind"]=="spawn")
    warnings=[]
    for part in doc["items"]:
        if not part["solid"]:continue
        x,y,z=(a-b for a,b in zip(p,part["position"]))
        w,h,d=part["size"]
        theta=math.radians(part["yaw"])
        c,s=math.cos(theta),math.sin(theta)
        if doc["dimension"]=="2d":x,y=x*c-y*s,x*s+y*c
        else:x,z=x*c-z*s,x*s+z*c
        if abs(x)<w/2+.21 and (doc["dimension"]=="2d" or abs(z)<d/2+.21) and -h/2-1.2<y<h/2-.015:
            warnings.append("Check the spawn point near "+part["id"])
    return warnings
