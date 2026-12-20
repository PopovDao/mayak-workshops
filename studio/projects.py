"""File-oriented adapters. The source project is never overwritten by generation."""
from __future__ import annotations
import os, json, sys, re, time, uuid, hashlib, subprocess, shutil
from pathlib import Path
from scene import *
from layouts import make
BASE=Path(__file__).resolve().parents[1]
WORK=BASE/"Projects"
LIB=BASE/"Assets"
REPORT=BASE/"Reports"
PRE=BASE/"Templates"
# Locate dependencies on this machine. Local paths never travel with a scene.
RUNTIME=BASE/"Runtime"
def setting(key):
    if os.environ.get(key):return os.environ[key]
    config=BASE/"mayak.local.json"
    if config.is_file():
        try:
            value=read(config).get(key)
            if isinstance(value,str) and value:return str((BASE/value).resolve())
        except (ValueError,AttributeError,OSError):pass
    return ""

def select_godot():
    if setting("MAYAK_GODOT"):return Path(setting("MAYAK_GODOT"))
    for glob in ("*_console.exe","*win64.exe","Godot.exe"):
        for file in sorted((RUNTIME/"Godot").glob(glob),reverse=True):
            if file.is_file():return file
    for name in ("godot4","godot"):
        path=shutil.which(name)
        if path and Path(path).is_absolute():return Path(path)
    return RUNTIME/"Godot/Godot.exe"

GODOT=select_godot()
TEMPLATES=Path(setting("MAYAK_TEMPLATES") or RUNTIME/"Templates")
FLAGS=getattr(subprocess,"CREATE_NO_WINDOW",0)
def stage_dir(basedir=None):
    basedir=basedir or WORK
    basedir.mkdir(exist_ok=True,parents=True)
    return basedir.resolve()
def filehash(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,data):
    p=Path(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+"."+uuid.uuid4().hex[:8]+".part")
    tmp.write_text(data if isinstance(data,str) else dump(data),encoding="utf8",newline="\n")
    if not isinstance(data,str):require(read(tmp)==data,"Write failed")
    tmp.replace(p)
def subfolder(name,existing=True):
    p=stage_dir()/valid_key(name)
    require(p.resolve().parent==WORK.resolve() and not p.is_symlink() and not getattr(p,"is_junction",lambda:False)(),"Project is outside the workspace")
    if existing:require((p/"mayak.json").is_file(),"Project not found "+name)
    return p

def epic_installs():
    """Return launchable and still-downloading editor paths from the newer launcher."""
    tracker=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/"AppData/Local")))/"com.epicgames.eglv2/installations.jsonl"
    states={}
    try:
        with tracker.open(encoding="utf-8-sig") as data:
            for line in data:
                try:
                    row=json.loads(line)
                    path=Path(row["dir"])
                    if not path.is_absolute() or Path(row.get("launchExecutable","")).name.lower()!="unrealeditor.exe":
                        continue
                    exe=path/"Engine/Binaries/Win64/UnrealEditor.exe"
                    states[exe.resolve()]=row.get("complete") is True
                except (KeyError,TypeError,ValueError,AttributeError,OSError):continue
    except (OSError,UnicodeError):pass
    return states

def editor_id(path):
    exe=Path(path)
    stamp=exe.stat()
    return {"exe":str(exe.resolve()),"bytes":stamp.st_size,"mtime_ns":stamp.st_mtime_ns}

def adapter_id(engine):
    """Invalidate local editor evidence if the implementation changes."""
    h=hashlib.sha256()
    source=BASE/'Verification'/('NativeUnity.cs' if engine=='unity' else 'native_unreal.py')
    for p in sorted([source,*((PRE/engine).rglob('*')),*((BASE/'studio').glob('*.py'))]):
        if not p.is_file() or p.suffix in ('.pyc','.md','.txt','.meta') or '__pycache__' in p.parts:continue
        h.update(p.relative_to(BASE).as_posix().encode())
        h.update(bytes.fromhex(filehash(p)))
    return h.hexdigest()

def verification(engine,exe):
    state=REPORT/"Native"/(engine+"-latest.json")
    if not state.is_file() or not exe:return False
    try:
        receipt=read(state)
        return (receipt.get("status")=="passed" and receipt.get("native") is True
                and receipt.get("target")==engine and receipt.get("editor")==editor_id(exe)
                and receipt.get("adapter")==adapter_id(engine))
    except (OSError,TypeError,ValueError,AttributeError):return False

