extends SceneTree
# The input test edits only the draft. No offer, fork or project save.
var ui
var root_out
var tag
var records=[]
var errors=[]
func _initialize():
	var args=OS.get_cmdline_user_args()
	root_out=args[0]
	tag=args[1]
	change_scene_to_file("res://Dashboard.tscn")
	go.call_deferred()

func ready():
	await process_frame
	while ui.job:await process_frame
	for f in range(3):await process_frame

func hover(p):
	var m=InputEventMouseMotion.new()
	m.position=p
	m.global_position=p
	root.push_input(m,true)
	await process_frame

func tap(p):
	await hover(p)
	for down in [true,false]:
		var e=InputEventMouseButton.new()
		e.position=p
		e.global_position=p
		e.pressed=down
		e.button_index=MOUSE_BUTTON_LEFT
		e.button_mask=MOUSE_BUTTON_MASK_LEFT if down else 0
		root.push_input(e,true)
		await process_frame
	await ready()

func key(k,ctrl=false):
	var e=InputEventKey.new()
	e.pressed=true
	e.keycode=k
	e.ctrl_pressed=ctrl
	root.push_input(e,true)
	e=e.duplicate()
	e.pressed=false
	root.push_input(e,true)
	await ready()

func snap(kind):
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(root_out+"/"+tag+"-"+kind+".png")

func test(ok,label):
	if not ok:
		print("MAYAK FAIL ",label)
		errors.append(label)

func go():
	await process_frame
	while not current_scene:await process_frame
	ui=current_scene
	await ready()
	await snap("dashboard")
	for key_name in ["Atrium","Ink","AtriumUnity","AtriumUnreal"]:
		ui.engine=["Ink","Atrium","AtriumUnity","AtriumUnreal"].find(key_name)
		ui.chosen=key_name
		ui.page="projects"
		ui.update_selection()
		await key(KEY_F6)
		test(ui.page=="edit" and ui.plan_key==key_name,"F6 / "+key_name)
		if ui.page!="edit":break
		var old=ui.plan_doc.duplicate(true)
		if key_name=="Atrium":await snap("plan")
		await tap(Vector2(623,114))
		test(not ui.grid_result.is_empty(),"show / "+key_name+" "+ui.last_error)
		if not ui.grid_result:break
		var g=ui.grid_result
		var free=g.rows.filter(func(r):return r.state=="clear")
		var blocked=g.rows.filter(func(r):return r.state=="block")
		test(free.size()>0 and blocked.size()>0,"coverage / "+key_name)
		if not free or not blocked:break
		var move=free[free.size()/3]
		var p=ui.project_xy(ui.axes(move.position))
		await hover(p)
		await snap(key_name)
		var bad=ui.project_xy(ui.axes(blocked[0].position))
		await tap(bad)
		test(ui.operations().size()==0 and ui.grid_result,"block / "+key_name)
		await tap(p)
		test(ui.operations().size()==1 and not ui.grid_result and ui.part(g.spawn).position==move.position,"stage / "+key_name)
		await key(KEY_Z,true)
		test(ui.plan_doc==old and not ui.operations(),"restore / "+key_name)
		await tap(Vector2(1234,563))
		test(not ui.grid_result.is_empty(),"inspector / "+key_name)
		await tap(Vector2(1221,592))
		test(ui.grid_result.get("counts",{})==g.counts,"refresh / "+key_name)
		await key(KEY_ESCAPE)
		test(not ui.grid_result and ui.page=="edit","escape / "+key_name)
		test(ui.source_doc==old and ui.plan_doc==old,"unchanged / "+key_name)
		records.append({"scene":key_name,"counts":g.counts,"accepted":free.map(func(o):return o.position),"elapsed_ms":g.elapsed_ms,"backend":g.backend,"unchanged":ui.plan_doc==old})
		await key(KEY_ESCAPE)
	var result={"errors":errors,"trials":records}
	var f=FileAccess.open(root_out+"/"+tag+".json",FileAccess.WRITE)
	f.store_string(JSON.stringify(result,"  "))
	f.close()
	print("MAYAK GRID ",records.size()," scenes ",errors.size()," problems")
	quit(0 if not errors and records.size()==4 else 21)
