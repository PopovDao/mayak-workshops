"""Local library of self-contained models and images. Metadata never asserts rights by default."""
from pathlib import Path
import re, struct, time, json, hashlib, os, shutil, uuid
from projects import LIB, WORK, load, fork, require, read, save, filehash, valid_key, subfolder, stage_dir

def check_glb(path):
    size=path.stat().st_size
    with path.open("rb") as f:
        magic,fmt,n=struct.unpack("<4sII",f.read(12))
        require((magic,fmt,n)==(b'glTF',2,size),"Expected a GLB 2.0 file with a valid length")
        count,kind=struct.unpack("<I4s",f.read(8))
        require(kind==b'JSON' and 2<count<=16777216 and count%4==0,"Invalid JSON chunk")
        doc=json.loads(f.read(count))
        require(doc.get("asset",{}).get("version")=="2.0" and doc.get("meshes") and doc.get("nodes") and doc.get('scenes'),"The imported scene must contain geometry")
        require(doc.get("buffers") and len(doc["buffers"])==1 and "uri" not in doc["buffers"][0],"Embed buffers in the GLB")
        for image in doc.get("images",[]):
            require("bufferView" in image and not image.get("uri"),"Embed textures in the GLB")
        count,kind=struct.unpack("<I4s",f.read(8))
        require(kind==b'BIN\x00' and count+f.tell()==size and count>=doc["buffers"][0]["byteLength"],"Incomplete model data")
    return {"source_meshes":len(doc["meshes"]),"source_nodes":len(doc["nodes"]),"animations":len(doc.get("animations",[])),"images":len(doc.get("images",[]))}
def check_png(path):
    # Validate the signature, dimensions and CRCs without a platform-specific imaging dependency.
    import zlib
    seen_data=False
    header=None
    with path.open("rb") as f:
        require(f.read(8)==bytes.fromhex("89504e470d0a1a0a"),"Invalid PNG signature")
        while True:
            raw=f.read(8)
            require(len(raw)==8,"Truncated PNG")
            n,kind=struct.unpack(">I4s",raw)
            require(n<=128*1024**2,"Oversized PNG chunk")
            crc=zlib.crc32(kind)
            if header is None:
                require(kind==b"IHDR" and n==13,"Missing IHDR")
                head=f.read(13)
                width,height,depth,mode,compression,filter_type,interlace=struct.unpack(">IIBBBBB",head)
                require(0<width<=8192 and 0<height<=8192 and width*height<=32_000_000,"PNG limit is 8192 pixels per axis and 32 MP")
                require(compression==filter_type==0 and interlace in (0,1) and depth in {0:(1,2,4,8,16),2:(8,16),3:(1,2,4,8),4:(8,16),6:(8,16)}.get(mode,()),"Invalid PNG header")
                header={"width":width,"height":height}
                crc=zlib.crc32(head,crc)
            else:
                require(kind!=b"IHDR","Repeated IHDR")
                if kind==b"IDAT" and n:seen_data=True
                if kind==b"IEND":require(n==0 and seen_data,"Missing PNG pixel data")
                while n:
                    part=f.read(min(n,1048576))
                    require(part,"Truncated PNG data")
                    crc=zlib.crc32(part,crc)
                    n-=len(part)
            require(f.read(4)==struct.pack(">I",crc),"PNG checksum mismatch")
            if kind==b"IEND":
                require(not f.read(1),"Unexpected data after IEND")
                return header

def store(path,credit=""):
    p=Path(path).resolve()
    require(p.is_file() and 32<=p.stat().st_size<=128*1024**2,"File not found or larger than 128 MB")
    suffix=p.suffix.lower()
    require(suffix in (".png",".glb"),"Only PNG and self-contained GLB 2.0 files are supported")
    try:
        meta=check_png(p) if suffix==".png" else check_glb(p)
    except (KeyError,TypeError,AttributeError,IndexError,struct.error) as e:
        raise ValueError("Corrupt file "+p.name) from e
    fingerprint=filehash(p)
    name=fingerprint+suffix
    dest=stage_dir(LIB)/name
    if not dest.exists():
        part=dest.with_suffix("."+uuid.uuid4().hex[:12]+".part")
        shutil.copyfile(p,part)
        require(filehash(part)==fingerprint,"File changed during copy")
        part.replace(dest)
    require(filehash(dest)==fingerprint,"Asset checksum mismatch")
    meta_path=LIB/(name+".json")
    if meta_path.exists():
        return read(meta_path)
    entry={"asset":name,"original":p.name,"bytes":dest.stat().st_size,"credit":str(credit).strip()[:700] or "Check usage rights before release","recorded":time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),**meta}
    save(meta_path,entry)
    return entry

