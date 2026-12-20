"""Called only in an isolated, factory-started Blender 5.2+ process. No live files opened."""
from pathlib import Path
import bpy, sys, json, math, struct
from mathutils import Matrix,Vector
args=sys.argv[sys.argv.index("--")+1:]
job=Path(args[0]).resolve()
if (not bpy.app.background or "--factory-startup" not in sys.argv or bpy.data.filepath
    or not (job/"request.json").is_file() or bpy.app.version<(5,2,0)):
    raise RuntimeError("An isolated Blender 5.2+ factory process is required")
request=json.loads((job/"request.json").read_text("utf8"))
doc=request["scene"]
dest=job/"Layout.blend"
out=job/"Layout.glb"
if dest.exists() or out.exists():raise RuntimeError("Output exists")
def log(name,value):
    (job/name).write_text(json.dumps(value,indent=2,ensure_ascii=False,default=str),"utf8")
log("Preflight.json",{"blender":bpy.app.version_string,"factory":True,"filepath":bpy.data.filepath,"stock_objects":[(a.name,a.type)for a in bpy.context.scene.objects]})
# Empty the isolated factory data only, never the user's interactive scene.
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name=doc["title"]
scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=1.0
geometry=bpy.data.collections.new("COL_Export")
markers=bpy.data.collections.new("COL_Reference")
scene.collection.children.link(geometry)
scene.collection.children.link(markers)
palette={}
def color(h):
    def lin(q):return q/12.92 if q<=.04045 else ((q+.055)/1.055)**2.4
    return [lin(int(h[j:j+2],16)/255)for j in (0,2,4)]+[1.]
def material(h):
    if h in palette:return palette[h]
    mat=bpy.data.materials.new("M_"+h)
    mat.diffuse_color=color(h)
    mat.use_nodes=True
    node=mat.node_tree.nodes.get("Principled BSDF")
    if node:
        node.inputs["Base Color"].default_value=mat.diffuse_color
        node.inputs["Roughness"].default_value=.76
    palette[h]=mat
    return mat
meshes=[]
refs=[]
positions={}
for item in doc["items"]:
    x,y,z=item["position"]
    w,h,d=item["size"]
    kind=item["kind"]
    if kind=="spawn":
        ob=bpy.data.objects.new("REF_"+item["id"],None)
        markers.objects.link(ob)
        ob.empty_display_type="SINGLE_ARROW"
        ob.empty_display_size=h
        ob.location=(x,z,y)
        ob["mayak_id"]=item["id"]
        ob["mayak_kind"]=kind
        refs.append(ob.name)
        continue
    if kind=="pillar":
        bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.5,depth=1,end_fill_type="TRIFAN",calc_uvs=True)
    elif kind in ("lamp","mark"):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=.5,calc_uvs=True)
    elif kind=="box":
        bpy.ops.mesh.primitive_cube_add(size=1,calc_uvs=True)
    else:raise RuntimeError("External assets require a separate model exchange")
    ob=bpy.context.object
    for group in list(ob.users_collection):group.objects.unlink(ob)
    geometry.objects.link(ob)
    ob.name="SM_"+item["id"]
    ob.data.name=ob.name
    # Bake yaw and dimensions into the mesh. The local origin rests at the base.
    ob.data.transform(Matrix.Translation(Vector((0.,0.,h*.5)))@Matrix.Rotation(-math.radians(item["yaw"]),4,'Z')@Matrix.Diagonal(Vector((w,d,h,1.))))
    ob.data.update()
    ob.location=(x,z,y-.5*h)
    ob["mayak_id"]=item["id"]
    ob["mayak_kind"]=kind
    ob["mayak_yaw"]=item["yaw"]
    ob.data.materials.append(material(item["color"]))
    meshes.append(ob.name)
    positions[ob.name]={"id":item["id"],"base_m":list(ob.location),"pivot":"bottom_center"}
bpy.context.view_layer.update()
if not meshes:raise ValueError("The layout has no geometry")
# Workbench uses material colour so the greybox is legible immediately on opening.
for scr in bpy.data.screens:
    for ar in scr.areas:
        if ar.type!="VIEW_3D":continue
        space=ar.spaces.active
        space.shading.type="SOLID"
        space.shading.color_type="MATERIAL"
        space.shading.show_cavity=True
        space.region_3d.view_location=(0.,1.,1.3)
        space.region_3d.view_distance=22.
        space.clip_end=5000.
checks={"objects":{},"verdict":"PASS"}
for key in meshes:
    ob=bpy.data.objects[key]
    data=ob.data
    data.calc_loop_triangles()
    count=len(data.loop_triangles)
    flags={
        "triangles":0<count<=520,
        "finite":all(math.isfinite(q) for v in data.vertices for q in v.co),
        "geometry":all(t.area>0 for t in data.loop_triangles),
        "material":len(data.materials)==1,
        "scale":max(abs(q-1) for q in ob.scale)<1e-6 and max(ob.dimensions)<=2500,
    }
    verdict="PASS" if all(flags.values()) else "FAIL"
    if verdict=="FAIL":checks["verdict"]="FAIL"
    checks["objects"][key]={"tris":count,"verdict":verdict,"checks":flags}
log("Mesh-check.json",checks)
if checks.get("verdict")!="PASS":
    raise RuntimeError("Geometry check: "+str(checks.get("verdict"))+". See Mesh-check.json")
tri=sum(i["tris"]for i in checks["objects"].values())
if tri>250000 or len(checks["objects"])!=len(meshes):raise ValueError("Scene budget or coverage check failed")
bpy.ops.object.select_all(action="DESELECT")
if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(dest)):raise RuntimeError("Failed to save .blend")
for key in meshes:bpy.data.objects[key].select_set(True)
result=bpy.ops.export_scene.gltf(filepath=str(out),export_format="GLB",use_selection=True,
    export_yup=True,export_animations=False,export_extras=True,export_cameras=False,export_lights=False)
if "FINISHED" not in result or not out.is_file():raise RuntimeError("Blender did not write GLB")
with out.open("rb") as f:
    magic,version,length,n,chunk=struct.unpack("<4sIII4s",f.read(20))
    if (magic,version,length,chunk)!=(b"glTF",2,out.stat().st_size,b"JSON") or n>16*1024**2:
        raise RuntimeError("Bad GLB header")
    gltf=json.loads(f.read(n))
    size,kind=struct.unpack("<I4s",f.read(8))
    if kind!=bytes.fromhex("42494e00") or f.tell()+size!=length:raise RuntimeError("Bad binary chunk")
nodes=[n for n in gltf["nodes"] if "mesh" in n]
names={n["name"] for n in nodes}
if names!=set(meshes) or len(nodes)!=len(meshes):raise RuntimeError("Lost or duplicated mesh")
for n in nodes:
    p=positions[n["name"]]["base_m"]
    expected=[p[0],p[2],-p[1]]
    if math.dist(n.get("translation",[0,0,0]),expected)>0.001:raise RuntimeError("GLB translation mismatch")
report={"verify":{"checked":len(nodes),"ok":True}}
log("Layout.json",{"run":request["run"],"glb":str(out),"blend":str(dest),"version":bpy.app.version_string,
    "static_meshes":len(meshes),"reference_objects":refs,"materials":len(palette),"triangles":tri,"geometry_check":checks.get("verdict"),"export_verify":report["verify"],
    "metres":True,"axes":"Blender X right, Y forward, Z up. GLB X right, Y up, -Z forward.","parts":positions})
print("MAYAK_LAYOUT",len(meshes),tri,flush=True)
