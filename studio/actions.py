"""Launchers and testable processes. Runs only the selected engine, never installs it."""
from __future__ import annotations
import os,sys,subprocess,uuid,re,datetime,shutil,time
from pathlib import Path
import projects as pj
from projects import BASE, PRE, GODOT, TEMPLATES, REPORT, FLAGS, require, load, save, filehash, find_editor, read, digest, path_scene

def exe_window(p):
    candidate=p.with_name(p.name.replace("_console.exe",".exe"))
    return candidate if candidate.is_file() else p
def studio_version():
    h=__import__('hashlib').sha256()
    for f in sorted(list((BASE/'studio').glob('*.py'))+[f for f in PRE.rglob('*')if f.is_file() and not f.name.endswith(('.pyc','.uid','.import'))]):
        h.update(f.relative_to(BASE).as_posix().encode())
        h.update(bytes.fromhex(filehash(f)))
    return h.hexdigest()[:16]

def engine_errors(out):
    return [l for l in out.splitlines() if re.search(r"(?:^|\s)(?:ERROR|SCRIPT ERROR|FATAL|Parse Error|Failed to load)\s*:",l,re.I)]

def record(args,p,log,limit=160,verdict=True):
    log.parent.mkdir(parents=True,exist_ok=True)
    editor_log=next((Path(str(a).split("=",1)[1]) for a in args if str(a).startswith("-abslog=")),log)
    if "-logFile" in args:
        editor_log=Path(args[args.index("-logFile")+1])
    try:
        res=subprocess.run([str(a)for a in args],cwd=str(p),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=limit,creationflags=FLAGS)
    except subprocess.TimeoutExpired as ex:
        save(log,(ex.output or b'').decode('utf8','replace'))
        raise ValueError("Timed out. "+str(editor_log if editor_log.is_file() else log)) from ex
    out=res.stdout.decode("utf8","replace")
    save(log,out)
    bad=engine_errors(out)
    if res.returncode or verdict and bad:
        raise ValueError("Engine error. "+(bad[0][:190] if bad else str(res.returncode))+" • "+str(editor_log if editor_log.is_file() else log))
    return out

def runtime(name,isolated=False):
    p,m,d=load(name)
    kind=m["target"]
    if kind.startswith("godot") and not isolated:
        return p,kind,False
    renderer="godot2d" if d['dimension']=="2d" else "godot3d"
    if isolated:
        require(not any(x['asset'] for x in d['items']),"Use the local capture command to check a project with external assets")
        require(all(max(x['size'])<=300 for x in d['items']),"Use the interactive window for larger scenes")
    # Only the spatial JSON is processed. No foreign editor code runs during preview.
    from godot_project import emit
    pv=pj.stage_dir(BASE/"Cache"/"Previews")/(digest(d)[:20]+"_"+studio_version()+("_"+uuid.uuid4().hex[:8] if isolated else ""))
    if not (pv/"mayak_preview.ready").is_file():
        pv.mkdir(exist_ok=True)
        require(pv.resolve().is_relative_to((BASE/"Cache"/"Previews").resolve()),"Path is outside the preview folder")
        emit(d,pv,renderer,PRE,TEMPLATES)
        save(pv/"scene.json",d)
        save(pv/"mayak_preview.ready","Godot spatial preview • "+name)
    return pv,renderer,True

def available(engine):
    path=find_editor(engine)
    if not path and engine.startswith("godot"):raise ValueError("Godot 4.7+ not found. Set MAYAK_GODOT or use the portable Windows release.")
    require(path is not None,"Editor "+pj.LABELS[engine]+" was not found. You can still open the project folder and preview its layout in Godot")
    return path

