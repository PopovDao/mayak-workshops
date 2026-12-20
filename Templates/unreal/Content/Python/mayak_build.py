"""Run in the Unreal Editor. Creates a new map only. Never saves the currently open map."""
import unreal as ue
import os, json, uuid
import mayak_mapping as mapping

LIB="/Game/Mayak"
SHAPES={"box":"Cube","pillar":"Cylinder","lamp":"Sphere","mark":"Sphere"}

def rotation(yaw=0,pitch=0):
    return ue.Rotator(roll=0.0,pitch=float(pitch),yaw=float(yaw))

def colour(code):
    return ue.LinearColor(*mapping.rgb(code),1.0)

def material(code):
    # Compile one graph per project. Each color only needs a parameterized instance.
    path=LIB+"/Materials"
    key="MI_Mayak_"+code.upper()
    existing=path+"/"+key
    if ue.EditorAssetLibrary.does_asset_exist(existing):
        return ue.load_asset(existing)
    base_name="M_MayakTintV1"
    asset_tools=ue.AssetToolsHelpers.get_asset_tools()
    ed=ue.MaterialEditingLibrary
    param=ue.Name("MayakTint")
    if ue.EditorAssetLibrary.does_asset_exist(path+"/"+base_name):
        base=ue.load_asset(path+"/"+base_name)
    else:
        base=asset_tools.create_asset(base_name,path,ue.Material,ue.MaterialFactoryNew())
        if not base:
            raise RuntimeError("Cannot create base material")
        node=ed.create_material_expression(base,ue.MaterialExpressionVectorParameter,-340,0)
        node.set_editor_property("parameter_name",param)
        node.set_editor_property("default_value",colour("FFFFFF"))
        if not ed.connect_material_property(node,"",ue.MaterialProperty.MP_BASE_COLOR):
            raise RuntimeError("Cannot connect base color")
        ed.recompile_material(base)
        if not ue.EditorAssetLibrary.save_loaded_asset(base):
            raise RuntimeError("Cannot save base material")
    asset=asset_tools.create_asset(key,path,ue.MaterialInstanceConstant,ue.MaterialInstanceConstantFactoryNew())
    if not asset:
        raise RuntimeError("Cannot create "+key)
    ed.set_material_instance_parent(asset,base)
    if not ed.set_material_instance_vector_parameter_value(asset,param,colour(code)):
        raise RuntimeError("Cannot set "+code)
    ed.update_material_instance(asset)
    if not ue.EditorAssetLibrary.save_loaded_asset(asset):
        raise RuntimeError("Cannot save "+key)
    return asset

def spawn(cls,loc,rot,label,actors):
    a=actors.spawn_actor_from_class(cls,ue.Vector(*loc),rot)
    if not a:
        raise RuntimeError("Failed to add "+label)
    a.set_actor_label(label)
    return a

def build():
    doc,sha=mapping.read_source()
    if ue.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError("Save or close modified maps first")
    level=ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
    if not level or not actors:
        raise RuntimeError("Run in Unreal Editor with Editor Scripting Utilities")
    meshes={k:ue.load_asset("/Engine/BasicShapes/"+v+"."+v) for k,v in SHAPES.items()}
    if not all(meshes.values()):
        raise RuntimeError("Engine/BasicShapes are missing")
    package=LIB+"/Maps/Workshop_"+uuid.uuid4().hex[:12]
    if ue.EditorAssetLibrary.does_asset_exist(package):
        raise RuntimeError("Reserved map path")
    if not level.new_level(package):
        raise RuntimeError("Could not create "+package)
    palette={}
    notes=[]
    start_loc=None
    for i in doc["items"]:
        kind=i["kind"]
        loc,scale,yaw=mapping.transform(i)
        if kind=="spawn":
            a=spawn(ue.PlayerStart,loc,rotation(yaw),i["id"],actors)
            cap=a.get_component_by_class(ue.CapsuleComponent)
            lift=cap.get_scaled_capsule_half_height() if cap else 96.0
            loc=mapping.transform(i,lift)[0]
            a.set_actor_location(ue.Vector(*loc),False,True)
            placed=a.get_actor_location()
            if max(abs(v-t) for v,t in zip([placed.x,placed.y,placed.z],loc))>.1:
                raise RuntimeError("Player start was not positioned")
            start_loc=loc
        else:
            a=actors.spawn_actor_from_object(meshes[kind],ue.Vector(*loc),rotation(yaw))
            if not a:raise RuntimeError("Failed to add "+i["id"])
            a.set_actor_label(i["id"])
            a.set_actor_scale3d(ue.Vector(*scale))
            a.set_actor_enable_collision(bool(i["solid"]))
            comp=a.get_component_by_class(ue.StaticMeshComponent)
            if comp:
                c=i["color"]
                if c not in palette:
                    try:
                        palette[c]=material(c)
                    except Exception as e:
                        palette[c]=None
                        notes.append("Default material for "+c+": "+str(e))
                if palette[c]:comp.set_material(0,palette[c])
            if kind=="lamp":
                lamp=spawn(ue.PointLight,loc,rotation(),"Light_"+i["id"],actors)
                light=lamp.get_component_by_class(ue.PointLightComponent)
                if light:
                    light.set_light_color(colour(i["color"]),False)
                    light.set_intensity(7.5 if doc["theme"]=="dawn" else 11.0)
                    light.set_attenuation_radius(430.)
                lamp.attach_to_actor(a,ue.Name("None"),ue.AttachmentRule.KEEP_WORLD,ue.AttachmentRule.KEEP_WORLD,ue.AttachmentRule.KEEP_WORLD,False)
        tags=[ue.Name("MayakID_"+i["id"]),ue.Name("MayakInput_"+sha)]
        a.set_editor_property("tags",tags)
    sun=spawn(ue.DirectionalLight,[0,0,1140],rotation(23,-37),"Mayak_Key",actors)
    light=sun.get_component_by_class(ue.DirectionalLightComponent)
    if light:
        light.set_light_color(colour({"dawn":"FFECD8","dusk":"FFC796","night":"87A6E8"}[doc["theme"]]),False)
        light.set_intensity(3.8 if doc["theme"]!="night" else .8)
    spawn(ue.SkyAtmosphere,[0.,0.,0.],rotation(),"Mayak_Atmosphere",actors)
    spawn(ue.SkyLight,[0.,0.,1130.],rotation(),"Mayak_Fill",actors)
    spawn(ue.ExponentialHeightFog,[0.,0.,0.],rotation(),"Mayak_Horizon",actors)
    if start_loc:
        pos=[start_loc[0]-610,start_loc[1],start_loc[2]+267]
        spawn(ue.CameraActor,pos,rotation(0,-17),"Mayak_Camera",actors)
        try:ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(ue.Vector(*pos),rotation(0,-17))
        except Exception as e:notes.append("Viewport: "+str(e))
    if not level.save_current_level():
        raise RuntimeError("Save failed. Inspect new map "+package)
    for text in notes:ue.log_warning(text)
    report={"level":package,"count":len(doc["items"]),"source_file_hash":sha,"warnings":notes}
    out=mapping.HERE/"MayakBuilt.json"
    temp=out.with_suffix(".tmp")
    temp.write_text(json.dumps(report,indent=2),encoding="utf8")
    os.replace(temp,out)
    ue.log("MAYAK_SCENE "+package+" objects="+str(len(doc["items"])))
    return report

if __name__=="__main__":
    build()
