import json, os
import unreal as ue
import mayak_mapping as mapping

def collect():
    doc,sha=mapping.read_source()
    source={i["id"].casefold():i for i in doc["items"]}
    actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
    items=[]
    objects={}
    blocked=[]
    for a in actors.get_all_level_actors():
        tags=[str(t) for t in a.get_editor_property("tags")]
        ids=[t[len("MayakID_"):].casefold() for t in tags if t.lower().startswith("mayakid_")]
        if not ids:continue
        if len(ids)!=1 or ids[0] not in source or ("mayakinput_"+sha) not in [t.lower()for t in tags]:
            raise RuntimeError("Unknown node or changed document")
        src=source[ids[0]]
        loc=a.get_actor_location()
        s=a.get_actor_scale3d()
        r=a.get_actor_rotation()
        if abs(r.pitch)>.0001 or abs(r.roll)>.0001 or min(s.x,s.y,s.z)<=0:
            blocked.append(src["id"])
        lift=0
        if src["kind"]=="spawn":
            cap=a.get_component_by_class(ue.CapsuleComponent)
            lift=cap.get_scaled_capsule_half_height() if cap else 96.0
        item=mapping.to_metres([loc.x,loc.y,loc.z],[s.x,s.y,s.z],r.yaw,lift)
        if src["kind"]=="spawn": item["size"]=src["size"]
        item.update(id=src["id"],kind=src["kind"])
        items.append(item)
        if src["id"] in objects:raise RuntimeError("Duplicate identity "+src["id"])
        objects[src["id"]]=a
    if not items:raise RuntimeError("Open a generated Mayak map first")
    report={"items":items,"units":"mayak_m","source_file_hash":sha,"unsupported":blocked}
    return report,objects

def snapshot():
    report,objects=collect()
    out=mapping.HERE/"MayakLive.json"
    temp=out.with_suffix(".tmp")
    temp.write_text(json.dumps(report,indent=2),encoding="utf8")
    os.replace(temp,out)
    ue.log("MAYAK_SNAPSHOT "+str(len(objects)))
    return report

if __name__=="__main__":
    snapshot()