def import_editor(common,folder,log):
    """Allow one longer scan only for the precise EditorNode shutdown diagnostic."""
    args=common+["--editor","--quit-after","60","--max-fps","60"]
    # record still stops on timeout and non-zero exit. Read this exact process output.
    out=record(args,folder,log,verdict=False)
    errors=engine_errors(out)
    if not errors:
        return
    if (len(errors)==1 and errors[0].strip()=='ERROR: Parameter "singleton" is null.'
            and 'at: is_cmdline_mode (editor/editor_node.cpp:' in out
            and 'loading_editor_layout' in out):
        record(common+["--editor","--quit-after","180","--max-fps","60"],
               folder,log.with_suffix(".retry.log"))
        return
    raise ValueError("Engine error. "+errors[0][:190]+" • "+str(log))

def gd_import(folder,refresh=False):
    exe=available("godot3d")
    if refresh or not (folder/'.godot/imported').exists() or not (folder/'art/GolosText.ttf.import').exists():
        log=BASE/"Cache"/"Logs"/(folder.name+"_import.log")
        # Step the editor through startup. Immediate --import exit can race EditorNode shutdown.
        common=[exe,"--headless","--path",folder,"--audio-driver","Dummy"]
        import_editor(common,folder,log)
        files=[folder/"art/GolosText.ttf",folder/"art/Alegreya.ttf",folder/"art/mark.svg"]
        files.extend(x for x in (folder/"models").glob("*") if x.suffix in (".glb",".png"))
        def complete():
            return all((not x.is_file()) or x.with_suffix(x.suffix+".import").is_file() for x in files)
        if not complete():
            # A larger model may still need an explicit, blocking scan.
            record(common+["--import"],folder,log.with_suffix(".models.log"),320)
        require(complete(),"Godot has not imported all required assets. Check "+str(log))
    return exe


