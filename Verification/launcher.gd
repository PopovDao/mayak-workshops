extends SceneTree
var ui
var proof={}
var out=""

func _initialize():
	out=OS.get_cmdline_user_args()[0]
	change_scene_to_file("res://Dashboard.tscn")
	call_deferred("check")

func snap(key):
	await process_frame
	await process_frame
	await RenderingServer.frame_post_draw
	var png=root.get_texture().get_image()
	var result=png.save_png(out+"/"+key+".png")
	print("TEST ",key," page ",ui.page," modal ",ui.modal," shot ",result," / ",ui.last_error)

func wait_ready():
	var start=Time.get_ticks_msec()
	await process_frame
	while ui.job:
		if Time.get_ticks_msec()-start>60000:
			print("ERROR: response timeout",ui.job)
			quit(2)
			return
		await process_frame
	await process_frame
	await process_frame

func event_at(x,y,down):
	var e=InputEventMouseButton.new()
	e.position=Vector2(x,y)
	e.global_position=e.position
	e.pressed=down
	e.button_index=MOUSE_BUTTON_LEFT
	e.button_mask=MOUSE_BUTTON_MASK_LEFT if down else 0
	root.push_input(e,true)
	await process_frame

func point(x,y,down=false):
	var e=InputEventMouseMotion.new()
	e.position=Vector2(x,y)
	e.global_position=e.position
	e.button_mask=MOUSE_BUTTON_MASK_LEFT if down else 0
	root.push_input(e,true)
	await process_frame

func open_tab(key):
	await RenderingServer.frame_post_draw
	for zone in ui.zones:
		if zone[0]=="tab:"+key:
			var p=zone[1].get_center()
			await click(p.x,p.y)
			return
	push_error("Missing tab: "+key)
	quit(2)

func click(x,y):
	await point(x,y)
	await event_at(x,y,true)
	await event_at(x,y,false)
	await wait_ready()

func check():
	await process_frame
	while not current_scene:await process_frame
	ui=current_scene
	await wait_ready()
	print("TEST base ",ui.base," status ",ui.status," projects ",ui.projects.size()," current ",ui.chosen)
	await point(12,8)
	ui.timer=0
	ui.queue_redraw()
	await snap("home")
	proof["default_3d"]=ui.engine==1 and ui.chosen!=""
	await click(1370,176)
	proof["unreal"]=ui.engine==3
	await snap("unreal")
	# Exercise both Unreal actions without opening an editor or cooking a game.
	var previous_ready=ui.state.editors.unreal.found
	var previous_scene=ui.selection.get("native_scene",false)
	ui.state.editors.unreal.found=true
	ui.selection["native_scene"]=true
	ui.queue_redraw()
	await process_frame
	await process_frame
	await snap("unreal_ready")
	await click(1354,765)
	proof["package_unreal"]=ui.modal=="build_confirm" and ui.build_action=="export"
	await snap("unreal_export")
	await click(513,581)
	proof["cancel_package"]=ui.modal==""
	ui.state.editors.unreal.found=previous_ready
	ui.selection["native_scene"]=previous_scene
	ui.queue_redraw()
	await click(877,170)
	proof["unity"]=ui.engine==2
	await snap("unity")
	await click(185,171)
	proof["two"]=ui.engine==0
	await snap("home2")
	await click(164,351)
	proof["new"]=ui.modal=="create"
	await snap("creation")
	await click(1016,208)
	await click(1262,589)
	proof["fork"]=ui.modal=="fork"
	await snap("variants")
	await click(1016,208)
	await click(1240,525)
	proof["open_plan"]=ui.page=="edit"
	await snap("plan")
	if ui.page=="edit":
		var a=ui.part("PlayerStart").position.duplicate()
		var pt=ui.project_xy(ui.axes(a))
		await point(pt.x,pt.y)
		await event_at(pt.x,pt.y,true)
		await point(pt.x+72,pt.y+26,true)
		await event_at(pt.x+72,pt.y+26,false)
		await process_frame
		proof["drag"]=not ui.operations().is_empty()
		await snap("drag")
		await click(870,42)
		proof["undo"]=ui.operations().is_empty()
		await click(1332,200)
		await snap("properties")
		await click(98,43)
	await click(529,157)
	await click(1305,521)
	await snap("plan3")
	await click(101,40)
	await open_tab("tools")
	await snap("tools")
	proof["tools"]=ui.page=="tools"
	await open_tab("ai")
	proof["ai"]=ui.page=="ai"
	await snap("agents")
	# Exercise the review dialog with a fixture. No connection or import is made.
	ui.state["twinmotion"]="fixture"
	ui.meta={"version":"5.2","meshes":72,"triangles":4380}
	ui.modal="blender"
	ui.timer=0
	ui.queue_redraw()
	await snap("blender")
	await click(917,613)
	proof["review"]=ui.modal=="tm"
	await snap("review")
	await click(1022,230)
	proof["close_review"]=ui.modal==""
	var f=FileAccess.open(out+"/input.json",FileAccess.WRITE)
	f.store_string(JSON.stringify(proof,"\t"))
	f.close()
	print("TEST steps ",JSON.stringify(proof))
	quit(2 if proof.values().has(false) else 0)
