"""Run interactively using the Unreal Editor Python menu. No background acceptance."""
import unreal as ue
import mayak_mapping as mapping
import mayak_snapshot as reader
import time,json

def pose(a,item,edits):
    lift=0.
    if item["kind"]=="spawn":
        cap=a.get_component_by_class(ue.CapsuleComponent)
        lift=cap.get_scaled_capsule_half_height() if cap else 96.
    loc,s,y=mapping.transform(item,lift)
    if edits["move"]:a.set_actor_location(ue.Vector(*loc),False,True)
    if edits["turn"]:a.set_actor_rotation(ue.Rotator(roll=0.,pitch=0.,yaw=float(y)),True)
    if edits["resize"]:a.set_actor_scale3d(ue.Vector(*s))

def review():
    def dialog(message):
        return ue.EditorDialog.show_message("Mayak • Review",message+"\n\nYes = apply, No = decline, Cancel = later",ue.AppMsgType.YES_NO_CANCEL,ue.AppReturnType.CANCEL)
    _review_with(dialog)

def _review_with(decide):
    path=mapping.HERE/"MayakProposal.json"
    if not path.exists():
        ue.log("Mayak: no pending proposal")
        return
    raw=path.read_bytes()
    packet=json.loads(raw.decode("utf-8"))
    source,sha=mapping.read_source()
    first,objects=reader.collect()
    candidate=mapping.check_proposal(packet,source,sha,first)
    before={n["id"]:n for n in first["items"]}
    lines=[]
    for e in packet["edits"]:
        lines.append(e["id"])
        for flag,key in [("move","position"),("turn","yaw"),("resize","size")]:
            if e[flag]:lines.append("  "+key+"   "+str(e["before"][key])+" -> "+str(e["after"][key]))
    message="\n".join(lines)
    if len(message)>920:
        ue.log("MAYAK CHANGES\n"+message)
        message="Review "+str(len(packet["edits"]))+" changes in MayakProposal.json or Output Log before accepting."
    confirmation=decide(message)
    if confirmation not in (ue.AppReturnType.YES,ue.AppReturnType.NO):return
    if path.read_bytes()!=raw or mapping.read_source()[1]!=sha:raise RuntimeError("Files changed during review")
    suffix=str(time.time_ns())
    if confirmation==ue.AppReturnType.NO:
        path.rename(path.with_name(path.name+".declined."+suffix))
        return
    second,objects=reader.collect()
    mapping.check_proposal(packet,source,sha,second)
    updated=[]
    with ue.ScopedEditorTransaction("Mayak • Apply layout") as tx:
        try:
            for e in packet["edits"]:
                a=objects[e["id"]]
                a.modify()
                updated.append(e)
                pose(a,candidate[e["id"]],e)
            result,_=reader.collect()
            expected={**source,"items":list(candidate.values())}
            reverse={"source_file_hash":sha,"edits":[{**e,"before":e["after"],"after":e["before"]}for e in packet["edits"]]}
            mapping.check_proposal(reverse,expected,sha,result)
            path.rename(path.with_name(path.name+".accepted."+suffix))
        except Exception:
            for e in reversed(updated):pose(objects[e["id"]],before[e["id"]],e)
            tx.cancel()
            raise
    ue.log("MAYAK_APPLIED. Ctrl+Z to undo. Save the map and run mayak_snapshot.py if required.")

if __name__=="__main__":
    review()
