extends SceneTree

var ticks = 0
var d2
var scene
var jumped = false
var dashed = false
var path = []
var report = {}
var best = 0
var phase = 0
var facing_right = true
var beg = 0.0
var cooled = 0.0
var x0 = 0.0
var inputs = {}
var springs = []
var displaced = false
var floor_seen = false
var max_height = 0.0

func _initialize():
	change_scene_to_file("res://Level.tscn")

func key(k,pressed: bool):
	if inputs.get(k,false)==pressed:
		return
	inputs[k]=pressed
	var ev=InputEventKey.new()
	ev.pressed=pressed
	ev.keycode=k
	ev.physical_keycode=k
	Input.parse_input_event(ev)
	Input.flush_buffered_events()

func mouse(turn):
	var ev=InputEventMouseButton.new()
	ev.button_index=MOUSE_BUTTON_RIGHT
	ev.pressed=true
	Input.parse_input_event(ev)
	var motion=InputEventMouseMotion.new()
	motion.relative=Vector2(turn,0)
	Input.parse_input_event(motion)
	ev=InputEventMouseButton.new()
	ev.button_index=MOUSE_BUTTON_RIGHT
	ev.pressed=false
	Input.parse_input_event(ev)
	Input.flush_buffered_events()

func _physics_process(_dt):
	if not current_scene:return false
	ticks+=1
	if ticks==1:
		scene=current_scene
		d2=scene is Node2D
		report={"dimension":"2d" if d2 else "3d","count":scene.marks.size(),"mode":"sample" if scene.scenery else ("measure" if scene.marks.size()>0 else "blank")}
		x0=scene.actor.position.x
	var a=scene.actor
	var h=(scene.origin.y-a.position.y)/64.0 if d2 else a.position.y-scene.origin.y
	max_height=maxf(h,max_height)
	if ticks==10: key(KEY_D if d2 else KEY_W,true)
	floor_seen=floor_seen or a.is_on_floor()
	var at=(a.position.x-scene.origin.x)/64.0 if d2 else scene.origin.z-a.position.z
	if ticks%20==0 and ticks<350:
		path.append([ticks,snapped(at,.01),snapped(h,.01),a.is_on_floor(),scene.hud.collected])
	if ticks>10 and ticks<357:
		if d2 and scene.scenery:
			# Shorter taps compensate for the increased impulse of the low-pier example.
			var boost=scene.jump>8.8
			var points=[3.62 if boost else 3.85,7.23,13.39,17.25]
			if phase<points.size() and at>=points[phase] and a.is_on_floor() and not inputs.get(KEY_SPACE,false):
				key(KEY_SPACE,true)
				phase+=1
				beg=at
			if at>=beg+(1.32 if boost else 2.42):
				key(KEY_SPACE,false)
			if at>24.4:key(KEY_D,false)
		else:
			if ticks==28 and (scene.scenery or scene.marks.is_empty()):key(KEY_SPACE,true)
			if ticks==(36 if scene.jump>8.8 else 54):key(KEY_SPACE,false)
			if ticks==89 and (scene.scenery or scene.marks.is_empty()):key(KEY_SHIFT,true)
			if ticks==95:key(KEY_SHIFT,false)
			if at>15.64:key(KEY_D if d2 else KEY_W,false)
		if not d2:
			springs.append(scene.spring.get_hit_length())
		best=maxi(best,scene.hud.collected)
	if ticks==354:
		report["distance"]=at
		report["markers"]=best
		report["all_targets"]=best==scene.marks.size() if scene.marks.size()>0 else null
		key(KEY_D if d2 else KEY_W,false)
		report["route_height"]=max_height
		report["timer"]=scene.hud.end_time
		key(KEY_R,true)
	if ticks==357:
		key(KEY_R,false)
		report["reset"]=scene.hud.collected==0 and scene.actor.position.distance_to(scene.origin)<(6.0 if d2 else .17)
	if ticks==372:
		key(KEY_SPACE,true)
	if ticks==386:
		key(KEY_SPACE,false)
	if ticks==390:
		key(KEY_SHIFT,true)
	if ticks==393:
		dashed=scene.cool>0 and scene.burst>0
		key(KEY_SHIFT,false)
	if not d2 and ticks==422:
		mouse(145)
	if ticks==435 and not d2:
		report["camera_input"]=absf(scene.angle-scene.initial_angle)>.11
		var post=scene.get_node_or_null("Layout/LeftPost")
		if scene.scenery and post!=null:
			# Only the post-route spring arm check places the actor directly.
			report["wall_fixture"]=post.name
			scene.actor.position=Vector3(post.position.x,.1,post.position.z-1.8)
			scene.pivot.position=scene.actor.position+Vector3.UP*1.73
			scene.angle=0
	if ticks==465:
		report["jump"]=max_height>.8
		report["dash"]=dashed
		report["ground"]=floor_seen
		report["path"]=path
		if report.has("wall_fixture"):
			report["wall_distance"]=scene.spring.get_hit_length()
			report["camera_wall"]=scene.spring.get_hit_length() < 2.0
		print("MAYAK_WALK ",JSON.stringify(report))
		quit()
	return false
