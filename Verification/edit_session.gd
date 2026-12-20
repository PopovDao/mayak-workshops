@tool
extends EditorPlugin
var result = {}

func _enter_tree():
	call_deferred("check")

func publish(ok: bool, msg: String):
	result["ok"] = ok
	result["reason"] = msg
	print("MAYAK_TEST ",JSON.stringify(result))
	var f=FileAccess.open("res://.godot/verification.json",FileAccess.WRITE)
	f.store_string(JSON.stringify(result,"\t"))
	f.close()
	get_tree().quit(0 if ok else 2)

func check():
	for t in 22:await get_tree().process_frame
	if not EditorInterface.get_edited_scene_root():
		EditorInterface.open_scene_from_path("res://Level.tscn")
	for t in 30:await get_tree().process_frame
	var scene=EditorInterface.get_edited_scene_root()
	var dock
	for n in get_tree().root.find_children("*","EditorPlugin",true,false):
		if n.get_script()!=null and n.get_script().resource_path=="res://addons/mayak/plugin.gd":
			dock=n
			break
	if not dock or not scene:
		publish(false,"Missing editor plugin or Level")
		return
	dock.refresh()
	var d2=scene is Node2D
	result["dim"]=2 if d2 else 3
	var layout=scene.get_node("Layout")
	var n=layout.get_node("PlayerStart")
	var other=layout.get_node("Pier" if d2 else "RightPost")
	result["count"]=layout.get_child_count()
	result["snapshot_initial"]=dock.snapshot()
	result["preview"]=dock.changes.text
	var initial=n.position
	var prior=other.dims
	var prior_rot=other.rotation
	var conflict=Vector2(13,15) if d2 else Vector3(5,1,2)
	n.position=conflict
	result["conflict"]=not dock.accept() and n.position==conflict and other.dims==prior and other.rotation==prior_rot
	result["conflict_text"]=dock.note.text
	n.position=initial
	result["accept"]=dock.accept()
	result["note"]=dock.note.text
	for t in 4:await get_tree().process_frame
	var size=Vector3(2.1,2.3,2.5)
	var pos=Vector2(83.2,-3.2) if d2 else Vector3(1.3,.05,5)
	var yaw=27 if d2 else -27
	var actual=other.rotation_degrees if d2 else other.rotation_degrees.y
	result["transform"]=n.position.is_equal_approx(pos) and other.dims.is_equal_approx(size) and absf(yaw-actual)<.001
	var mgr=get_undo_redo()
	var undo=mgr.get_history_undo_redo(mgr.get_object_history_id(layout))
	result["history"]=undo.get_current_action_name()
	result["undo"]=undo.has_undo() and undo.undo() and n.position.is_equal_approx(initial) and other.dims==prior and other.rotation==prior_rot
	result["redo"]=undo.has_redo() and undo.redo() and n.position.is_equal_approx(pos) and other.dims.is_equal_approx(size)
	n.position.x+=6.4 if d2 else .1
	result["manual"]=dock.snapshot()
	var report=JSON.parse_string(FileAccess.get_file_as_string("res://.godot/mayak_live.json"))
	result["first"]=report.items[0]
	n.position.x+=6.4 if d2 else .1
	result["saved"]=EditorInterface.save_scene()==OK
	for t in 11:await get_tree().process_frame
	var automatic=JSON.parse_string(FileAccess.get_file_as_string("res://.godot/mayak_live.json"))
	result["on_save"]=absf(automatic.items[0].position[0]-1.5)<.0001
	n.position.x-=6.4 if d2 else .1
	dock.snapshot()
	for key in ["snapshot_initial","conflict","accept","undo","redo","manual","transform","saved","on_save"]:
		if not result[key]:
			publish(false,key)
			return
	publish(true,"Verified")
