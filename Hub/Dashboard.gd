extends "res://Layout.gd"

var base=""
var py=""
var state={}
var projects=[]
var page="projects"
var engine=1
var chosen=""
var selection={}
var modal=""
var build_action="build"
var status="Checking local editors"
var status_warn=false
var job=""
var pending={}
var worker:Thread
var busy_clock=0.0
var list_index=0
var new_title: LineEdit
var new_engine=1
var sample=0
var from_live=false
var fd:FileDialog
var pick=""
var views={}
var native_views={}
var scan={}
var scanning=""
var last_path=""
var output_blend=""
var timer=0.0
var mouse_hint=""
var pressed=""
var return_to_plan=false
var queued_response={}
var project_files={}
var stored_title=""
var busy_again=false
var pending_close=false
var lightbox_tex
var engine_names=TITLES
var meta={}
var awaiting=""
var last_error=""
var last_ok=""

func _ready():
	init_paint()
	if "--characters" in OS.get_cmdline_user_args() and not get_tree().has_meta("mayak_lab_seen"):
		hide()
		set_process(false)
		get_tree().set_meta("mayak_lab_seen",true)
		get_tree().change_scene_to_file.call_deferred("res://CharacterLab.tscn")
		return
	init_fields()
	get_tree().auto_accept_quit=false
	get_window().min_size=Vector2i(930,578)
	base=ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir() if OS.has_feature("editor") else OS.get_executable_path().get_base_dir().get_base_dir()
	base=base.replace("\\","/")
	if not OS.has_feature("editor") and FileAccess.file_exists(OS.get_executable_path().get_base_dir().path_join("studio/tool.py")):
		base=OS.get_executable_path().get_base_dir().replace("\\","/")
	py=base.path_join("Runtime/Python/python.exe")
	if not FileAccess.file_exists(py):py=base.path_join(".venv/Scripts/python.exe")
	if not FileAccess.file_exists(py):py="python.exe"
	new_title=input_box("Project name")
	new_title.max_length=68
	new_title.text_submitted.connect(func(_s):confirm_dialog())
	fd=FileDialog.new()
	fd.use_native_dialog=true
	fd.access=FileDialog.ACCESS_FILESYSTEM
	fd.title="Select a local file"
	fd.file_selected.connect(file_picked)
	fd.dir_selected.connect(file_picked)
	add_child(fd)
	get_window().title="Mayak   ·   Workshops"
	send({"action":"dashboard"})
	if "--grid-proof" in OS.get_cmdline_user_args():preload("res://WorkshopProof.gd").grid.call_deferred(self)

func send(req):
	if job:return
	job=req.action
	pending=req.duplicate(true)
	busy_clock=0.0
	timer=0
	last_error=""
	var encoded=Marshalls.utf8_to_base64(JSON.stringify(req))
	if encoded.length()>25500:
		var dir=base+"/Cache/Inbox"
		DirAccess.make_dir_recursive_absolute(dir)
		var token=str(Time.get_ticks_usec())+"_"+str(OS.get_process_id())
		var f=FileAccess.open(dir+"/"+token+".json",FileAccess.WRITE)
		if not f:
			job=""
			message("Unable to save the long edit",true)
			return
		f.store_string(JSON.stringify(req))
		f.close()
		encoded="@"+token
	worker=Thread.new()
	var err=worker.start(run_backend.bind(py,base,encoded,req.action))
	if err!=OK:
		job=""
		message("Could not start verification",true)
	queue_redraw()

func run_backend(exe,root,arg,action):
	var script=root+("/Variants/grid.py" if action=="spawn-grid" else "/studio/tool.py")
	var out=[]
	var code=OS.execute(exe,PackedStringArray(["-B","-X","utf8",script,"--api",arg]),out,true,false)
	if out.is_empty():
		return {"ok":false,"error":"Check Python 3.12+ and the studio folder"}
	var reply=JSON.new()
	var content=str(out[0]).strip_edges()
	var error=reply.parse(content)
	if error!=OK:
		return {"ok":false,"error":"Command response "+str(code)+" · "+content.left(380)}
	return reply.data

func _process(dt):
	if job:
		busy_clock+=dt
		if worker and not worker.is_alive():
			var result=worker.wait_to_finish()
			worker=null
			var task=pending
			job=""
			if result is Dictionary:receive(task,result)
			else:message("No command response",true)
			if pending_close and not job:get_tree().quit()
		queue_redraw()
	if timer>0:
		timer-=dt
		if timer<=0:queue_redraw()

func message(s,bad=false,duration=6.0):
	status=str(s)
	status_warn=bad
	timer=duration
	if bad:last_error=status
	else:last_ok=status
	queue_redraw()