def run_map(name,test=False):
    """Open an existing generated map in Unreal game mode, or check it in a short headless run."""
    p,meta,doc=load(name)
    require(meta["target"]=="unreal","Select an Unreal project")
    editor=available("unreal")
    info=p/"MayakBuilt.json"
    require(info.is_file(),"Create and save a .umap first")
    level=read(info).get("level","")
    require(re.fullmatch(r"/Game/Mayak/Maps/Workshop_[a-f0-9]{12}",level),"Unexpected map name")
    path=p/"Content"/(level[6:]+".umap")
    require(path.is_file() and path.resolve().is_relative_to(p.resolve()),"Saved map not found")
    cmd=[editor,p/"Mayak.uproject",level,"-game","-NoSplash","-NoP4","-NoLiveCoding"]
    if not test:
        proc=subprocess.Popen([str(a)for a in cmd+["-windowed","-ResX=1344","-ResY=806"]],cwd=p,
                  creationflags=FLAGS,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return {"engine":"unreal","mode":"game","map":level,"pid":proc.pid}
    folder=pj.stage_dir(REPORT/"Native"/unique(name+"_RunMap"))
    log=folder/"Game.log"
    cmd+=["-unattended","-NoSound","-nullrhi","-benchmark","-fps=30","-benchmarkseconds=3","-abslog="+(log).as_posix()]
    record(cmd,p,folder/"Process.log",900,False)
    raw=log.read_text("utf8",errors="replace")
    require("LogLoad: LoadMap: "+level in raw and "Bringing World "+level in raw
            and "Engine is initialized" in raw and "Fatal error:" not in raw,
            "Could not confirm that the map entered play. Check "+str(log))
    result={"engine":"unreal","mode":"game","map":level,"started":True,"rendered":False,"log":str(log)}
    save(folder/"map.json",result)
    return result

def manual(name,what):
    p,m,d=load(name)
    t=m["target"]
    preview=False
    if what=="folder":
        os.startfile(str(p))
        return {"ok":True,"action":"folder","path":str(p)}
    if what=="editor":
        exe=available(t)
        if t.startswith("godot"):
            gd_import(p)
            args=[exe_window(exe),"--path",p,"--editor","res://Level.tscn"]
        elif t=="unity":args=[exe,"-projectPath",p]
        else:
            args=[exe,str(p/"Mayak.uproject")]
            if (p/'MayakBuilt.json').is_file():
                level=read(p/'MayakBuilt.json').get('level','')
                if re.fullmatch('/Game/Mayak/Maps/Workshop_[a-f0-9]{12}',level):args+=[level]
    elif what=="play":
        p,t,preview=runtime(name)
        exe=gd_import(p)
        args=[exe_window(exe),"--path",p,"--windowed"]
    else:raise ValueError("Unknown command")
    spawned=subprocess.Popen([str(a)for a in args],cwd=p,creationflags=FLAGS,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return {"ok":True,"action":what,"pid":spawned.pid,"engine":t,"preview":preview,"path":str(p)}

def unique(name):
    return name+"_"+time.strftime("%Y%m%d_%H%M%S")+"_"+uuid.uuid4().hex[:5]

def build(name):
    p,m,d=load(name)
    t=m["target"]
    exe=available(t)
    job=pj.stage_dir(BASE/"Builds"/unique(name))
    result={"target":t,"path":str(job)}
    log=job/"Build.log"
    if t.startswith("godot"):
        gd_import(p,refresh=True)
        dest=job/(name+".exe")
        record([exe,"--headless","--path",p,"--audio-driver","Dummy","--export-release","Windows Desktop",dest],p,log,320)
        pack=dest.with_suffix('.pck')
        require(dest.is_file() and pack.is_file() and pack.stat().st_size>1024,"The build did not produce an EXE and a PCK")
        shutil.copytree(p/'Licenses',job/'Licenses')
        if (p/'models').is_dir():
            for f in (p/'models').glob("*.credit.json"):shutil.copy2(f,job/"Licenses"/f.name)
        record([dest,"--headless","--audio-driver","Dummy","--quit-after","21"],job,job/"Smoke.log",65)
        result.update(exe=str(dest),sha256=filehash(dest),pck_sha256=filehash(pack),smoke=True,kind="windows")
    elif t=="unity":
        require(not (p/"Temp/UnityLockfile").exists(),"Close this project in the editor before running a batch build")
        logs=job/'UnityEditor.log'
        record([exe,"-batchmode","-quit","-projectPath",p,"-executeMethod","Mayak.EditorTools.MayakWindow.Build","-logFile",logs],p,log,1100,False)
        text=logs.read_text("utf-8",errors="replace")
        scene=re.search(r"MAYAK_SCENE (Assets/Mayak/Generated/Workshop(?: \d+)?\.unity) objects=(\d+)",text)
        require(scene and (p/scene.group(1)).is_file() and int(scene.group(2))==len(d['items']),"Check the build in "+str(logs))
        result.update(scene=str(p/scene.group(1)),kind="unity_scene")
    else:
        old=p/"MayakBuilt.json"
        before=old.stat().st_mtime_ns if old.is_file() else 0
        record([exe,p/"Mayak.uproject","-unattended","-NoSplash","-NoSound","-NoP4","-ExecutePythonScript="+(p/"Content/Python/mayak_build.py").as_posix(),"-abslog="+(job/'Unreal.log').as_posix()],p,log,1500,False)
        require(old.exists() and old.stat().st_mtime_ns>before,"The editor did not confirm map creation")
        doc=read(old)
        require(re.fullmatch('/Game/Mayak/Maps/Workshop_[a-f0-9]{12}',doc["level"]),"Unexpected map name")
        scene=p/"Content"/(doc['level'][6:]+".umap")
        require(scene.is_file() and doc["count"]==len(d["items"]) and doc["source_file_hash"]==filehash(path_scene(p,t)),"Check the Unreal output")
        result.update(scene=str(scene),warnings=doc.get('warnings',[]),kind="unreal_map")
    save(job/'report.json',result)
    return result


def export_windows(name):
    """Export the last generated, saved scene to a new Windows player directory."""
    p,meta,doc=load(name)
    target=meta["target"]
    if target.startswith("godot"):
        return build(name)
    if target=="unreal":
        from unreal_export import package
        return package(p,available(target),available("godot3d"),unique(name+"_Win64"),record)
    require(target=="unity","Unsupported export target")
    exe=available(target)
    require(not (p/"Temp/UnityLockfile").exists(),"Close this Unity project before exporting")
    require((p/"Assets/Mayak/Editor/MayakPlayer.cs").is_file(),"Make a new variant to use the current Unity exporter")
    marker=p/"MayakScene.txt"
    if not marker.is_file():
        build(name)
    scene=marker.read_text("utf-8-sig").strip()
    require(re.fullmatch(r"Assets/Mayak/Generated/Workshop(?: \d+)?\.unity",scene)
            and (p/scene).is_file() and (p/scene).resolve().is_relative_to(p.resolve()),
            "Create a new Unity scene first")
    job=pj.stage_dir(BASE/"Builds"/unique(name+"_Windows"))
    app=job/"Player/Mayak.exe"
    log=job/"UnityEditor.log"
    record([exe,"-batchmode","-quit","-projectPath",p,"-executeMethod",
            "Mayak.EditorTools.MayakPlayer.ExportBatch","-mayakScene",scene,
            "-mayakPlayer",app,"-logFile",log],p,job/"Build.log",2700,False)
    require(app.is_file() and "MAYAK_PLAYER_READY "+scene in log.read_text("utf8",errors="replace"),
            "The Windows player did not finish. See "+str(log))
    smoke=job/"Player.log"
    record([app,"-batchmode","-nographics","-mayakSmoke","-logFile",smoke],
           app.parent,job/"Smoke.log",100,False)
    output=smoke.read_text("utf8",errors="replace")
    require("MAYAK_PLAYER_SMOKE frames=60" in output and not re.search(r"(?m)^\w+Exception:",output),
            "The player did not pass the startup test. See "+str(smoke))
    result={"target":target,"scene":scene,"path":str(job),"exe":str(app),
            "sha256":filehash(app),"smoke":True,"frames":60,"kind":"windows"}
    save(job/"report.json",result)
    return result


def native_frame(name):
    """Render the last saved scene in the actual engine. Never substitute a preview."""
    p,meta,doc=load(name)
    t=meta["target"]
    if t.startswith("godot"):
        return capture(name,ui=False)
    exe=available(t)
    if t=="unity":
        require(not (p/"Temp/UnityLockfile").exists(),"Close this Unity project before capturing")
        require((p/"MayakScene.txt").is_file(),"Create a .unity scene first")
        require((p/"Assets/Mayak/Editor/MayakFrame.cs").is_file(),"Create a fresh version for native frame capture")
        scene=(p/"MayakScene.txt").read_text("utf-8-sig").strip()
        require(re.fullmatch(r"Assets/Mayak/Generated/Workshop(?: \d+)?\.unity",scene)
                and (p/scene).is_file() and (p/scene).resolve().is_relative_to(p.resolve()),
                "Select a generated workshop scene")
        job=pj.stage_dir(REPORT/"Frames"/unique(name+"_"+t))
        png=job/"Frame.png"
        logs=job/"Editor.log"
        record([exe,"-batchmode","-quit","-projectPath",p,"-executeMethod","Mayak.EditorTools.MayakFrame.Render",
                "-mayakFrame",png,"-logFile",logs],p,job/"Process.log",1200,False)
        require("MAYAK_NATIVE_FRAME "+scene in logs.read_text("utf8",errors="replace"),
                "No Unity camera result. Check "+str(logs))
    else:
        require((p/"MayakBuilt.json").is_file(),"Create a .umap first")
        scene=read(p/"MayakBuilt.json")["level"]
        require(re.fullmatch(r"/Game/Mayak/Maps/Workshop_[a-f0-9]{12}",scene),"Unexpected map")
        script=p/"Content/Python/mayak_frame.py"
        require(script.is_file(),"Create a fresh version to use the Unreal camera")
        job=pj.stage_dir(REPORT/"Frames"/unique(name+"_"+t))
        png=job/"Frame.png"
        logs=job/"Editor.log"
        request=uuid.uuid4().hex[:16]
        shot=p/"Saved/MayakShots"/(request+".png")
        require(not shot.exists() and shot.resolve().is_relative_to(p.resolve()),"Invalid capture path")
        record([exe,p/"Mayak.uproject","-unattended","-NoSplash","-NoSound","-NoP4",
                "-NoLiveCoding","-MayakCapture="+request,"-ExecutePythonScript="+(script).as_posix(),
                "-abslog="+(logs).as_posix()],p,job/"Process.log",1800,False)
        require("MAYAK_NATIVE_FRAME "+scene in logs.read_text("utf8",errors="replace") and shot.is_file(),
                "No Unreal camera result. Check "+str(logs))
        shutil.copyfile(shot,png)
    from assets import check_png
    check_png(png)
    require(png.stat().st_size>1200,"Empty frame")
    result={"name":name,"path":str(png),"engine":t,"preview":False,"ui":False,"scene":scene,"sha256":filehash(png)}
    save(job/"frame.json",result)
    save(BASE/"Cache/Thumbnails"/(name+".json"),{"hash":digest(doc),"file":str(png),"native":t})
    return result

def capture(name,ui=True,isolated=False):
    p,t,preview=runtime(name,isolated)
    exe=gd_import(p)
    job=pj.stage_dir(REPORT/"Frames"/unique(name))
    png=job/"Frame.png"
    cmd=[exe,"--path",p,"--windowed","--position","-4580,-3400","--resolution","1440x864","--fixed-fps","60","--disable-vsync","--audio-driver","Dummy","--quit-after","135","--script",BASE/'studio/capture.gd',"--",png,"show" if ui else "hide"]
    out=record(cmd,p,job/"godot.log",120)
    require("MAYAK_FRAME 0" in out and png.exists() and png.stat().st_size>1200,"Snapshot failed. "+str(job))
    result={"name":name,"path":str(png),"engine":t,"preview":preview,"ui":ui,"sha256":filehash(png)}
    save(job/"frame.json",result)
    if not isolated and not ui:
        save(BASE/"Cache/Thumbnails"/(name+".json"),{"hash":digest(load(name)[2]),"file":str(png)})
    return result

def test_run(name):
    p,t,preview=runtime(name)
    exe=gd_import(p)
    job=pj.stage_dir(REPORT/"Runs"/unique(name))
    cmd=[exe,"--headless","--path",p,"--audio-driver","Dummy","--fixed-fps","60","--quit-after","660","--script",BASE/"Verification/walk.gd"]
    data=record(cmd,p,job/"walk.log",80)
    rows=[l for l in data.splitlines() if l.startswith('MAYAK_WALK ')]
    require(rows,"The scene did not return a movement trace")
    result=pj.json.loads(rows[-1][11:])
    result.update(key=name,preview=preview,engine=t,file=str(job/"walk.json"))
    save(job/"walk.json",result)
    return result

def open_special(place):
    items={"projects":BASE/"Projects","root":BASE,"guide":BASE/"Guide.html","report":REPORT,
           "assets":BASE/"Assets","builds":BASE/"Builds","examples":BASE/"Examples","reference":BASE/"Documentation"/"Interface.html"}
    if place in ("projects","assets","report","builds"):pj.stage_dir(items[place])
    dest=items.get(place)
    require(dest and dest.exists(),"Local asset not found")
    os.startfile(str(dest))
    return {"ok":True,"path":str(dest)}

def blender_exe():
    paths=[]
    if pj.setting("MAYAK_BLENDER"):paths.append(Path(pj.setting("MAYAK_BLENDER")))
    if shutil.which("blender"):paths.append(Path(shutil.which("blender")))
    folder=Path(os.environ.get('PROGRAMFILES','C:/Program Files'))/"Blender Foundation"
    paths.extend(sorted(folder.glob("Blender */blender.exe"),reverse=True))
    return next((x for x in paths if x.is_file() and x.name.lower()=="blender.exe"),None)


def twinmotion_exe():
    """Check local installation metadata without starting a launcher or signing in."""
    paths=[]
    if pj.setting("MAYAK_TWINMOTION"):
        paths.append(Path(pj.setting("MAYAK_TWINMOTION")))
    tracker=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/"AppData/Local")))/"com.epicgames.eglv2/installations.jsonl"
    states={}
    if tracker.is_file():
        try:
            with tracker.open(encoding="utf-8-sig") as file:
                for line in file:
                    if "twinmotion" not in line.lower():continue
                    try:
                        row=__import__("json").loads(line)
                        base=Path(row["dir"])
                        candidate=(base/row["launchExecutable"]).resolve()
                        if base.is_absolute() and candidate.is_relative_to(base.resolve()):
                            states[candidate]=row.get("complete") is True
                    except (OSError,ValueError,KeyError,TypeError):continue
        except (OSError,UnicodeError):pass
    paths.extend(sorted(states,reverse=True))
    for root in (Path(os.environ.get("ProgramFiles","C:/Program Files"))/"Epic Games",Path.home()/"Epic Games"):
        paths.extend(sorted(root.glob("Twinmotion*/Twinmotion/Binaries/Win64/Twinmotion*Shipping.exe"),reverse=True))
    for p in paths:
        if (p.name.lower() in ("twinmotion.exe","twinmotion-win64-shipping.exe",
               "twinmotioncookededitor-win64-shipping.exe") and p.is_file() and states.get(p.resolve(),True)):
            return p.resolve()
    return None


