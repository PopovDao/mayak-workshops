extends SceneTree
## Run in an isolated project copy. Actual Level._physics_process and the template's actor.
func _initialize():
	start.call_deferred()
func start():
	var args=OS.get_cmdline_user_args()
	var plan=JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	var trial=plan.trials.filter(func(t):return t.scene==args[1])[0]
	var root_level=load("res://Level.tscn").instantiate()
	root.add_child(root_level)
	var body=root_level.actor
	var flat=body is CharacterBody2D
	var trials=[]
	var travel=0.
	var allowed=0
	var delta_y=0.
	for i in 4:await physics_frame
	for p in trial.accepted:
		var target
		if flat:
			target=Vector2(p[0],-p[1])*64.
			body.velocity=Vector2.ZERO
		else:
			target=Vector3(p[0],p[1],-p[2])
			body.velocity=Vector3.ZERO
		body.global_position=target
		for frame in 18:await physics_frame
		var delta=(body.global_position-target)/(64. if flat else 1.)
		var side=absf(delta.x) if flat else Vector2(delta.x,delta.z).length()
		var ok=body.is_on_floor() and side<.015 and absf(delta.y)<.165
		if not ok:trials.append({"origin":p,"grounded":body.is_on_floor(),"drift":side,"dy":delta.y})
		else:allowed+=1
		travel=maxf(travel,side)
		delta_y=maxf(delta_y,absf(delta.y))
	var stats={"scene":trial.scene,"tested":trial.accepted.size(),"grounded":allowed,"failures":trials,"frames_per_drop":18,"max_drift_m":travel,"max_adjustment_m":delta_y}
	var f=FileAccess.open(args[2],FileAccess.WRITE)
	f.store_string(JSON.stringify(stats,"  "))
	f.close()
	print("MAYAK PHYSICS ",trial.scene," ",allowed," of ",trial.accepted.size())
	quit(0 if not trials and allowed>0 else 7)