func receive(task,result):
	if not result.get("ok",false):
		var reason=result.get("error","Command failed")
		if page=="edit":edit_warning=reason
		message(reason,true,13)
		return
	var data=result.data
	match task.action:
		"spawn-grid":show_grid(data)
		"dashboard":
			state=data
			projects=data.projects
			update_selection()
			var invalid=projects.filter(func(row):return row.has("error"))
			if not invalid.is_empty():
				message("Check the project "+str(invalid[0].key)+"   ·   "+str(invalid[0].error),true,12)
			elif awaiting:
				message(awaiting)
				awaiting=""
			else:message("Projects ready",false,2)
		"create","fork","attach":
			chosen=data.key
			engine=ENGINES.find(data.target)
			awaiting="Project created  "+data.name+"   ·   "+data.key
			if task.action=="attach":awaiting="Object added  "+data.node+"   ·   Check its position on the plan"
			last_path=data.path
			modal=""
			page="projects"
			list_index=0
			hide_layout()
			new_title.hide()
			send({"action":"dashboard"})
		"inspect":
			page="edit"
			init_layout(data)
		"offer":
			message("Edits sent. Review in   ·   "+str(data.next),false,16.)
			selection["pending_offer"]=data.id
			page="projects"
			hide_layout()
			plan_doc={}
		"tm-import","tm-frame":
			lightbox_tex=read_image(data.path)
			last_path=data.path
			modal="frame"
			message("Twinmotion   ·   "+str(int(data.meshes))+" objects   ·   frame saved")
		"show-twinmotion":message("Choose Import → Geometry in Twinmotion. Paste the copied GLB path.",false,12)
		"play-map":message("Opening the saved map in Unreal game mode")
		"show-model":message("Opening the new layout in Blender")
		"editor":message("Sent the open command to "+TITLES[engine])
		"play":
			if data.preview:message("Opened layout preview in Godot 3D")
			else:message("Scene running   ·   Esc to exit")
		"capture","native-frame":
			var t=read_image(data.path)
			if t:
				views[chosen]=t
				native_views[chosen]=data.engine in ["unity","unreal"] and not data.preview
				lightbox_tex=t
				last_path=data.path
				modal="frame"
			message("Frame saved in Reports")
		"blender":
			output_blend=data.blend
			last_path=data.blend
			meta=data
			modal="blender"
			message("Blender project and static GLB ready")
		"build","export":
			last_path=data.path
			if data.kind=="windows":last_path=data.exe
			else:last_path=data.scene
			modal="built"
			message("Build complete")
			if selection:selection["native_scene"]=true
		"scan":
			scan=data
			message("Project inventory complete. No files changed.")
		"test":
			meta=data
			last_path=data.file
			modal="results"
			message("Report saved in Reports")
		"special","folder":message("Opened  "+data.path)
		"check":
			var ok=data.placement_matches and data.descriptor_exists and not data.asset_hashes.values().has(false)
			if ok and data.warnings.is_empty():message("Checked   ·   "+str(int(data.items))+" objects   ·   Files and geometry verified")
			elif not data.warnings.is_empty():message(data.warnings[0],true)
			else:message("Check placement.json, the project and its assets",true)
	queue_redraw()

func read_image(path):
	var im=Image.load_from_file(path)
	if im and not im.is_empty():return ImageTexture.create_from_image(im)
	return null

func visible_projects():
	var arr=[]
	for item in projects:
		if item.get("target","")==ENGINES[engine] and not item.has("error"):
			arr.append(item)
	return arr

func update_selection():
	var list=visible_projects()
	selection={}
	for item in list:
		if item.key==chosen:selection=item
	if selection.is_empty() and not list.is_empty():selection=list[0]
	chosen=selection.get("key","")
	list_index=clampi(list_index,0,maxi(list.size()-5,0))
	if chosen and not views.has(chosen):
		var side=base+"/Cache/Thumbnails/"+chosen+".json"
		if FileAccess.file_exists(side):
			var latest=JSON.parse_string(FileAccess.get_file_as_string(side))
			if latest is Dictionary and latest.get("hash")==selection.hash:
				var file=str(latest.get("file","")).replace("\\","/")
				if file.simplify_path().begins_with(base+"/Reports/Frames/") and FileAccess.file_exists(file):
					var tex=read_image(file)
					if tex:
						views[chosen]=tex
						native_views[chosen]=latest.get("native","")==selection.target
	queue_redraw()

func selected_ready():
	return state.has("editors") and state.editors[ENGINES[engine]].found

func _notification(what):
	if what==NOTIFICATION_WM_CLOSE_REQUEST:
		if job:
			pending_close=true
			message("Finishing the current command")
		elif page=="edit" and not operations().is_empty() and modal!="exit":
			modal="exit"
			hide_layout()
			queue_redraw()
		else:get_tree().quit()

func _exit_tree():
	if worker and worker.is_started():worker.wait_to_finish()

func _input(e):
	if e is InputEventKey and e.pressed and not e.echo:
		if e.keycode==KEY_ESCAPE:
			if job:return
			if modal:close_modal()
			elif page=="edit" and grid_result:exit_grid()
			elif page=="edit":back_edit()
			elif page!="projects":page="projects"
			queue_redraw()
			return
		if job:return
		if get_viewport().gui_get_focus_owner() is LineEdit:return
		if modal:
			if e.keycode==KEY_ENTER and modal in ["create","fork"]:confirm_dialog()
			return
		if page=="edit":
			if e.ctrl_pressed and e.keycode==KEY_Z:undo_step()
			if e.ctrl_pressed and e.keycode==KEY_S:save_layout()
			if e.keycode==KEY_DELETE:plan_click("del","")
			if e.keycode==KEY_F:fit_plan()
		elif page=="projects":
			if e.ctrl_pressed and e.keycode==KEY_N:open_dialog("create")
			if e.keycode==KEY_F5 and chosen:send({"action":"play","name":chosen})
			if e.keycode==KEY_F6 and chosen:send({"action":"inspect","name":chosen})
			if e.keycode in [KEY_1,KEY_2,KEY_3,KEY_4]:
				select_engine(e.keycode-KEY_1)
		queue_redraw()