def library():
    return [read(i)for i in sorted(LIB.glob('*.json')) if re.fullmatch(r"[0-9a-f]{64}\.(png|glb)\.json",i.name)]

def attach(name,key,path=None,asset=None,label=None,position=None,size=None,credit="",solid=False):
    p,m,d=load(name)
    t=m["target"]
    require(t.startswith("godot"),"Direct import is available for Godot")
    require(not subfolder(valid_key(key),False).exists(),"Choose an unused project ID")
    d2=t=="godot2d"
    require((str(path or asset)).lower().endswith(".png" if d2 else ".glb"),"Use PNG for 2D and GLB for 3D")
    if path:
        data=store(path,credit)
        asset=data["asset"]
    else:
        require(asset is not None and re.fullmatch(r"[0-9a-f]{64}\.(png|glb)",asset),"Unknown file")
        data=read(LIB/(asset+".json"))
    names={x["id"].lower() for x in d["items"]}
    first=next(i for i in range(1,len(names)+2) if ("import"+str(i)).lower() not in names)
    new="Import"+str(first)
    start=next(x for x in d["items"]if x["kind"]=="spawn")["position"]
    if d2:
        w=min(2.7,2.7*data["width"]/data["height"])
        h=min(2.7,2.7*data["height"]/data["width"])
        size=size or [max(w,.015),max(h,.015),1.]
        pos=position or [start[0]+2.1,start[1]+size[1]*.5,0]
    else:
        size=size or [2.,2.,2.]
        pos=position or [start[0]+2.1,start[1]+size[1]*.5,start[2]+2.]
    ops=[{"op":"add","id":new,"kind":"sprite" if d2 else "mesh","values":{"position":pos,"size":size,"color":"FFFFFF","solid":solid,"asset":asset}}]
    info=fork(name,key,ops=ops,label=label)
    return {**info,"asset":data,"node":new}

def inspect_existing(folder):
    p=Path(folder).resolve()
    require(p.is_dir(),"Local folder does not exist")
    if (p/'project.godot').is_file():
        fmt="Godot"
        marker=p/"project.godot"
        code=[".gd",".cs",".tscn",".scn",".tres"]
        content=p
    elif (p/'Assets').is_dir() and (p/'ProjectSettings/ProjectVersion.txt').is_file():
        fmt="Unity"
        marker=p/"ProjectSettings/ProjectVersion.txt"
        code=[".unity",".cs",".prefab",".asmdef",".shader"]
        content=p/'Assets'
    elif list(p.glob("*.uproject")):
        fmt="Unreal Engine"
        marker=next(p.glob("*.uproject"))
        code=[".umap",".uasset",".cpp",".h",".py"]
        content=p/"Content"
    else:raise ValueError("Choose the project root containing project.godot, ProjectSettings or a .uproject file")
    exts={x:0 for x in code+[".glb",".fbx",".obj",".png",".wav",".ogg"]}
    scenes=[]
    n=0
    stop=False
    for rp,ds,fs in os.walk(content,followlinks=False):
        ds[:]=[d for d in ds if not d.startswith(".") and d not in ("node_modules","Library","Intermediate","Binaries","Saved","build","Build") and not (Path(rp)/d).is_symlink() and not getattr(Path(rp)/d,"is_junction",lambda:False)()]
        for f in fs:
            ext=Path(f).suffix.lower()
            if ext in exts:
                exts[ext]+=1
                if ext in [".tscn",".scn",".unity",".umap"] and len(scenes)<50:scenes.append((Path(rp)/f).relative_to(p).as_posix())
            n+=1
            if n>=40000:
                stop=True
                break
        if stop:break
    return {"path":str(p),"engine":fmt,"descriptor":str(marker.relative_to(p)),"counts":dict((k,v)for k,v in exts.items() if v),"example_scenes":scenes,"truncated":stop,"mode":"read-only","managed":(p/"mayak.json").is_file() and p.parent==WORK.resolve()}
