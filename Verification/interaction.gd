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
	if OS.get_environment("MAYAK_SCRATCH")!=ui.base or not FileAccess.file_exists(ui.base+"/.mayak-test"):
		print("ERROR: needs a scratch copy")
		quit(2)
		return
	await click(1285,535)
	proof["open"]=ui.page=="edit"
	await click(198,114)
	proof["insert"]=ui.part(ui.active_id).kind=="pillar" and ui.plan_doc.items.size()==74
	await click(1131,319)
	if root.gui_get_focus_owner()==ui.fields.x:
		ui.fields.x.text="4,25"
	await click(1010,171)
	proof["locale"]=ui.part("Pillar1").position[0]==4.25
	await click(1337,193)
	proof["scene"]=ui.plan_settings
	await click(1330,516)
	await click(1117,311)
	if root.gui_get_focus_owner()==ui.fields.speed:ui.fields.speed.text="7.85"
	await click(956,198)
	proof["speed"]=is_equal_approx(ui.plan_doc.movement.speed,7.85)
	proof["night"]=ui.plan_doc.theme=="night"
	await click(1309,48)
	proof["variant"]=ui.page=="projects" and ui.chosen!="Atrium" and ui.selection.items==74 and ui.last_error==""
	print("TEST modified ",ui.chosen," ",ui.last_error)
	if not proof.variant:
		await snap("failed")
		quit(1)
		return
	var key=ui.chosen
	await click(1196,770)
	proof["capture"]=ui.modal=="frame" and ui.last_path.ends_with(".png")
	await snap("fresh-frame")
	await click(1417,46)
	await click(1241,583)
	await click(948,456)
	proof["ue_selected"]=ui.new_engine==3
	ui.new_title.text="My Unreal scene"
	await click(860,679)
	proof["transferred"]=ui.page=="projects" and ui.engine==3 and ui.chosen.begins_with("UE_") and ui.selection.items==74 and ui.selection.origin==key
	await snap("copied")
	await click(198,348)
	await click(805,440)
	await click(891,549)
	proof["unity_measure"]=ui.sample==2 and ui.new_engine==2
	ui.new_title.text="Three meters"
	await click(800,687)
	proof["created"]=ui.engine==2 and ui.selection.get("name")=="Three meters" and ui.selection.items==12 and ui.chosen.begins_with("Unity_")
	await click(1111,187)
	await click(1274,531)
	await click(259,122)
	proof["changed"]=ui.operations().size()>0
	await click(86,44)
	proof["leave"]=ui.modal=="discard"
	await click(851,583)
	proof["undo_discard"]=ui.page=="projects" and ui.modal==""
	print("TEST steps ",JSON.stringify(proof))
	var f=FileAccess.open(out+"/interaction.json",FileAccess.WRITE)
	f.store_string(JSON.stringify(proof,"\t"))
	f.close()
	quit(2 if proof.values().has(false) else 0)