func _gui_input(e):
	if job:return
	if e is InputEventMouseMotion:
		mouse=e.position
		var hit=tagged(mouse)
		var next=hit[0]
		if hovering!=next or page=="edit":
			hovering=next
			mouse_hint=hit[2]
			mouse_default_cursor_shape=Control.CURSOR_POINTING_HAND if next else Control.CURSOR_ARROW
			queue_redraw()
		if page=="edit" and not modal:
			plan_input(e)
			if grid_result and CANVAS.has_point(mouse):
				var q=grid_near(mouse)
				mouse_default_cursor_shape=Control.CURSOR_POINTING_HAND if q and q.state=="clear" else Control.CURSOR_ARROW
	if e is InputEventMouseButton:
		mouse=e.position
		var hit=tagged(mouse)[0]
		if e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_DOWN,MOUSE_BUTTON_WHEEL_UP] and page=="projects" and not modal:
			if Rect2(34,267,323,551).has_point(e.position):
				list_index=clampi(list_index+(1 if e.button_index==MOUSE_BUTTON_WHEEL_DOWN else -1),0,maxi(0,visible_projects().size()-5))
				queue_redraw()
		if e.button_index==MOUSE_BUTTON_LEFT:
			if e.pressed:
				pressed=hit
				var f=get_viewport().gui_get_focus_owner()
				if f is LineEdit:f.release_focus()
			elif hit and hit==pressed:
				pressed=""
				trigger(hit)
				hovering=""
				queue_redraw()
				return
			elif not e.pressed:pressed=""
		if page=="edit" and not modal:plan_input(e)

func select_engine(i):
	engine=i
	chosen=""
	list_index=0
	status_warn=false
	timer=0
	update_selection()

func change_page(which):
	if which=="characters":
		if page=="edit" and not operations().is_empty():
			message("Save a version or undo the current edits first",true)
			return
		get_tree().change_scene_to_file("res://CharacterLab.tscn")
		return
	page=which
	modal=""
	timer=0
	new_title.hide()
	hide_layout()
	queue_redraw()

func trigger(id):
	var a=id.split(":")
	var first=a[0]
	var second=a[1] if a.size()>1 else ""
	match first:
		"tab":change_page(second)
		"place":
			if second=="this":
				if last_path:
					OS.shell_open(last_path.get_base_dir())
			else:send({"action":"special","place":second})
		"refresh":send({"action":"dashboard"})
		"engine":select_engine(int(second))
		"choose":
			chosen=second
			timer=0
			update_selection()
		"step":
			list_index=clampi(list_index+int(second),0,maxi(0,visible_projects().size()-5))
		"new":open_dialog("create")
		"fork":open_dialog("fork")
		"close":close_modal()
		"confirm":confirm_dialog()
		"setup":sample=int(second)
		"dst":new_engine=int(second)
		"use_live":from_live=not from_live
		"tmpanel":modal="tm"
		"tmcopy":
			DisplayServer.clipboard_set(meta.glb)
			message("GLB path copied")
		"tmimport","tmframe":
			if meta.has("glb"):
				send({"action":"tm-import" if first=="tmimport" else "tm-frame","path":meta.glb,"starter":first=="tmimport"})
		"tmopen":
			if meta.has("glb"):
				DisplayServer.clipboard_set(meta.glb)
				send({"action":"show-twinmotion","path":meta.glb})
		"blendopen":
			if output_blend:send({"action":"show-model","path":output_blend})
		"act":
			if second in ["build","export"]:
				build_action=second
				modal="build_confirm"
			else:send({"action":second,"name":chosen,"clean":second=="capture"})
		"confirmbuild":
			modal=""
			send({"action":build_action,"name":chosen})
		"pick":pick_file(second)
		"pe":plan_click(second,a[2] if a.size()>2 else "")
		"pback":back_edit()
		"psave":save_layout()
		"discard":
			if modal=="exit":get_tree().quit()
			else:change_page("projects")
		"poffer":
			send({"action":"offer","name":plan_key,"ops":operations(),"expected":plan_hash})
		"shot":
			last_path=""
			if views.has(chosen):lightbox_tex=views[chosen]
			elif chosen=="Ink":lightbox_tex=G2
			elif chosen.begins_with("Atrium"):lightbox_tex=G3
			if lightbox_tex:modal="frame"
		"clipboard":
			DisplayServer.clipboard_set(copy_content(second))
			message("Copied to clipboard",false,3)
		"here":
			if last_path:OS.shell_open(last_path.get_base_dir())
		"scan_folder":
			if scan:OS.shell_open(scan.path)
		"openfile":
			if last_path and FileAccess.file_exists(last_path):OS.shell_open(last_path)
	queue_redraw()

