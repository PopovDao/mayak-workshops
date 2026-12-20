@tool
extends EditorPlugin

const LIVE := "res://.godot/mayak_live.json"
const OFFER := "res://.godot/mayak_proposal.json"
const SOURCE := "res://scene.json"
var dock: VBoxContainer
var state: Label
var note: Label
var changes: TextEdit
var apply_button: Button
var decline_button: Button
var previous_hash := ""
var watch: Timer

func _enter_tree() -> void:
	dock = VBoxContainer.new()
	dock.name = "Mayak"
	dock.custom_minimum_size = Vector2(240,200)
	dock.add_theme_constant_override("separation",8)
	state = _label("Open the Level scene")
	_button("Take snapshot",snapshot)
	_button("Select spawn point",focus_start)
	dock.add_child(HSeparator.new())
	note = _label("No pending proposals")
	changes = TextEdit.new()
	changes.editable = false
	changes.selecting_enabled = true
	changes.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	changes.custom_minimum_size = Vector2(160,108)
	changes.size_flags_vertical = Control.SIZE_EXPAND_FILL
	dock.add_child(changes)
	apply_button = _button("Apply with undo",accept)
	decline_button = _button("Reject",decline)
	apply_button.disabled = true
	decline_button.disabled = true
	add_control_to_dock(DOCK_SLOT_RIGHT_BL,dock)
	watch = Timer.new()
	watch.wait_time = 0.75
	watch.timeout.connect(poll)
	add_child(watch)
	watch.start()
	scene_changed.connect(on_scene)
	scene_saved.connect(on_saved)
	call_deferred("refresh")

func _exit_tree() -> void:
	if is_instance_valid(dock):
		remove_control_from_docks(dock)
		dock.queue_free()
	if is_instance_valid(watch):
		watch.stop()
		watch.queue_free()

func _label(text: String) -> Label:
	var l := Label.new()
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.text = text
	dock.add_child(l)
	return l