def find_editor(engine):
    if engine in ('godot2d','godot3d'):return GODOT if GODOT.is_file() else None
    var="MAYAK_UNITY" if engine=="unity" else "MAYAK_UNREAL"
    installs=epic_installs() if engine=="unreal" else {}
    def known():
        if setting(var):yield Path(setting(var))
        pf=Path(os.environ.get('ProgramFiles','C:/Program Files'))
        if engine=="unity":
            for loc in [pf/'Unity/Hub/Editor',pf/'Unity',Path.home()/'Unity/Hub/Editor',Path.home()/'AppData/Local/Unity/Editors']:
                yield from sorted(loc.glob("*/Editor/Unity.exe"),reverse=True)
                yield loc/'Editor/Unity.exe'
            cli=shutil.which("unity") if os.environ.get('MAYAK_PROBE_UNITY_CLI')=='1' else None
            if cli:
                try:
                    res=subprocess.run([cli,"editors","--installed","--json","--non-interactive"],capture_output=True,timeout=6,creationflags=FLAGS)
                    for rec in json.loads(res.stdout).get("data",{}).get("items",[]):
                        for k in ("path","location","installPath","editorPath"):
                            x=rec.get(k)
                            if x:
                                for part in ["","Editor/Unity.exe","Unity.exe"]:yield Path(x)/part
                except (OSError,ValueError,subprocess.TimeoutExpired,AttributeError):pass
        else:
            for exe in sorted(installs, reverse=True):
                if installs[exe]:yield exe
            for loc in [pf/'Epic Games', Path.home()/'Epic Games']:
                yield from sorted(loc.glob('UE_5*/Engine/Binaries/Win64/UnrealEditor.exe'),reverse=True)
            tracker=Path(os.environ.get('PROGRAMDATA','C:/ProgramData'))/'Epic/UnrealEngineLauncher/LauncherInstalled.dat'
            if tracker.exists():
                try:
                    for item in read(tracker)['InstallationList']:
                        if item["AppName"].startswith("UE_5"):yield Path(item["InstallLocation"])/"Engine/Binaries/Win64/UnrealEditor.exe"
                except (KeyError,OSError,ValueError):pass
    return next((x.resolve() for x in known() if x.is_file() and installs.get(x.resolve(),True) and x.name.lower()==('unity.exe' if engine=='unity' else 'unrealeditor.exe')),None)


def godot_version(exe, refresh=False):
    """Cache successful discovery for the dashboard. Explicit status checks always run."""
    launcher=Path(exe)
    engine=launcher.with_name(launcher.name.replace("_console.exe", ".exe"))
    identity=[editor_id(p) for p in sorted({launcher,engine}) if p.is_file()]
    cache=BASE/"Cache"/"GodotVersion.json"
    if not refresh and cache.is_file():
        try:
            saved=read(cache)
            if saved.get("files")==identity and str(saved.get("version","")).startswith("4."):
                return saved["version"],True
        except (OSError,ValueError,AttributeError,TypeError):pass
    version=subprocess.run([exe,"--version"],capture_output=True,timeout=6,creationflags=FLAGS,text=True)
    name=version.stdout.strip()
    passed=version.returncode==0 and name.startswith("4.")
    if passed:
        try:save(cache,{"version":name,"files":identity})
        except OSError:pass
    return name,passed

def probe(refresh=False):
    out={}
    for t in TARGETS:
        if t=="godot3d" and "godot2d" in out:
            out[t]={**out["godot2d"],"name":LABELS[t]}
            continue
        p=find_editor(t)
        out[t]={"name":LABELS[t],"editor":str(p or ''),"found":bool(p),"tested":False}
        if t in ("unity","unreal") and p:
            out[t]["tested"]=verification(t,p)
        if t=="unreal" and not p:
            out[t]["installing"]=any(not complete for complete in epic_installs().values())
        if t.startswith("godot") and p:
            try:
                out[t]['version'],out[t]['tested']=godot_version(p, refresh)
            except (OSError,subprocess.SubprocessError):pass
    out["unity"]["cli"]=shutil.which("unity") or ""
    out["unreal"]["python_template"]=(PRE/'unreal/Content/Python/mayak_build.py').is_file()
    return out

def path_scene(project,target):
    return project/("Assets/Mayak/scene.json" if target=="unity" else "Content/MayakSource/scene.json" if target=="unreal" else "scene.json")
def load(name):
    p=subfolder(name)
    meta=read(p/"mayak.json")
    require(meta.get("target") in TARGETS and name==meta["key"],"Invalid project metadata")
    doc=validate(read(path_scene(p,meta['target'])),meta['target'])
    return p,meta,doc