func save_layout():
	var ops=operations()
	if ops.is_empty():return
	var label=plan_display.left(53)+" · copy"
	send({"action":"fork","name":plan_key,"expected":plan_hash,"ops":ops,"label":label})

func back_edit():
	if grid_result:
		exit_grid()
		return
	if not operations().is_empty():
		hide_layout()
		modal="discard"
	else:change_page("projects")

func open_dialog(which):
	modal=which
	status_warn=false
	timer=0
	from_live=false
	new_engine=engine
	sample=0
	new_title.text="" if which=="create" else selection.get("name","").left(53)+" · copy"
	new_title.placeholder_text="For example, Lakeside Station" if which=="create" else "Version name"
	place(new_title,451,315,576,52)
	new_title.grab_focus()
	new_title.select_all()
	queue_redraw()

func close_modal():
	modal=""
	new_title.hide()
	if page=="edit":update_fields()
	queue_redraw()

func confirm_dialog():
	if job or modal not in ["create","fork"]:return
	var name=new_title.text.strip_edges()
	if name.is_empty():
		message("Enter a project name",true,7)
		return
	var req={"action":modal,"label":name,"target":ENGINES[new_engine]}
	if modal=="create":
		req.template=["blank","sample","measure"][sample]
	else:
		req.name=chosen
		req.expected=selection.hash
		req.live=from_live
	send(req)

func pick_file(which):
	pick=which
	fd.current_dir=base.get_base_dir()
	fd.filters=PackedStringArray()
	if which=="scan":
		fd.title="Choose the project folder"
		fd.file_mode=FileDialog.FILE_MODE_OPEN_DIR
	else:
		fd.title="Import into a new version"
		fd.file_mode=FileDialog.FILE_MODE_OPEN_FILE
		fd.filters=PackedStringArray(["*.png ; PNG"]) if engine==0 else PackedStringArray(["*.glb ; GLB 2.0"])
	fd.popup_centered_ratio(.74)

func file_picked(path):
	if pick=="scan":send({"action":"scan","path":path})
	elif chosen and engine<2:
		send({"action":"attach","path":path,"name":chosen,"label":selection.name.left(47)+" · "+path.get_file().get_basename().left(15)})

func copy_content(kind):
	match kind:
		"path":return base.replace("/","\\")
		"project":return selection.get("path",base)
		"cli":return "& '"+base.replace("'","''")+"/studio.cmd' status"
		"read":return "& '"+base.replace("'","''")+"/studio.cmd' inspect "+(chosen if chosen else "Atrium")
		"mcp":return base.replace("/","\\")+"\\mcp.cmd"
		"start":return base+"/START.md"
		"prompt":return "In the workshop folder, open "+base+"/START.md and run studio.cmd status and studio.cmd list. "+("Selected project "+chosen+" in "+TITLES[engine]+". Run studio.cmd inspect "+chosen+"." if chosen else "")
		"cad":return base+"/codex-workshops.cmd"
		"server":return JSON.stringify({"mcpServers":{"mayak":{"command":base.path_join(".venv/Scripts/python.exe") if FileAccess.file_exists(base.path_join(".venv/Scripts/python.exe")) else "python.exe","args":["-B","-X","utf8",base+"/Characters/server.py"]}}},"\t")
	return ""

func _draw():
	zones.clear()
	box(0,0,1480,920,PAGE,0)
	if page=="edit":
		draw_plan()
	else:
		draw_header()
		match page:
			"projects":draw_projects()
			"tools":draw_tools()
			"ai":draw_ai()
		draw_footer()
	if modal:
		zones.clear()
		box(0,0,1480,920,Color("02080fc4"),0)
		draw_modal()
	if timer>0 and status_warn:
		box(230,830,1020,72,Color("42262c"),10,Color("934d4c"))
		para(250,859,974,status,16,Color("ffd5c9"),2)
	if job:
		zones.clear()
		box(0,0,1480,920,Color("060b1080"),0)
		var prompt={"spawn-grid":"Checking start points","tm-import":"Importing into Twinmotion","tm-frame":"Reading the Twinmotion viewport","dashboard":"Checking workshops","build":"Building","export":"Exporting and testing the Windows game","play":"Launching scene","editor":"Opening editor","test":"Testing movement","blender":"Building a Blender layout","capture":"Rendering frame","native-frame":"Rendering a frame in the native editor","scan":"Reading project structure","inspect":"Opening plan","attach":"Importing file","create":"Creating project","fork":"Creating version","offer":"Preparing proposal"}.get(job,"Running command")
		box(506,405,468,109,PANEL,15,EDGE)
		draw_arc(Vector2(548,460),15,busy_clock*3,busy_clock*3+4.5,30,GOLD,3.0,true)
		tx(583,455,prompt,21,FG,372,1)
		tx(583,482,"Please wait" if busy_clock<5 else "Working   ·   "+str(int(busy_clock))+" s",15,MUTED,366)