def open_twinmotion(path):
    layout=Path(path).resolve()
    require(layout.name=="Layout.glb" and layout.is_file() and layout.is_relative_to((BASE/"Builds").resolve()),
            "Select a generated GLB")
    editor=twinmotion_exe()
    require(editor,"Twinmotion not found. Check MAYAK_TWINMOTION")
    proc=subprocess.Popen([str(editor)],cwd=editor.parent,creationflags=FLAGS,stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return {"pid":proc.pid,"geometry":str(layout),"next":"Choose Import > Geometry and paste the copied GLB path"}


def prepare_twinmotion(name):
    result=model_layout(name)
    result.update(editor=str(twinmotion_exe() or ""),imported=False,
                  next="Open Twinmotion and use Import > Geometry with Layout.glb. Keep hierarchy.")
    return result

def model_layout(name):
    p,m,d=load(name)
    require(d["dimension"]=="3d","Layout export requires a 3D project")
    require(not any(i['asset'] for i in d["items"]),"This exporter handles layout geometry. Import the external assets in models separately")
    executable=blender_exe()
    require(executable,"Blender 5.2 not found. Check MAYAK_BLENDER")
    job=pj.stage_dir(BASE/"Builds"/unique(name+"_Layout"))
    uid=uuid.uuid4().hex
    save(job/"request.json",{"scene":d,"run":uid,"project":name})
    record([executable,"--background","--factory-startup","--disable-autoexec","--python-exit-code","1","--python",BASE/'studio/to_blender.py',"--",job],job,job/"Blender.log",210,False)
    data=read(job/"Layout.json")
    require(data["run"]==uid and data["geometry_check"]=="PASS" and data["export_verify"]["ok"],"Check Mesh-check.json")
    require((job/"Layout.blend").is_file()and (job/"Layout.glb").is_file(),"Output files not found")
    data["glb_sha256"]=filehash(job/"Layout.glb")
    save(job/"Layout.json",data)
    guide=BASE/"Documentation/Twinmotion.md"
    if guide.is_file():shutil.copyfile(guide,job/"Twinmotion.md")
    return {"blend":str(job/'Layout.blend'),"glb":str(job/'Layout.glb'),"info":str(job/'Layout.json'),"meshes":data['static_meshes'],"triangles":data['triangles'],"version":data["version"],"path":str(job)}