def info(name,full=False):
    p,m,d=load(name)
    data={**m,'path':str(p),'items':len(d["items"]),'name':d['title'],'hash':digest(d),'warnings':checks(d)}
    data["native_scene"]=(m["target"]=="unity" and (p/"MayakScene.txt").is_file()) or (m["target"]=="unreal" and (p/"MayakBuilt.json").is_file())
    snap=live_path(p,m["target"])
    data['editor_snapshot']=str(snap) if snap.is_file() else ''
    pending=offer_path(p,m["target"])
    data["pending_offer"]=""
    if pending.is_file():
        try:data["pending_offer"]=read(pending)["id"]
        except (KeyError,ValueError,TypeError,OSError):data["pending_offer"]="invalid"
    if full:data["scene"]=d
    return data

def items():
    response=[]
    for f in sorted(stage_dir().glob("*/mayak.json"),key=lambda x:x.stat().st_mtime,reverse=True):
        try:response.append(info(f.parent.name))
        except (ValueError,KeyError,TypeError,OSError) as ex:response.append({"key":f.parent.name,"error":str(ex)})
    return response

def live_path(p,t):
    return p/("MayakLive.json" if not t.startswith("godot") else ".godot/mayak_live.json")
def capture_editor(name):
    p,m,d=load(name)
    path=live_path(p,m['target'])
    require(path.is_file(),"Take a snapshot in the Mayak editor panel first")
    snapshot=read(path)
    require("items" in snapshot and type(snapshot["items"]) is list,"Snapshot error")
    return {"mtime":path.stat().st_mtime,"source":str(path),"recorded":snapshot}

def merge_live(name):
    p,m,d=load(name)
    live=capture_editor(name)['recorded']
    require(not live.get("unsupported"),"Some transforms or nodes cannot be transferred. Check "+", ".join(str(x)for x in live.get("unsupported",[])))
    if live.get("source_file_hash"):
        require(live["source_file_hash"]==filehash(path_scene(p,m['target'])),"The layout has changed since the snapshot")
    for k in ('theme','movement','scenery'):
        if k in live:d[k]=live[k]
    by={i["id"]:i for i in d["items"]}
    ids=[i.get('id')for i in live['items']]
    require(len(ids)==len(set(ids)) and set(ids)==set(by),"The object list changed. Only transforms of known objects can transfer automatically. Check the snapshot.")
    require(live.get("units")=="mayak_m","Coordinates must be in meters")
    for item in live["items"]:
        require(item.get('kind',by[item['id']]['kind'])==by[item['id']]['kind'],"Type changed "+item["id"])
        for key in ["position","yaw","size","color","solid"]:
            if key in item:by[item['id']][key]=item[key]
    return validate(d,m['target'])

def roots(name):
    p,m,d=load(name)
    return p/("project.godot" if m['target'].startswith("godot") else "Mayak.uproject" if m['target']=="unreal" else ".")

def transfer(doc,key,target,source="",template="custom",geometry=False):
    require(target in TARGETS,"Unknown workshop")
    require(not subfolder(key,False).exists(),"Project ID already exists. The original files are unchanged")
    proxies=[]
    if geometry:
        require(target in ('unity','unreal'),"Replacing external models is only needed when switching engines")
        doc,proxies=flatten(doc)
    validate(doc,target)
    parent=stage_dir()
    # Reserved temporary location is in the studio, never inside another project.
    temp=stage_dir(BASE/"Cache"/"drafts")/uuid.uuid4().hex
    temp.mkdir()
    require(temp.resolve().is_relative_to(BASE.resolve()/"Cache"/"drafts"),"Invalid path")
    if target.startswith("godot"):
        from godot_project import emit
        emit(doc,temp,target,PRE,TEMPLATES)
        for entry in doc["items"]:
            if not entry["asset"]:continue
            file=entry["asset"]
            ext=LIB/file
            own=source and (subfolder(source)/"models"/file).is_file()
            if own:ext=subfolder(source)/"models"/file
            require(ext.is_file() and filehash(ext)==file.split('.')[0],"Missing library asset "+file)
            (temp/"models").mkdir(exist_ok=True)
            shutil.copyfile(ext,temp/"models"/file)
            if (LIB/(file+".json")).is_file():shutil.copyfile(LIB/(file+".json"),temp/"models"/(file+".credit.json"))
    else:
        folder=PRE/target
        require(folder.is_dir(),"Template not found")
        shutil.copytree(folder,temp,dirs_exist_ok=True,ignore=shutil.ignore_patterns('*.pyc','__pycache__','.godot','*.uid'))
    save(path_scene(temp,target),doc)
    save(temp/"mayak.json",{"format":1,"key":key,"target":target,"template":template,"origin":source,"proxies":proxies,"created":time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())})
    save(temp/"placement.json",{"dimension":doc['dimension'],"target":target,"items":[dict(id=i['id'],kind=i['kind'],**native(i,target))for i in doc['items']]})
    dest=subfolder(key,False)
    require(not dest.exists() and dest.parent==parent and temp.parent.resolve()==(BASE/"Cache"/"drafts").resolve(),"Project already exists")
    temp.rename(dest)
    return info(key)