func draw_header():
	box(0,0,1480,82,Color("111a22"),0)
	row(0,82,1480,82)
	draw_texture_rect(LOGO,Rect2(33,16,50,50),false)
	tx(95,56,"Mayak",34,FG,125,2)
	row(215,25,215,59,Color("374855"))
	tx(237,49,"Game workshops",18,MUTED,242,1)
	var pos=475
	for part in [["projects","Projects",126],["tools","Tools",114],["characters","Characters",155],["ai","AI access",134]]:
		var over=hot("tab:"+part[0],pos,9,part[2],70)
		var selected=page==part[0]
		center(pos,49,part[2],part[1],18,FG if selected or over else MUTED,1 if selected else 0)
		if selected:box(pos+16,78,part[2]-32,4,GOLD,2)
		pos+=part[2]+19
	btn("place:guide",1190,20,192,43,"Guide","ghost","arrow","Open the offline guide")
	btn("place:root",1392,20,51,43,"","base","folder","Workshop folder")

func draw_footer():
	row(32,855,1448,855)
	var text=""
	if timer>0 and not status_warn:text=status
	elif hovering and mouse_hint:text=mouse_hint
	elif page=="projects" and chosen:text=selection.path
	else:text=base.replace("/","\\")
	var hover=hot("clipboard:project" if chosen and page=="projects" else "clipboard:path",34,866,1050,42)
	icon("copy",48,886,GREEN if hover else MUTED,.89)
	text=text.replace(base.replace("/","\\"),"Mayak").replace(base,"Mayak")
	tx(70,893,text,15,GREEN if hover else MUTED,1050)
	draw_circle(Vector2(1243,886),4.5,GREEN,true,-1,true)
	tx(1258,892,"Mayak   ·   1.3",15,MUTED,196)

