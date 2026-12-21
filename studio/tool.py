"""Mayak Workshops. Local operations for people, models and the desktop app."""
from __future__ import annotations
import sys, os, json, argparse, base64, uuid, time, traceback, re
from pathlib import Path
import projects as pj
import assets, actions
from scene import TARGETS, LABELS, require, valid_key, title, validate, apply, digest, diff, dump, read

def next_key(t):
    return {"godot2d":"G2","godot3d":"G3","unity":"Unity","unreal":"UE"}[t]+"_"+time.strftime('%y%m%d_%H%M%S')+"_"+uuid.uuid4().hex[:4]

def get_ops(data):
    if data.get('file'):return read(data['file'])
    if data.get('ops') is not None:
        return data["ops"] if isinstance(data["ops"],list) else json.loads(data["ops"])
    return None

def health(refresh=False):
    engines=pj.probe(refresh)
    for k,v in engines.items():
        v.update(template=(pj.PRE/k).is_dir(),label=LABELS[k])
    return {"version":"1.3.0","root":str(pj.BASE),"editors":engines,
            "mcp":str(pj.BASE/"mcp.cmd"),"python":sys.executable,
            "twinmotion":str(actions.twinmotion_exe() or ""),
            "blender":str(actions.blender_exe() or ""),"godot_windows_export":(pj.TEMPLATES/"windows_release_x86_64.exe").is_file()}

def operation(data):
    verb=data["action"]
    name=data.get("name","")
    if verb in ('status','dashboard'):
        h=health(verb=='status')
        if verb=="dashboard":
            if not pj.WORK.exists() or not any(pj.WORK.iterdir()):
                pj.seed()
            h["projects"]=pj.items()
            h["assets"]=assets.library()
        return h
    if verb=="seed":return pj.seed()
    if verb=="native-check":
        import native_check
        return native_check.verify(data["target"])
    if verb=="list":return pj.items()
    if verb=="library":return assets.library()
    if verb=="scan":return assets.inspect_existing(data["path"])
    if verb=="add-asset":return assets.store(data['path'],data.get('credit',''))
    if verb=="special":return actions.open_special(data['place'])
    if verb=="create":
        t=data["target"]
        require(t in TARGETS,"Unknown engine")
        k=data.get('key') or next_key(t)
        return pj.create(t,k,data.get('label') or k,data.get('template','sample'))
    if verb=="new-from":
        raw=data.get("doc") or read(data["path"])
        return pj.transfer(raw,data.get("key") or next_key(data['target']),data["target"],template="custom",geometry=data.get("geometry",False))
    if verb=="inspect":return pj.info(name,True)
    if verb=="check":
        info=pj.info(name,True)
        p,m,d=pj.load(name)
        info["native_descriptor"]=str(pj.roots(name))
        info["descriptor_exists"]=pj.roots(name).exists()
        info["asset_hashes"]={i["asset"]:pj.filehash(p/"models"/i['asset'])==i['asset'].split(".")[0] for i in d["items"] if i["asset"]}
        expected=[dict(id=i["id"],kind=i["kind"],**pj.native(i,m["target"]))for i in d["items"]]
        info["placement_matches"]=expected==read(p/"placement.json")["items"]
        del info["scene"]
        return info
    if verb=="live":
        state=pj.capture_editor(name)
        try:state["diff"]=diff(pj.load(name)[2],pj.merge_live(name))
        except (ValueError,KeyError,TypeError)as e:state["merge_error"]=str(e)
        return state
    if verb=="plan":return pj.plan(name,get_ops(data))
    if verb=="offer":return pj.send_offer(name,get_ops(data),data["expected"])
    if verb=="fork":
        t=data.get('target') or pj.load(name)[1]['target']
        return pj.fork(name,data.get("key") or next_key(t),t,get_ops(data),data.get("label"),data.get("expected"),data.get("live",False),data.get("geometry",False))
    if verb=="attach":
        t=pj.load(name)[1]['target']
        return assets.attach(name,data.get('key') or next_key(t),path=data.get('path'),asset=data.get('asset'),position=data.get('position'),size=data.get('size'),label=data.get("label"),credit=data.get("credit",""),solid=data.get('solid',False))
    if verb in ("editor","folder","play"):return actions.manual(name,verb)
    if verb=="show-model":
        path=Path(data["path"]).resolve()
        require(path.is_relative_to((pj.BASE/"Builds").resolve()) and path.name=="Layout.blend" and path.is_file(),"Local layout not found")
        exe=actions.blender_exe()
        require(exe,"Blender 5.2 not found")
        run=actions.subprocess.Popen([exe,"--disable-autoexec",path],cwd=path.parent,stdin=actions.subprocess.DEVNULL,stdout=actions.subprocess.DEVNULL,stderr=actions.subprocess.DEVNULL,creationflags=pj.FLAGS)
        return {"pid":run.pid,"file":str(path)}
    if verb in ("play-map","test-map"):return actions.run_map(name,verb=="test-map")
    if verb in ("tm-status","tm-import","tm-frame"):
        import twinmotion
        if verb=="tm-status":return twinmotion.status()
        if verb=="tm-import":require(data.get("starter") is True, "Confirm import into the open starter scene")
        return twinmotion.review(data["path"],verb=="tm-import")
    if verb=="twinmotion":return actions.prepare_twinmotion(name)
    if verb=="show-twinmotion":return actions.open_twinmotion(data["path"])
    if verb=="blender":return actions.model_layout(name)
    if verb=="build":return actions.build(name)
    if verb=="export":return actions.export_windows(name)
    if verb=="native-frame":return actions.native_frame(name)
    if verb=="capture":return actions.capture(name,ui=not data.get("clean",False))
    if verb=="test":return actions.test_run(name)
    raise ValueError("Unsupported command")