def seed():
    """Generate stock layouts, never copy local projects or overwrite any key."""
    created=[]
    kept=[]
    for key,target,label in [
        ("Ink","godot2d","Sunset Line"),
        ("Atrium","godot3d","Sun Gate"),
        ("AtriumUnity","unity","Sun Gate"),
        ("AtriumUnreal","unreal","Sun Gate"),
    ]:
        if subfolder(key,False).exists():
            kept.append(key)
            continue
        doc=make("godot2d" if target=="godot2d" else "godot3d",label,"sample")
        transfer(doc,key,target,template="sample")
        created.append(key)
    return {"created":created,"kept":kept}

def create(target,key,label,template="sample"):
    return transfer(make(target,label,template),key,target,template=template)
def fork(name,key,target=None,ops=None,label=None,expected=None,live=False,geometry=False):
    p,m,d=load(name)
    oldhash=digest(d)
    if expected is not None:require(expected==oldhash,"The scene has changed. Read the current revision first")
    if live:
        base_doc=d
        d=merge_live(name)
    after=apply(d,ops) if ops is not None else copy.deepcopy(d)
    if label:after['title']=title(label)
    response=transfer(after,key,target or m['target'],source=name,template="fork",geometry=geometry)
    response["diff"]=diff(base_doc if live else d,after)
    require(digest(load(name)[2])==oldhash,"Source scene changed during the operation")
    return response

def plan(name,ops):
    p,m,d=load(name)
    out=validate(apply(d,ops),m['target'])
    return {'base_hash':digest(d),'diff':diff(d,out),'warnings':checks(out),'new_hash':digest(out)}

def offer_path(p,t):
    return p/(".godot/mayak_proposal.json" if t.startswith("godot") else "MayakProposal.json")

def send_offer(name,ops,expected):
    p,m,d=load(name)
    require(digest(d)==expected,"Revision mismatch")
    require(isinstance(ops,list) and all(type(i)==dict and i.get('op')=="set" and isinstance(i.get('values'),dict) and set(i['values'])<={'position','yaw','size'} for i in ops),"The editor accepts position, rotation and size proposals")
    data=plan(name,ops)
    changes=data["diff"]["edited"]
    require(changes,"The scene will stay unchanged")
    require(not any(i["kind"]=="spawn" and "size" in changes.get(i["id"],{}) for i in d["items"]) or m["target"].startswith("godot"),"Change the spawn capsule size in a new variant")
    slot=offer_path(p,m["target"])
    require(not slot.exists(),"The previous proposal is still waiting for review in the editor")
    slot.parent.mkdir(parents=True,exist_ok=True)
    require(slot.resolve().is_relative_to(p.resolve()),"Proposal file is outside the project")
    require(digest(load(name)[2])==expected,"The scene changed before the write")
    packet={"source_file_hash":filehash(path_scene(p,m['target'])),"changes":changes,"id":uuid.uuid4().hex[:12]}
    next_step="Mayak panel in Godot"
    if m['target'] in ("unity","unreal"):
        rows=[]
        current={x["id"]:x for x in d["items"]}
        for k,values in changes.items():
            parts=current[k]
            rows.append({"id":k,"before":parts,"after":{**parts,**{f:v["to"]for f,v in values.items()}},
                        "move":"position"in values,"turn":"yaw"in values,"resize":"size"in values})
        packet["edits"]=rows
        next_step="Unity • Mayak → 3 Review proposal" if m['target']=="unity" else "Unreal Editor • Mayak → 3 Review proposal"
    tmp=slot.with_name("Staging_"+packet["id"]+".tmp")
    save(tmp,packet)
    # Windows rename without replace is the commit. A concurrent offer cannot be overwritten.
    if os.name=="nt":
        try:tmp.rename(slot)
        except FileExistsError as err:raise StudioError("Another proposal arrived at the same time") from err
    else:os.link(tmp,slot)
    return {**data,"file":str(slot),"id":packet["id"],"next":next_step}