func draw_projects():
	for idx in 4:
		var left=34+idx*357
		var cur=idx==engine
		var over=hot("engine:"+str(idx),left,112,341,116,"Select "+TITLES[idx])
		var accent=ACCENTS[idx]
		var fill=PANEL.lerp(accent,.09) if cur else (RAISE if over else PANEL)
		box(left,112,341,116,fill,13,accent if cur else EDGE,2 if cur else 1)
		box(left+18,136,63,66,Color(accent,.095),12)
		emblem(idx,left+49,169)
		tx(left+97,160,TITLES[idx],23,FG,235,1)
		var installed=state.get("editors",{}).get(ENGINES[idx],{}).get("found",false)
		var short_status="Editor found" if installed else "Project template"
		var details=state.get("editors",{}).get(ENGINES[idx],{})
		if details.get("installing",false):short_status="Installing editor"
		if installed and idx>=2 and details.get("tested",false):short_status="Scene test passed"
		if installed and idx<2:
			var ver=state.editors[ENGINES[idx]].get("version","")
			short_status="Editor "+ver.get_slice(".stable",0).left(12) if ver else "Editor found"
		if state.is_empty():short_status="Checking"
		var tag=GREEN if installed else GOLD
		draw_circle(Vector2(left+102,186),4,tag,true,-1,true)
		tx(left+116,192,short_status,16,tag,192)
	box(34,255,318,576,PANEL,14,EDGE)
	tx(56,298,"Projects",25,FG,185,1)
	btn("refresh",280,269,45,42,"","ghost","refresh","Rescan editors and projects")
	btn("new",54,325,279,49,"New project","primary","plus","Empty scene, course or ruler   ·   Ctrl+N")
	var list=visible_projects()
	var pos=0
	for idx in range(list_index,mini(list_index+5,list.size())):
		var p=list[idx]
		var yy=404+pos*72
		var over=hot("choose:"+p.key,49,yy,285,65,p.path)
		var act=chosen==p.key
		if act or over:
			box(48,yy,289,65,Color("25343f") if act else RAISE,9)
			if act:box(48,yy+10,4,45,ACCENTS[engine],2)
		tx(65,yy+26,project_name(p),17,FG if act else Color("c7d3da"),253,1 if act else 0)
		tx(65,yy+49,p.key,14,ACCENTS[engine] if act else MUTED,251)
		pos+=1
	if list.is_empty():
		para(62,466,242,"No projects yet. Create your first playable scene here.",17,MUTED,6)
	if list.size()>5:
		btn("step:-1",227,773,46,37,"‹","base","","",list_index>0)
		btn("step:1",279,773,46,37,"›","base","","",list_index+5<list.size())
	tx(58,801,"Projects  "+str(list.size()),15,MUTED,174)
	if not selection:
		box(377,255,1070,576,PANEL,14,EDGE)
		emblem(engine,915,435,2.4)
		center(403,550,1018,TITLES[engine],41,FG,2)
		center(403,602,1018,"Start with an empty scene or one of the examples.",20,MUTED)
		btn("new",794,643,248,50,"New project","primary","plus")
		return
	var s=selection
	var native_editor=selected_ready()
	tx(385,296,project_name(s),43,FG,619 if engine>0 else 825,2)
	if engine>0:btn("act:blender",1044,262,188,49,"Blender & GLB","base","export","Build this 3D layout in Blender",not state.get("blender","").is_empty())
	tx(387,330,str(int(s.items))+" objects     /     "+TITLES[engine]+"     /     "+("Editor snapshot available" if s.editor_snapshot else "Version  "+chosen),16,MUTED,817)
	btn("act:folder",1245,262,197,49,"Project folder","base","folder","Open local project files")
	var tex=views.get(chosen,null)
	if not tex and chosen=="Ink":tex=G2
	if not tex and chosen in ["Atrium","AtriumUnity","AtriumUnreal"]:tex=G3
	box(382,357,701,421,Color("172431"),12,EDGE)
	if tex:
		pic(tex,382,357,701,421)
		hot("shot",382,357,701,421,"Enlarge preview")
		box(397,372,231 if engine>=2 else 164,33,Color("0f1824de"),7)
		var label="Godot 3D preview" if engine>=2 else "Godot frame"
		if native_views.get(chosen,false):label="Unity camera" if engine==2 else "Unreal camera"
		tx(411,395,label,15,FG,202,1)
		icon("arrow",610 if engine>=2 else 538,388,FG,.88)
	else:
		emblem(engine,730,495,2.2)
		center(392,609,681,"No frame for this version yet",26,FG,2)
		center(392,647,681,"Capture the game camera in Godot.",16,MUTED)
		btn("act:capture",623,681,220,45,"Capture","light","camera")
	var x=1107
	var w=338
	btn("act:play",x,357,w,56,"Play  ·  F5" if engine<2 else "Preview in Godot 3D","accent","play","Play the course or inspect the layout")
	btn("act:editor",x,424,w,52,"Open editor" if native_editor else "Editor missing","base","arrow","Open the selected project",native_editor)
	btn("act:inspect",x,500,w,49,"Edit plan  ·  F6","base","edit","Select and move objects with the mouse")
	btn("fork",x,561,w,49,"New version","base","copy","Transfer a layout or use an editor snapshot")
	if engine<2:
		btn("pick:attach",x,622,w,49,"Add PNG" if engine==0 else "Add GLB","base","import","Import into a fresh version")
		btn("act:build",x,683,w,49,"Build for Windows","base","export","Export to a new folder and keep the log")
		btn("act:capture",x,746,164,44,"Capture","dim","camera")
		btn("act:test",x+174,746,164,44,"Test run","dim","check","Replay the example inputs and save a report")
	else:
		btn("act:build",x,622,w,49,"Create .unity" if engine==2 else "Create .umap","base","export","Run in the local editor",native_editor)
		if native_editor and s.get("native_scene",false):
			btn("act:native-frame",x,682,164,44,"Unity frame" if engine==2 else "UE frame","dim","camera","Close the editor to capture the saved scene")
		else:
			btn("act:capture",x,682,164,44,"Preview","dim","camera","Capture the layout in Godot")
		btn("act:check",x+174,682,164,44,"Check","dim","check","Check files, coordinates and project data")
		var missing="Native scenes require "+("Unity Editor." if engine==2 else "Unreal Editor.")
		if engine==2 and native_editor:
			btn("act:export",x,742,w,48,"Build for Windows","base","export","Export the last generated scene and test the game")
		elif engine==3 and native_editor and s.get("native_scene",false):
			btn("act:play-map",x,742,164,48,"Run map","base","play","Open the map in Unreal game mode. Alt+F4 exits.")
			btn("act:export",x+174,742,164,48,"Build Win64","base","export","Package a Windows build of the saved map and check the first frame.")
		else:
			para(x,757,w-6,missing if not native_editor else "Your local editor creates the native scene.",15,GOLD if not native_editor else GREEN,3)
	var line="WASD   ·   Space   ·   Shift   ·   RMB to look   ·   R to reset" if engine==1 else ("A and D   ·   Space to jump   ·   Shift to dash   ·   R to reset" if engine==0 else "Preview by Godot. Materials will look different in the target editor.")
	if native_views.get(chosen,false):line="Saved camera frame. F5 opens the portable layout in Godot."
	if s.get("pending_offer",""):
		line="Pending review   ·   "+["Mayak dock in Godot","Mayak dock in Godot","Mayak → 3 Review proposal","Mayak → 3 Review proposal"][engine]
	tx(388,813,line,15,GOLD if s.get("pending_offer","") else MUTED,697)

