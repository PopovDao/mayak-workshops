"""Offline contract double, not Unreal. Exercises files, decision flow and actor transforms without rendering."""
import os,sys,types,json,copy,contextlib,time,datetime
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'studio'))
import projects as proj
trial=base/"Cache"/"tests"/"ue-contract"/str(time.time_ns())
proj.WORK=trial/"Projects"
info=proj.create("unreal","ReviewTest","Editor contract")
folder=Path(info["path"])
sys.path.insert(0,str(folder/"Content/Python"))
class XYZ:
    def __init__(self,x,y,z):self.x=x;self.y=y;self.z=z
    def array(self):return [self.x,self.y,self.z]
class Angle:
    def __init__(self,pitch=0,roll=0,yaw=0):self.pitch=pitch;self.roll=roll;self.yaw=yaw
class Component:
    def set_material(self,index,material):self.material=material
    def get_scaled_capsule_half_height(self):return 96.
    def set_light_color(self,col,b):self.col=col
    def set_attenuation_radius(self,r):self.r=r
    def set_intensity(self,v):self.v=v
    def set_editor_property(self,k,v):setattr(self,k,v)
class Actor:
    def __init__(self,typ,loc,rot):
        self.loc=loc;self.rot=rot;self.tags=[];self.label='';self.typ=typ;self.scale=XYZ(1,1,1);self.component=Component();self.modified=0
    def get_editor_property(self,k):return getattr(self,k)
    def set_editor_property(self,k,value):setattr(self,k,value)
    def set_actor_label(self,value):self.label=value
    def set_actor_location(self,loc,sweep,tele):self.loc=loc
    def set_actor_rotation(self,rot,tele):self.rot=rot;return True
    def set_actor_scale3d(self,scale):self.scale=scale
    def set_actor_enable_collision(self,b):self.solid=b
    def get_actor_location(self):return self.loc
    def get_actor_scale3d(self):return self.scale
    def get_actor_rotation(self):return self.rot
    def get_component_by_class(self,c):return self.component
    def modify(self):self.modified+=1
    def attach_to_actor(self,parent,*args):self.parent=parent;return True
class Subsystem:
    def __init__(self):self.levels=[];self.saved=0;self.objects=[];self.has_dirty=False
    def new_level(self,k):self.levels.append(k);self.objects=[];return True
    def get_dirty_map_packages(self):return [1] if self.has_dirty else []
    def save_current_level(self):self.saved+=1;return True
    def spawn_actor_from_class(self,cls,v,rot):
        a=Actor(cls,v,rot);self.objects.append(a);return a
    def spawn_actor_from_object(self,typ,v,rot):return self.spawn_actor_from_class(typ,v,rot)
    def get_all_level_actors(self):return self.objects
    def set_level_viewport_camera_info(self,*args):return None
    def does_asset_exist(self,k):return k in self.levels
    def save_loaded_asset(self,a):return True
    def create_asset(self,*args):return Component()
    def create_material_expression(self,*args):return Component()
    def connect_material_property(self,*args):return True
    def recompile_material(self,*args):pass
    def set_material_instance_parent(self,*args):pass
    def set_material_instance_vector_parameter_value(self,*args):return True
    def update_material_instance(self,*args):pass
    def get_asset_tools(self):return self
world=Subsystem()
class Change:
    history=[]
    def __init__(self,label):self.cancelled=False
    def __enter__(self):self.history.append(self);return self
    def cancel(self):self.cancelled=True
    def __exit__(self,*args):return False
em=types.ModuleType("unreal")
for name in ['LevelEditorSubsystem','EditorActorSubsystem','UnrealEditorSubsystem','PlayerStart','DirectionalLight','CameraActor','SkyAtmosphere','ExponentialHeightFog','SkyLight','PointLight','CapsuleComponent','PointLightComponent','StaticMeshComponent','DirectionalLightComponent','Material','MaterialExpressionVectorParameter','MaterialInstanceConstant']:setattr(em,name,name)
em.Rotator=Angle;em.Vector=XYZ;em.Name=str;em.LinearColor=lambda *v:v
em.get_editor_subsystem=lambda n:world
em.load_asset=lambda x:x
em.EditorLoadingAndSavingUtils=world;em.EditorAssetLibrary=world
em.AttachmentRule=types.SimpleNamespace(KEEP_WORLD=2)
em.AssetToolsHelpers=world;em.MaterialEditingLibrary=world;em.MaterialFactoryNew=Component;em.MaterialInstanceConstantFactoryNew=Component
em.MaterialProperty=types.SimpleNamespace(MP_BASE_COLOR=0)
em.log=lambda s:None
em.log_warning=lambda s:print("warning",s)
em.ScopedEditorTransaction=Change
em.AppMsgType=types.SimpleNamespace(YES_NO_CANCEL=3)
em.AppReturnType=types.SimpleNamespace(YES=1,NO=2,CANCEL=3)
choice=3
em.EditorDialog=types.SimpleNamespace(show_message=lambda *params:choice)
sys.modules["unreal"]=em
import mayak_build as b,mayak_snapshot as snap,mayak_review as rev,mayak_mapping as mapping
source,sha=mapping.read_source()
def fail(fn,contains):
    try:fn()
    except (RuntimeError,ValueError) as ex:
        if contains.lower() not in str(ex).lower():raise
    else:raise AssertionError(contains)
world.has_dirty=True
fail(b.build,"save")
assert not world.levels
world.has_dirty=False
level=b.build()
assert len(world.levels)==world.saved==1 and level["count"]==len(source["items"]) and not level["warnings"]
normal,active=snap.collect()
assert len(active)==73 and not normal["unsupported"]
for item in source["items"]:
    ob=active[item["id"]];pos=ob.loc
    x,y,z=item["position"]
    assert abs(pos.x-z*100)<.00001 and abs(pos.y-x*100)<.00001 and abs(pos.z-y*100-(96 if item["kind"]=="spawn" else 0))<.00001
    if item['kind']!='spawn':
        w,h,d=item['size'];assert ob.scale.array()==[d,w,h] and ob.solid==item['solid']
snap.snapshot()
assert proj.merge_live("ReviewTest")==source
ops=proj.read(base/'Examples/widen.json')
ops+=[{"op":"set","id":"PlayerStart","values":{"position":[1.1,.12,-4.7]}},{"op":"set","id":"RightBox","values":{"yaw":61}}]
queue=proj.send_offer("ReviewTest",ops,info["hash"])
path=Path(queue["file"])
rev.review()
assert path.exists() and not Change.history
choice=1
active['LeftPost'].loc.y-=10
fail(rev.review,"edited by hand")
assert not Change.history and path.exists()
active['LeftPost'].loc.y+=10
rev.review()
assert len(Change.history)==1 and not path.exists()
snap.snapshot()
live=proj.merge_live("ReviewTest")
assert live==proj.apply(source,ops)
assert proj.info("ReviewTest")["hash"]==info["hash"]
choice=2
q=proj.send_offer("ReviewTest",[{"op":"set","id":"Left0Pillar","values":{"yaw":21}}],info["hash"])
rev.review()
assert not Path(q["file"]).exists() and len(Change.history)==1
# Rebuild creates a new name even for the same document.
new=b.build()
assert new["level"]!=level["level"]
result={"nativeEditor":False,"execution":"Python contract double","items":len(active),"placed":True,"preventsDirtyMapReplacement":True,"modified":len(ops),"transactions":len(Change.history),"rejectedConflict":True,"rejectedDecline":True,"snapshotRestored":True,"distinctMaps":len(world.levels)}
proj.save(proj.REPORT/"Unreal-contract.json",result)
print(json.dumps(result))
