"""Independent tests for scene and file invariants. No changes under Projects."""
from pathlib import Path
import sys,time,random,json,hashlib,copy,math
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/"studio"))
import projects as pj,scene,layouts,assets
rng=random.Random(175)
counts={"templates":0,"rejected":0,"inversions":0,"ops":0,"versions":0}
def invalid(task,*args,**kw):
    try:task(*args,**kw)
    except ValueError:counts["rejected"]+=1;return
    raise AssertionError(("unexpected success",task.__name__,args))
for target in scene.TARGETS:
    for template in ['sample','measure','blank']:
        doc=layouts.make(target,"Data validation",template)
        assert len([o for o in doc['items'] if o['kind']=="spawn"])==1
        assert not scene.checks(doc)
        first=scene.dump(doc)
        clone=scene.apply(doc,[{"op":"scene","values":{"theme":"night","movement":{"speed":7}}}])
        assert scene.dump(doc)==first and clone['theme']=='night' and doc['theme']!='night'
        invalid(scene.apply,doc,[{"op":"remove","id":"PlayerStart"}])
        invalid(scene.apply,doc,[{"op":"clone","id":"PlayerStart","as":"Start2"}])
        invalid(scene.apply,doc,[{"op":"set","id":"PlayerStart","values":{"size":[1,2,-3]}}])
        invalid(scene.apply,doc,[{"op":"set","id":"PlayerStart","values":{"yaw":float("nan")}}])
        invalid(scene.apply,doc,[{"op":"add","kind":"box","id":"playerstart"}])
        invalid(scene.apply,doc,[{"op":"scene","values":{"movement":{"unknown":2}}}])
        invalid(scene.apply,doc,[{"op":"add","kind":"box","id":"bad.name"}])
        invalid(scene.apply,doc,[{"op":"set","id":"PlayerStart","values":{"solid":True}}])
        assert scene.dump(doc)==first
        counts["templates"]+=1
for k in ['../Work','..','X:/Asset','a\\b','\\','.test','prn','con','nul','LPT2','com1','a/b','X$','X'*58,'','__x']:
    invalid(pj.subfolder,k,False)
for k in range(3000):
    p=[rng.uniform(-1500,1500)for _ in range(3)]
    s=[rng.uniform(.016,520)for _ in range(3)]
    yaw=rng.uniform(-360,360)
    a=scene.part("box","Piece",p,s,yaw=yaw)
    for engine in scene.TARGETS:
        x=scene.native(a,engine)
        xyz=x["position"];whd=x["size"]
        if engine=="godot2d":
            position=[xyz[0]/64,-xyz[1]/64]
            dims=[whd[0]/64,whd[1]/64]
        elif engine=="godot3d":
            position=[xyz[0],xyz[1],-xyz[2]]
            dims=whd
        elif engine=="unity":position=xyz;dims=whd
        else:
            position=[xyz[1]*.01,xyz[2]*.01,xyz[0]*.01]
            dims=[whd[1]*.01,whd[2]*.01,whd[0]*.01]
        assert abs(x['rotation']*(-1 if engine=="godot3d"else 1)-yaw)<1e-6
        assert math.dist(position,p[:len(position)])<1e-7 and math.dist(dims,s[:len(dims)])<1e-7
        counts["inversions"]+=1
    if k<400:
        doc=layouts.make("godot3d","Test","blank")
        before=copy.deepcopy(doc)
        ops=[{"op":"add","kind":"box","id":"Piece","values":{"position":p,"size":s,"yaw":yaw}},{"op":"clone","id":"Piece","as":"Piece2"},{"op":"remove","id":"Piece"}]
        assert scene.apply(doc,ops)["items"][-1]["position"]==p and doc==before
        counts["ops"]+=1
pj.WORK=base/"Cache"/"tests"/("data-"+str(time.time_ns()))/"Projects"
one=pj.create("godot3d","SceneA","Trial")
initial=one["hash"]
changes=pj.read(base/"Examples/widen.json")
staged=pj.plan("SceneA",changes)
assert staged["base_hash"]==initial and len(staged['diff']['edited'])==10
for t,key in [("godot3d","SceneB"),("unity","SceneC"),("unreal","SceneD")]:
    second=pj.fork("SceneA",key,t,ops=changes,expected=initial)
    assert second["hash"]==staged["new_hash"] and second["hash"]!=initial
    assert pj.info("SceneA")["hash"]==initial
    new=pj.send_offer(key,[{"op":"set","id":"PlayerStart","values":{"position":[1,0,-3]}}],second['hash'])
    assert pj.read(Path(new['file']))["source_file_hash"]==pj.filehash(pj.path_scene(Path(second["path"]),t))
    invalid(pj.send_offer,key,changes,second["hash"])
    assert pj.info(key)["pending_offer"]==new["id"]
    counts["versions"]+=1
invalid(pj.fork,"SceneA","SceneB")
invalid(pj.fork,"SceneA","NoWrite",target="godot2d")
invalid(pj.fork,"SceneA","NoWrite",expected="unknown")
invalid(pj.fork,"SceneA","NoWrite",expected="")
invalid(pj.fork,"SceneA","NoWrite",ops=[{"op":"set","id":"PlayerStart","values":{"position":[0,0,3000]}}])
assert not (pj.WORK/"NoWrite").exists()
assert pj.info("SceneA")['hash']==initial
assert len(pj.seed()["created"])==4
assert len(pj.seed()["kept"])==4
for name in ("Ink","Atrium","AtriumUnity","AtriumUnreal"):
    data=assets.inspect_existing(pj.WORK/name)
    assert data["mode"]=="read-only"
print(counts)
pj.save(base/"Reports"/"data-tests.json",counts)