func draw_tools():
	tx(38,162,"Studio tools",43,FG,1000,2)
	tx(41,199,"Explore existing projects, assets and test results",18,MUTED,1210)
	box(35,238,685,582,PANEL,14,EDGE)
	pic(G3,36,239,683,331)
	box(57,259,200,36,Color("121925e8"),8)
	tx(73,284,"3D example",15,FG,178)
	tx(62,622,"Before and after  ·  Gate",33,FG,618,2)
	para(64,660,596,"Try the ten edits in widen.json on a copy of the demo scene. Compare the original and wider gates in the guide.",17,MUTED,3)
	btn("place:guide",59,738,244,51,"See example","primary","arrow")
	btn("place:examples",322,738,244,51,"Examples folder","base","folder")
	box(745,238,700,324,PANEL,14,EDGE)
	tx(773,287,"Inspect an existing project",27,FG,637,1)
	if scan.is_empty():
		para(774,334,606,"Choose a Godot, Unity or Unreal project folder to see its scenes and file counts. The scanner leaves your files untouched.",18,MUTED,5)
		btn("pick:scan",773,477,278,52,"Choose folder","accent","folder")
	else:
		tx(773,327,scan.engine+"   ·   "+scan.path,16,GREEN,631)
		var bits=[]
		for k in scan.counts:bits.append(k+"   "+str(int(scan.counts[k])))
		tx(772,365,"      ".join(bits),16,FG,634)
		for i in mini(scan.example_scenes.size(),3):tx(773,398+23*i,scan.example_scenes[i],15,MUTED,613)
		if scan.example_scenes.is_empty():tx(773,402,"No saved scenes yet",16,MUTED)
		btn("pick:scan",773,484,218,46,"Another folder","base","folder")
		btn("scan_folder",1008,484,199,46,"Show folder","dim","arrow")
	for i in 3:
		var y=582+81*i
		var place_id=["assets","builds","report"][i]
		var over=hot("place:"+place_id,745,y,700,70)
		box(745,y,700,70,RAISE if over else PANEL,11,EDGE)
		icon(["import","export","check"][i],780,y+34,GREEN)
		tx(813,y+31,["Assets","Builds","Tests and frames"][i],18,FG,505,1)
		tx(813,y+53,["GLB and PNG files with source notes","Build folders and export logs","Camera captures and route reports"][i],14,MUTED,547)
		icon("arrow",1400,y+36,MUTED)

func draw_ai():
	tx(38,159,"Connect an AI client",43,FG,950,2)
	tx(40,199,"Commands run locally. A connected AI client can send the results to its provider.",18,MUTED,1300)
	for i in 3:
		var y=242+i*174
		box(36,y,876,153,PANEL,13,EDGE)
		var pair=["start","cli","mcp"][i]
		tx(61,y+43,["Start a new conversation","Command line","Local MCP"][i],21,FG,792,1)
		box(59,y+62,821,50,DARK,7,EDGE)
		tx(78,y+94,["./START.md","./studio.cmd status","./mcp.cmd"][i],16,GREEN,739)
		btn("clipboard:"+pair,829,y+66,45,41,"","ghost","copy","Copy")
		tx(63,y+136,["Start here for capabilities and limits","Check the editors currently installed","21 tools for projects, layouts and characters over stdio."][i],14,MUTED,805)
	btn("clipboard:prompt",36,776,284,47,"Copy prompt","base","copy")
	btn("clipboard:read",335,776,299,47,"Read scene command","base","copy")
	btn("clipboard:server",649,776,262,47,"MCP settings","base","copy")
	box(936,242,508,581,PANEL,14,EDGE)
	tx(965,292,"Scene exchange",30,FG,414,2)
	for i in 4:
		var y=338+97*i
		draw_circle(Vector2(984,y+2),17,Color("26423e"),true,-1,true)
		center(966,y+8,36,str(i+1),16,GREEN,1)
		para(1018,y,385,["The agent reads the objects, sizes and layout version.","It proposes a change. You can compare every coordinate.","Review the change in the editor or create a separate version.","Unity and Unreal capture layouts using a local editor script."][i],17,FG,4)
	row(968,710,1404,710)
	para(966,750,415,"Connect the server for one Codex session without changing the client profile.",16,MUTED,4)
	btn("clipboard:cad",966,781,412,33,"Copy Codex launcher path","ghost","copy")