func _button(text: String, action: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.pressed.connect(action)
	dock.add_child(b)
	return b

func on_saved(path: String) -> void:
	if path == "res://Level.tscn" and layout():
		call_deferred("snapshot")

func on_scene(_root) -> void:
	call_deferred("refresh")

func layout() -> Node:
	var root = EditorInterface.get_edited_scene_root()
	if not is_instance_valid(root) or root.scene_file_path != "res://Level.tscn":
		return null
	return root.get_node_or_null("Layout")

func refresh() -> void:
	if not is_instance_valid(state):
		return
	var space = layout()
	state.text = "Open Level.tscn" if not space else "Scene · %s objects\nUnits in meters" % space.get_child_count()
	previous_hash = ""
	poll()

func focus_start() -> void:
	var space = layout()
	if not space:
		return
	for part in space.get_children():
		if part.get("kind") == "spawn":
			var selection = EditorInterface.get_selection()
			selection.clear()
			selection.add_node(part)
			EditorInterface.edit_node(part)
			return

func xyz(v: Vector3) -> Array:
	return [snapped(v.x,.00001),snapped(v.y,.00001),snapped(v.z,.00001)]

func describe(n: Node) -> Dictionary:
	if not (n is Node2D or n is Node3D) or not n.get("dims") is Vector3:
		return {}
	var d2 = n is Node2D
	var p := Vector3(n.position.x / 64.0, -n.position.y / 64.0,0) if d2 else Vector3(n.position.x,n.position.y,-n.position.z)
	var angle = n.rotation_degrees if d2 else -n.rotation_degrees.y
	return {"id":str(n.name),"position":xyz(p),"yaw":snapped(angle,.0001),"size":xyz(n.dims),"color":n.tint.to_html(false).to_upper(),"solid":n.solid,"kind":n.kind}

func unsupported(n: Node) -> bool:
	if n is Node3D:
		return not n.scale.is_equal_approx(Vector3.ONE) or not is_zero_approx(n.rotation.x) or not is_zero_approx(n.rotation.z)
	if n is Node2D:
		return not n.scale.is_equal_approx(Vector2.ONE) or not is_zero_approx(n.skew)
	return true

func snapshot() -> bool:
	var space := layout()
	if not space:
		state.text = "Open Level.tscn first"
		return false
	var items := []
	var blocked := []
	for n in space.get_children():
		var item = describe(n)
		if item.is_empty() or unsupported(n):
			blocked.append(str(n.name))
		if not item.is_empty():
			items.append(item)
	var root = space.get_parent()
	if unsupported(space) or unsupported(root) or not space.transform.is_equal_approx(Transform2D.IDENTITY if space is Node2D else Transform3D.IDENTITY) or not root.transform.is_equal_approx(Transform2D.IDENTITY if root is Node2D else Transform3D.IDENTITY):
		blocked.append("Level or Layout")
	var doc = {"units":"mayak_m","source_file_hash":FileAccess.get_sha256(SOURCE),"items":items,"unsupported":blocked,"theme":root.lighting,"scenery":root.scenery,"movement":{"speed":root.speed,"jump":root.jump,"gravity":root.gravity,"dash":root.dash}}
	var file := FileAccess.open(LIVE+".part",FileAccess.WRITE)
	if not file:
		state.text = "Could not create snapshot"
		return false
	file.store_string(JSON.stringify(doc,"\t"))
	file.close()
	var err := DirAccess.rename_absolute(ProjectSettings.globalize_path(LIVE+".part"),ProjectSettings.globalize_path(LIVE))
	if err:
		state.text = "File is busy. Try taking the snapshot again"
		return false
	state.text = "Snapshot saved · %s objects\n%s" % [items.size(),Time.get_time_string_from_system()]
	if not blocked.is_empty():
		state.text = "Check Dims, tilt and names. Transfer blocked for " + ", ".join(blocked)
	return blocked.is_empty()

func load_offer():
	if not FileAccess.file_exists(OFFER):
		return null
	var f = FileAccess.open(OFFER,FileAccess.READ)
	if f == null or f.get_length() > 1048576:
		return null
	var o = JSON.parse_string(f.get_as_text())
	if not o is Dictionary or not o.get("changes") is Dictionary or o.changes.is_empty() or o.changes.size()>256:
		return null
	return o

func poll() -> void:
	if not is_instance_valid(note):
		return
	var h = FileAccess.get_sha256(OFFER) if FileAccess.file_exists(OFFER) else "-"
	if h == previous_hash:
		return
	previous_hash = h
	var o = load_offer()
	apply_button.disabled = not o or not layout()
	decline_button.disabled = h == "-"
	if not o:
		note.text = "No pending proposals" if h == "-" else "Check the proposal format"
		changes.text = "Review position, rotation and size changes before applying. Ctrl+Z undoes the whole group."
		return
	note.text = "Changes · %s objects" % o.changes.size()
	var rows: PackedStringArray = []
	var titles = {"position":"Position","yaw":"Rotation","size":"Size"}
	for id in o.changes:
		rows.append(str(id))
		if not o.changes[id] is Dictionary:
			apply_button.disabled = true
			continue
		for key in o.changes[id]:
			var prop = o.changes[id][key]
			if prop is Dictionary:
				rows.append("%s  %s → %s" % [titles.get(key,key),prop.get("from"),prop.get("to")])
		rows.append("")
	changes.text = "\n".join(rows)

func valid_num(v,lo,hi) -> bool:
	return (v is float or v is int) and is_finite(float(v)) and v >= lo and v <= hi

func valid_property(prop,value,d2: bool) -> bool:
	if prop == "yaw":
		return valid_num(value,-360,360)
	if prop not in ["size","position"] or not value is Array or value.size()!=3:
		return false
	for x in value:
		if not (valid_num(x,.015,1500) if prop=="size" else valid_num(x,-2000,2000)):
			return false
	return not (d2 and prop=="position" and value[2]!=0)

func matches(a,b) -> bool:
	if a is Array:
		for j in 3:
			if absf(a[j]-b[j]) > .00025:
				return false
		return true
	return absf(wrapf(a-b,-180,180)) < .001

func reject_unsafe(s: String) -> bool:
	note.text = s
	return false

func accept() -> bool:
	var o = load_offer()
	var space = layout()
	if not o or not space:
		return reject_unsafe("Open Level.tscn and check the file")
	if previous_hash != FileAccess.get_sha256(OFFER) or o.get("source_file_hash") != FileAccess.get_sha256(SOURCE):
		return reject_unsafe("Source changed. Request an updated proposal")
	var plan := []
	for id in o.changes:
		if not str(id).is_valid_ascii_identifier() or not o.changes[id] is Dictionary:
			return reject_unsafe("Invalid name")
		var n = space.get_node_or_null(NodePath(id))
		if not n or n.get_parent()!=space or unsupported(n):
			return reject_unsafe("Check the scale and name " + str(id))
		var item = describe(n)
		for prop in o.changes[id]:
			var x = o.changes[id][prop]
			var d2 := n is Node2D
			if not x is Dictionary or not valid_property(prop,x.get("from"),d2) or not valid_property(prop,x.get("to"),d2) or not item.has(prop):
				return reject_unsafe("Invalid value " + str(id))
			if not matches(item[prop],x["from"]):
				return reject_unsafe("Object already changed by hand · " + str(id))
			var v = x.to
			var key = prop
			match prop:
				"yaw":
					key = "rotation"
					v = deg_to_rad(v) if d2 else Vector3(0,-deg_to_rad(v),0)
				"size":
					key = "dims"
					v = Vector3(v[0],v[1],v[2])
				"position":
					v = Vector2(v[0]*64,-v[1]*64) if d2 else Vector3(v[0],v[1],-v[2])
			plan.append([n,key,v,n.get(key)])
	if plan.is_empty():
		return reject_unsafe("Empty proposal")
	var undo = get_undo_redo()
	undo.create_action("Mayak · apply proposal",UndoRedo.MERGE_DISABLE,space)
	for op in plan:
		undo.add_do_property(op[0],op[1],op[2])
		undo.add_undo_property(op[0],op[1],op[3])
	undo.commit_action()
	archive("accepted")
	snapshot()
	note.text = "Applied. Press Ctrl+Z to undo or Ctrl+S to save."
	return true

func archive(tag: String) -> void:
	var path = ProjectSettings.globalize_path(OFFER)
	if FileAccess.file_exists(OFFER):
		var archive_path = path+"."+tag+"."+str(Time.get_unix_time_from_system())
		DirAccess.rename_absolute(path,archive_path)
	poll()

func decline() -> void:
	if FileAccess.file_exists(OFFER) and previous_hash == FileAccess.get_sha256(OFFER):
		archive("declined")
		note.text = "Proposal rejected"