def parse():
    p=argparse.ArgumentParser(description="Mayak Workshops for game projects")
    commands=p.add_subparsers(dest="action",required=True)
    def command(s,our=True):
        c=commands.add_parser(s)
        if our:c.add_argument("name",help="Project ID")
        return c
    for action in ["status","dashboard","list","library","seed"]:command(action,False)
    for action in ["inspect","check","live","play","editor","folder","build","export","native-frame","play-map","test-map","twinmotion","test","blender"]:command(action)
    command("tm-status", False)
    c=command("tm-import",False)
    c.add_argument("path",help="Generated Layout.glb")
    c.add_argument("--starter",action="store_true",required=True,help="Add geometry and change the camera and visibility in the current starter scene")
    command("tm-frame",False).add_argument("path",help="Layout.glb already imported")
    command("capture").add_argument('--clean',action='store_true')
    command("native-check",False).add_argument("target",choices=["unity","unreal"])
    command("scan",False).add_argument('path')
    command("special",False).add_argument('place',choices=['examples','guide','root','projects','report','assets','builds','reference'])
    c=command("create",False)
    c.add_argument("target",choices=TARGETS)
    c.add_argument("key",nargs="?")
    c.add_argument("--label")
    c.add_argument("--template",choices=["sample","blank","measure"],default="sample")
    c=command('new-from',False)
    c.add_argument("target",choices=TARGETS)
    c.add_argument("key")
    c.add_argument("path")
    c.add_argument("--geometry",action='store_true')
    for s in ("plan","offer","fork"):
        c=command(s)
        group=c.add_mutually_exclusive_group(required=s!="fork")
        group.add_argument("--ops",help="JSON array")
        group.add_argument("--file",help="JSON file containing actions")
        if s!="plan":c.add_argument("--expected",required=s=="offer")
        if s=="fork":
            c.add_argument("key",nargs="?")
            c.add_argument("--target",choices=TARGETS)
            c.add_argument("--label")
            c.add_argument("--live",action="store_true")
            c.add_argument("--geometry",action="store_true")
    c=command("add-asset",False)
    c.add_argument("path")
    c.add_argument("--credit",default="")
    c=command("attach")
    c.add_argument("key")
    a=c.add_mutually_exclusive_group(required=True)
    a.add_argument("--path")
    a.add_argument("--asset")
    c.add_argument("--credit",default="")
    c.add_argument("--label")
    c.add_argument("--position",type=float,nargs=3)
    c.add_argument("--size",type=float,nargs=3)
    c.add_argument("--solid",action="store_true")
    return {k:v for k,v in vars(p.parse_args()).items() if v is not None}

def main():
    api=len(sys.argv)>1 and sys.argv[1]=="--api"
    try:
        if api and sys.argv[2].startswith("@"):
            token=sys.argv[2][1:]
            require(re.fullmatch(r"[0-9]+_[0-9]+",token),"Invalid package name")
            data=read(pj.BASE/"Cache/Inbox"/(token+".json"))
        else:
            data=json.loads(base64.b64decode(sys.argv[2],validate=True).decode("utf8")) if api else parse()
        out=operation(data)
        print(json.dumps({"ok":True,"data":out},ensure_ascii=True,separators=(',',':'),allow_nan=False) if api else dump(out),flush=True)
    except Exception as e:
        if not isinstance(e,(ValueError,FileNotFoundError,KeyError,TimeoutError)):
            pj.save(pj.BASE/"Cache/Logs/last_error.log",traceback.format_exc())
        print(json.dumps({"ok":False,"error":str(e)[:1400] or type(e).__name__},ensure_ascii=api),flush=True)
        return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