func draw_modal():
	if modal=="frame":
		if lightbox_tex:pic(lightbox_tex,94,57,1292,775)
		btn("close",1390,16,54,48,"","base","close")
		center(260,880,960,"Esc    Back to project",18,FG)
		if last_path:btn("here",1089,851,301,51,"Show frame folder","base","folder")
		return
	if modal in ["create","fork"]:
		var fresh=modal=="create"
		box(413,162,654,586,PANEL,18,EDGE)
		tx(450,228,"New project" if fresh else "Layout version",36,FG,522,2)
		btn("close",990,185,49,45,"","ghost","close")
		tx(452,299,"Name",16,MUTED)
		tx(451,407,"Workshop",16,MUTED)
		var labels=["Godot 2D","Godot 3D","Unity 6","Unreal 5"]
		for i in 4:
			var enabled=fresh or ((i==0)==(engine==0))
			btn("dst:"+str(i),451+i*146,422,138,46,labels[i],"light" if new_engine==i else "dim","","",enabled)
		if fresh:
			tx(451,503,"Starting point",16,MUTED)
			for i in 3:
				btn("setup:"+str(i),451+i*195,519,186,45,["Empty","Course","Ruler"][i],"light" if i==sample else "dim")
			para(453,600,562,["Floor and spawn point only. Add the rest yourself.","A sample route with obstacles and targets to test camera and movement.","Five markers spaced three metres apart in a straight line."][sample],16,MUTED,3)
		else:
			var live_available=not str(selection.get("editor_snapshot","")).is_empty()
			btn("use_live",451,495,576,45,"Use the latest editor snapshot" if not from_live else "Using editor snapshot","light" if from_live else "base","check" if from_live else "camera","",live_available)
			para(453,579,565,"Only shared layout data transfers. Editor-only objects, materials and code stay in the source project.",16,MUTED,4)
		if new_engine>=2 and not state.editors[ENGINES[new_engine]].found:tx(451,687,"Template available",16,GOLD,229)
		else:btn("close",451,661,144,46,"Cancel","ghost")
		btn("confirm",716,657,311,54,"Create project" if fresh else "New version","primary","plus")
		return
	if modal=="tm":
		box(410,181,665,549,PANEL,19,EDGE)
		tx(444,244,"Twinmotion review",34,FG,549,2)
		btn("close",1001,206,51,49,"","ghost","close")
		para(445,301,575,"For live import, open a fresh scene in Twinmotion 2027.1. Its built-in MCP server must be running on this computer.",17,MUTED,4)
		para(445,388,572,"Import adds the layout to the active starter scene. It hides the base and ground, frames the layout and takes a picture. Save the project in Twinmotion if you want to keep it.",17,FG,5)
		btn("tmimport",444,484,306,54,"Import into starter","accent","arrow")
		btn("tmframe",762,484,273,54,"Capture existing","base","camera","Read the viewport after you import this layout")
		row(443,567,1035,567)
		tx(445,603,"Prefer manual import?",18,FG,450,1)
		btn("tmcopy",444,634,191,54,"Copy GLB path","base","copy")
		btn("tmopen",646,634,389,54,"Copy path and open Twinmotion","base","arrow")
		return
	if modal=="blender":
		box(404,233,679,442,PANEL,19,EDGE)
		tx(437,295,"Blender layout",37,FG,568,2)
		btn("close",1006,253,51,49,"","ghost","close")
		tx(437,348,"Blender "+meta.version+"      /      "+str(int(meta.meshes))+" models      /      "+str(int(meta.triangles))+" triangles",17,GREEN,606)
		para(437,402,599,"Layout.blend includes individual objects and the start marker. Layout.glb contains static geometry. Scripts and physics stay in the game project.",18,MUTED,5)
		para(437,526,599,last_path.get_base_dir(),15,MUTED,3)
		if state.get("twinmotion","")!="":
			btn("here",437,590,168,53,"Folder","base","folder")
			btn("blendopen",617,590,188,53,"Blender","base","arrow")
			btn("tmpanel",817,590,227,53,"Twinmotion","accent","arrow","Review in Twinmotion or copy the GLB path")
		else:
			btn("here",437,590,263,53,"Show folder","base","folder")
			btn("blendopen",721,590,323,53,"Open in Blender","accent","arrow")
		return
	if modal=="results":
		box(418,196,648,525,PANEL,19,EDGE)
		tx(450,258,"Movement check",35,FG,544,2)
		btn("close",988,218,48,47,"","ghost","close")
		var terms=[["Jump",meta.jump],["Dash",meta.dash],["Reset",meta.reset],["Targets",str(int(meta.markers))+" of "+str(int(meta.count))]]
		if meta.has("camera_input"):terms.append(["Camera turn",meta.camera_input])
		for i in terms.size():
			var y=319+44*i
			var value=terms[i][1]
			tx(452,y,terms[i][0],17,MUTED,264)
			tx(744,y,("Yes" if value else "Check") if value is bool else value,17,RED if value is bool and not value else (GOLD if i==3 and meta.get("all_targets")==false else GREEN),270,1,HORIZONTAL_ALIGNMENT_RIGHT)
			row(452,y+14,1018,y+14)
		var note="This sequence tests the example. Check the path manually after changing a layout."
		if meta.get("all_targets")==false:note="The replay missed a target. Try a different jump or route before changing the layout."
		para(452,561,562,note,16,MUTED,4)
		btn("here",448,637,262,49,"Report folder","base","folder")
		btn("close",753,637,267,49,"Done","accent")
		return
	box(420,266,640,387,PANEL,18,EDGE)
	btn("close",986,287,49,46,"","ghost","close")
	var away=modal in ["exit","discard"]
	var title="Discard this draft?" if away else ("Build complete" if modal=="built" else ("Build a Windows game?" if engine<2 or build_action=="export" else "Build a native scene?"))
	tx(454,335,title,31,FG,516,2)
	var msg="Only this draft will close. Choose Back then Save version to keep your changes." if away else ("Output file\n"+last_path if modal=="built" else ("The exported game gets its own Builds folder. Mayak checks whether it launches." if engine<2 else "Close this project in the editor. Mayak will launch it and create a separate scene file. First import can take several minutes."))
	if modal=="build_confirm" and build_action=="export":
		if engine==3:
			msg="Save and close the map. Mayak packages a copy of the standard level with the flying camera, then checks it in a Windows player. Requires UE 5.9, Windows SDK and 8 GiB free. This can take several minutes."
		else:
			msg="Close this project in Unity. Mayak exports your last saved generated scene, or creates one if needed. The first Windows build may take several minutes."
	para(456,405,555,msg,18,MUTED,6)
	btn("close",452,560,196,51,"Back","base")
	if away:btn("discard",678,560,334,51,"Discard draft","warn")
	elif modal=="built":btn("here",678,560,334,51,"Show folder","accent","folder")
	else:btn("confirmbuild",678,560,334,51,"Continue","primary","export")
