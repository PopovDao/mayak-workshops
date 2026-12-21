extends "res://Paint.gd"
const StageScript = preload("res://CharacterStage.gd")
const CANVAS=Rect2(332,115,740,590)
const LEFT=Rect2(30,179,278,406)
const LIST=Rect2(1118,429,304,264)
const SPEEDS=[.25,.5,1.,1.5,2.]
const PAL=["tide","ember","frost"]
const TAGS=["mixamo","godot","ue5"]
const ACTS={"package":"Packaging models for your engine","start":"Opening library","inspect":"Inspecting model","create":"Building character in Blender","export":"Checking the new copy","look":"Applying colors","validate":"Running Khronos validation","humanoit":"Starting Companion","blender":"Opening Blender"}
var stage
var base=""
var python=""
var task=""
var worker:Thread
var busy_time=0.
var awaiting_close=false
var picker:FileDialog
var items=[]
var caps={}
var moves={}
var profile_list={}
var path=""
var info={}
var title=""
var tech={}
var message=""
var warning=false
var status_timer=0.
var hint=""
var details_file=""
var pressed=""
var modal=""
var view_tab="body"
var move_start=0
var model_start=0
var speed_index=2
var target=""
var chosen_moves=[]
var palette=0
var origin=""
var guide=""
var validation={}
var backend=""
var t_ms=0.
var tint_texture:GradientTexture2D
var playhead_was_running=false
var request_time=0
var auto_turn=false
var is_result=false
var last_view={}
var shown={}
var timed_cache=false

func _ready():
	init_paint()
	get_window().title="Mayak   ·   Characters"
	get_window().min_size=Vector2i(995,620)
	get_tree().auto_accept_quit=false
	base=ProjectSettings.globalize_path("res://").trim_suffix("/").get_base_dir() if OS.has_feature("editor") else OS.get_executable_path().get_base_dir().get_base_dir()
	base=base.replace("\\","/")
	if not OS.has_feature("editor") and FileAccess.file_exists(OS.get_executable_path().get_base_dir().path_join("Characters/workshop.py")):
		base=OS.get_executable_path().get_base_dir().replace("\\","/")
	python=base.path_join("Runtime/Python/python.exe")
	if not FileAccess.file_exists(python):python=base.path_join(".venv/Scripts/python.exe")
	if not FileAccess.file_exists(python):python="python.exe"
	var gradient=Gradient.new()
	gradient.offsets=PackedFloat32Array([0.,.53,1.])
	gradient.colors=PackedColorArray([Color("304654"),Color("1b2c39"),Color("101922")])
	tint_texture=GradientTexture2D.new()
	tint_texture.gradient=gradient
	tint_texture.width=960
	tint_texture.height=740
	tint_texture.fill=GradientTexture2D.FILL_RADIAL
	tint_texture.fill_from=Vector2(.50,.49)
	tint_texture.fill_to=Vector2(1.08,1.03)
	stage=StageScript.new()
	add_child(stage)
	stage.configure()
	picker=FileDialog.new()
	picker.use_native_dialog=true
	picker.access=FileDialog.ACCESS_FILESYSTEM
	picker.file_mode=FileDialog.FILE_MODE_OPEN_FILE
	picker.title="Choose a model to preview"
	picker.add_filter("*.glb","GLB model")
	picker.file_selected.connect(open_file)
	add_child(picker)
	get_window().files_dropped.connect(drop)
	send({"action":"start"})
	if "--character-proof" in OS.get_cmdline_user_args():preload("res://WorkshopProof.gd").character.call_deferred(self)

func run(exe,root,arg):
	var out=[]
	var code=OS.execute(exe,PackedStringArray(["-B","-X","utf8",root+"/Characters/workshop.py","--api",arg]),out,true,false)
	if not out:return {"ok":false,"error":"Python did not respond. Check the interpreter path."}
	var raw=str(out[0]).strip_edges()
	var j=JSON.new()
	if j.parse(raw)==OK and j.data is Dictionary:return j.data
	return {"ok":false,"error":"Exit code "+str(code)+" · "+raw.right(320)}

func send(request):
	if task:return
	if request.action in ["export","validate","package"]:request.version=shown.get("version","")
	task=request.action
	busy_time=0.
	request_time=Time.get_ticks_msec()
	worker=Thread.new()
	var err=worker.start(run.bind(python,base,Marshalls.utf8_to_base64(JSON.stringify(request))))
	if err!=OK:
		worker=null
		task=""
		notify("Could not start the check",true)
	queue_redraw()

func _process(dt):
	if task:
		busy_time+=dt
		if worker and not worker.is_alive():
			var reply=worker.wait_to_finish()
			var op=task
			task=""
			worker=null
			if reply is Dictionary and reply.get("ok",false):
				receive(op,reply.result)
			else:notify(str(reply.get("error","Response error")) if reply is Dictionary else "No response",true)
			if awaiting_close and not task:get_tree().quit()
		queue_redraw()
	if auto_turn and not modal:stage.rotate_view(Vector2(-dt*46.,0))
	if stage.running:queue_redraw()
	if status_timer>0:
		status_timer-=dt
		if status_timer<=0:queue_redraw()

func _notification(what):
	if what==NOTIFICATION_WM_CLOSE_REQUEST:
		if task:
			awaiting_close=true
			notify("Mayak will close after this operation")
		else:get_tree().quit()

func _exit_tree():
	if worker and worker.is_started():worker.wait_to_finish()

func notify(value,bad=false):
	message=value
	warning=bad
	status_timer=10 if bad else 6
	queue_redraw()

func receive(op,data):
	if data.has("items"):
		items=data.items
		model_start=0
	if op in ["start","catalog"]:
		caps=data.capabilities
		profile_list=data.profiles
		moves=data.motions
		guide=data.guide
		if op=="catalog":
			notify("Library refreshed")
			return
	if op=="package":
		origin=data.folder
		notify("Ready in %.1f s   ·   Opened the output folder"%data.package.seconds)
		OS.shell_open(origin)
		return
	if op=="open_folder":
		OS.shell_open(data.folder)
		return
	if op=="validate":
		validation=data.report
		details_file=data.file
		modal="report"
		return
	if op=="humanoit":
		notify("Approve the connection in Humanoit")
		return
	if op=="blender":
		notify("Blender is opening a separate MPFB profile")
		return
	if not data.get("path",""):
		notify("Drop a GLB file here")
		return
	var next=data.path
	var nex=data.info
	if not nex.readable:
		notify("File rejected. "+summary_findings(nex),true)
		return
	var compare=op=="compare"
	var ratio=stage.position_sec()/maxf(.001,stage.duration())
	var was_running=stage.running
	var view=[stage.yaw,stage.pitch,stage.zoom,stage.focus,view_tab]
	var err=stage.show_model(next,stage.clip if (compare or op=="export") else "",data.get("signature",""))
	if err:
		notify(err,true)
		return
	last_view=shown if stage.cache_key and stage.cache_key==shown.get("signature","") else {}
	shown={"path":next,"version":data.get("version",""),"info":nex,"signature":data.get("signature",""),"backend":data.get("backend",""),"elapsed_ms":data.get("elapsed_ms",0.)}
	timed_cache=stage.used_cache
	path=next
	info=nex
	backend=data.get("backend","")
	t_ms=data.get("elapsed_ms",0.)
	modal=""
	view_tab="body"
	validation={}
	details_file=""
	tech=info.compat
	chosen_moves=[]
	target=""
	title=info.name.get_basename()
	is_result=false
	for i in items.size():
		if items[i].path==path:
			title=items[i].title
			is_result=items[i].group=="result"
			if i>=6:model_start=i-5
			else:model_start=0
			break
	order_moves()
	if compare:
		stage.yaw=view[0]
		stage.pitch=view[1]
		stage.zoom=view[2]
		stage.focus=view[3]
		view_tab=view[4]
		stage.update_lens()
		if stage.clip:
			stage.seek_to(ratio*stage.duration())
			if was_running:stage.pause_play()
		notify("Compare  ·  "+info.name+"  ·  Tab to switch back")
		return
	if op in ["export","look","create"]:
		origin=data.path.get_base_dir()
		notify("Ready in "+("%.2f" % ((Time.get_ticks_msec()-request_time)/1000.))+" s. Copy opened. Original preserved.")
	elif data.get("fallback",""):
		notify("Using Python · "+str(data.fallback),true)
	elif stage.reused_look:notify("Materials reused  ·  "+info.name+"  ·  Godot "+str(stage.render_ms)+" ms  ·  Tab to compare")
	elif op!="start":notify("File opened  ·  "+info.name+"  ·  "+str(stage.render_ms)+" ms to import into Godot")
	queue_redraw()

func summary_findings(d):
	var captions={"bad_positions":"Positions","bad_indices":"Indices","bad_joints":"Joints","bad_weights":"Weights","missing_weights":"Missing weights","no_influence":"Zero weights","over_four":"More than four influences","sum_mismatch":"Weight sum","missing_skin":"Unbound"}
	var results=[]
	for v in d.issues:
		if v.severity!="note":results.append(captions.get(v.kind,v.kind)+" · "+str(int(v.count)))
	return ", ".join(results)

func open_file(file):
	if task:return
	if file.get_extension().to_lower()!="glb":
		notify("Choose a self-contained GLB",true)
		return
	send({"action":"inspect","path":file})

func drop(files):
	if files.size()==1:open_file(files[0])
	else:notify("Choose one GLB to preview",true)

func order_moves():
	var sorted=[]
	for k in moves:
		if "Mayak_"+k in stage.clip_names:sorted.append("Mayak_"+k)
	for k in stage.clip_names:
		if not k in sorted:sorted.append(k)
	stage.clip_names=sorted
	move_start=clampi(stage.clip_names.find(stage.clip)-2,0,maxi(0,sorted.size()-6))

func move_title(key):
	var short=key.trim_prefix("Mayak_")
	var old={"Idle_Loop":"Idle","Jog_Fwd_Loop":"Jog","Walk_Loop":"Walk","Sprint_Loop":"Sprint","Animation":"Hammer swing","Spell_Simple_Shoot":"Cast","Sword_Attack":"Sword attack","Melee_Hook":"Hook","Shield_Dash":"Dash","OverhandThrow":"Throw","Sword_Idle":"Sword stance","Hit_Knockback":"Hit"}
	return moves.get(short,old.get(key,short.replace("_"," ")))

func delta_move(signum):
	if not stage.clip_names:return
	var idx=posmod(stage.clip_names.find(stage.clip)+signum,stage.clip_names.size())
	stage.choose(stage.clip_names[idx])
	move_start=clampi(idx-2,0,maxi(0,stage.clip_names.size()-6))

func change_view(k):
	auto_turn=false
	view_tab=k
	stage.view(k)

func seek_screen(x):
	stage.seek_to(clampf((x-474.)/474.,0,1)*stage.duration())

func capture():
	var dir=base+"/Characters/Captures"
	DirAccess.make_dir_recursive_absolute(dir)
	var filename=dir+"/Pose-"+Time.get_datetime_string_from_system().replace(":","-")+"-"+str(Time.get_ticks_usec())+".png"
	var pic3d=stage.get_texture().get_image()
	if pic3d and pic3d.save_png(filename)==OK:
		origin=dir
		notify("Saved to Captures")
		OS.shell_show_in_file_manager(filename)
	else:notify("Could not save the frame",true)

func _input(e):
	if e is InputEventKey and e.pressed and not e.echo:
		if modal:
			if e.keycode==KEY_ESCAPE:modal=""
			queue_redraw()
			return
		if e.ctrl_pressed and e.keycode==KEY_O and not task:
			picker.popup_centered_ratio(.8)
			return
		match e.keycode:
			KEY_TAB:trigger("compare")
			KEY_SPACE:stage.pause_play()
			KEY_LEFT:stage.seek_to(stage.position_sec()-1./30.)
			KEY_RIGHT:stage.seek_to(stage.position_sec()+1./30.)
			KEY_UP:delta_move(-1)
			KEY_DOWN:delta_move(1)
			KEY_F:change_view("body")
			KEY_B:stage.ghost=not stage.ghost
			KEY_1:change_view("body")
			KEY_2:change_view("top")
			KEY_3:change_view("face")
			KEY_ESCAPE:
				if not task:get_tree().change_scene_to_file("res://Dashboard.tscn")
		queue_redraw()

func _gui_input(e):
	if not (e is InputEventMouseMotion or e is InputEventMouseButton):return
	mouse=e.position
	var hit=tagged(mouse)
	var id=hit[0]
	if e is InputEventMouseMotion:
		if pressed=="orbit":
			stage.rotate_view(e.relative)
			auto_turn=false
			view_tab=""
		elif pressed=="pan":stage.slide_view(e.relative)
		elif pressed=="timeline":seek_screen(e.position.x)
		hovering=id
		hint=hit[2]
		mouse_default_cursor_shape=Control.CURSOR_POINTING_HAND if id else Control.CURSOR_ARROW
		if id=="orbit":mouse_default_cursor_shape=Control.CURSOR_DRAG
	elif e is InputEventMouseButton:
		if not modal and e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			var direction=1 if e.button_index==MOUSE_BUTTON_WHEEL_DOWN else -1
			if CANVAS.has_point(mouse):stage.zoom_by(1.12 if direction<0 else 1./1.12)
			elif LIST.has_point(mouse):move_start=clampi(move_start+direction,0,maxi(0,stage.clip_names.size()-6))
			elif LEFT.has_point(mouse):model_start=clampi(model_start+direction,0,maxi(0,items.size()-6))
		if e.button_index in [MOUSE_BUTTON_RIGHT,MOUSE_BUTTON_MIDDLE] and not modal:
			pressed="pan" if e.pressed and id=="orbit" else ""
		if e.button_index==MOUSE_BUTTON_LEFT:
			if e.pressed:
				pressed=id
				if pressed=="timeline":
					playhead_was_running=stage.running
					seek_screen(e.position.x)
				if id=="orbit" and e.double_click:change_view("body")
			else:
				if pressed=="timeline":
					if playhead_was_running and not stage.running:stage.pause_play()
				elif pressed and pressed==id and id!="orbit":trigger(id)
				pressed=""
				hovering=""
	queue_redraw()

func trigger(id):
	var parts=id.split(":")
	var k=parts[1] if parts.size()>1 else ""
	if task and not parts[0] in ["play","clip","camera","prev","next","speed","light","bone","spin","dismiss"]:return
	match parts[0]:
		"back":get_tree().change_scene_to_file("res://Dashboard.tscn")
		"guide":
			if FileAccess.file_exists(guide):OS.shell_open(guide)
		"import":picker.popup_centered_ratio(.78)
		"refresh":send({"action":"catalog"})
		"browse":send({"action":"open_folder","which":k})
		"model":open_file(items[int(k)].path)
		"models":model_start=clampi(model_start+int(k),0,maxi(0,items.size()-6))
		"clips":move_start=clampi(move_start+int(k),0,maxi(0,stage.clip_names.size()-6))
		"clip":stage.choose(stage.clip_names[int(k)])
		"prev":delta_move(-1)
		"next":delta_move(1)
		"camera":change_view(k)
		"play":stage.pause_play()
		"speed":
			speed_index=(speed_index+1)%SPEEDS.size()
			stage.speed(SPEEDS[speed_index])
		"light":stage.set_lamp((stage.theme+1)%3)
		"compare":
			if last_view:receive("compare",last_view)
		"capture":capture()
		"bone":stage.ghost=not stage.ghost
		"spin":auto_turn=not auto_turn
		"locate":
			if path:OS.shell_show_in_file_manager(path)
		"launch":
			if k=="humanoit":modal="humanoit"
			else:send({"action":k})
		"companion":
			modal=""
			send({"action":"humanoit"})
		"web":OS.shell_open("https://humanoit.dev/")
		"help_h":OS.shell_open("https://github.com/azakhary/humanoit/blob/main/LICENSES.md")
		"create":modal="create"
		"palette":palette=int(k)
		"make":
			modal=""
			send({"action":k,"palette":PAL[palette]})
		"validate":send({"action":"validate","path":path})
		"report":modal="report"
		"see_report":
			if details_file:OS.shell_show_in_file_manager(details_file)
		"engines":modal="engines"
		"example":OS.shell_open(base+"/Characters/Example")
		"package":
			modal=""
			send({"action":"package","engine":k,"path":path})
		"export":
			modal="export"
			target=""
			chosen_moves=[]
		"target":target=k
		"move":
			if k in chosen_moves:chosen_moves.erase(k)
			else:chosen_moves.append(k)
		"all":
			if chosen_moves:
				chosen_moves=[]
			else:
				for a in moves:
					if not ("Mayak_"+a) in stage.clip_names:chosen_moves.append(a)
		"submit":
			if target or chosen_moves:
				modal=""
				send({"action":"export","path":path,"target":target,"clips":chosen_moves})
		"dismiss":modal=""
	queue_redraw()

func large_number(v):
	var value=str(int(v))
	if value.length()>3:return large_number(int(value.left(value.length()-3)))+" "+value.right(3)
	return value

func _draw():
	zones.clear()
	box(0,0,1480,920,PAGE,0)
	box(0,0,1480,84,Color("111a22"),0)
	draw_texture_rect(LOGO,Rect2(30,17,49,49),false)
	tx(92,55,"Mayak",34,FG,120,2)
	row(202,26,202,58,EDGE)
	tx(227,53,"Characters",26,FG,310,1)
	btn("back",827,21,185,42,"Projects","ghost","back","Back to projects  ·  Esc")
	btn("guide",1014,21,173,42,"Guide","ghost","arrow")
	btn("import",1203,19,244,46,"Open GLB","primary","folder","A local model with embedded textures  ·  Ctrl + O")
	row(0,84,1480,84)
	draw_library()
	draw_studio()
	draw_info()
	draw_playback()
	draw_status()
	if modal:
		zones.clear()
		box(0,0,1480,920,Color(0.02,.04,.06,.77),0)
		draw_dialog()

func draw_library():
	box(30,115,280,477,PANEL,15,EDGE)
	tx(50,154,"Library",22,FG,176,1)
	btn("refresh",247,126,43,37,"","ghost","refresh","Rescan the workshop folders")
	for pos in range(6):
		var y=176+pos*61
		var idx=model_start+pos
		if idx>=items.size():break
		var item=items[idx]
		var key="model:"+str(idx)
		var over=hot(key,41,y,258,56,item.path.get_file())
		var sel=path==item.path
		if sel or over:box(41,y,258,56,Color("233e3c") if sel else RAISE,9,Color("36554e") if sel else EDGE)
		if sel:box(41,y+9,3,38,GREEN,2)
		var col=GREEN if sel else [GOLD,BLUE,MUTED][posmod(idx,3)]
		var x=69
		draw_polyline(PackedVector2Array([Vector2(x,y+15),Vector2(x+10,y+21),Vector2(x+10,y+34),Vector2(x,y+40),Vector2(x-10,y+34),Vector2(x-10,y+21),Vector2(x,y+15)]),col,1.5,true)
		if item.group=="preset":
			draw_colored_polygon(PackedVector2Array([Vector2(x,y+19),Vector2(x+4,y+27),Vector2(x,y+36),Vector2(x-4,y+27)]),col)
		else:
			row(x-10,y+21,x,y+27,col,1.4)
			row(x+10,y+21,x,y+27,col,1.4)
			row(x,y+27,x,y+39,col,1.4)
		tx(93,y+24,item.title,17,GREEN if sel else FG,195,1)
		tx(93,y+44,item.note,14,MUTED,192)
	if items.size()>6:
		btn("models:-1",45,548,35,31,"↑","dim")
		btn("models:1",85,548,35,31,"↓","dim")
		tx(132,570,str(model_start+1)+"–"+str(model_start+6)+" of "+str(items.size()),14,MUTED,144)
	else:
		tx(53,566,"You can drag a GLB into this window",14,MUTED,245)
	box(30,609,280,232,PANEL,15,EDGE)
	tx(50,646,"Create",21,FG,205,1)
	btn("create",49,665,240,45,"New look","light","plus","Three color schemes and a Blender source")
	btn("launch:humanoit",49,719,240,44,"Humanoit","base","arrow","Official editor and local Companion")
	btn("launch:blender",49,772,240,44,"MPFB in Blender","base","arrow","Open the isolated MPFB profile",caps.get("mpfb",false))

func draw_studio():
	box(330,113,744,594,PANEL,14,EDGE)
	draw_texture_rect(tint_texture,CANVAS,false)
	if stage and stage.actor:
		draw_texture_rect(stage.get_texture(),CANVAS,false)
		hot("orbit",332,115,740,590,"Drag to rotate, scroll to zoom or right-drag to pan")
	else:
		center(332,413,740,"Loading model…" if task else "Drop a GLB here",24,MUTED,1)
	box(349,131,298,45,Color("111c27"),10,EDGE)
	var x=354
	for c in [["body","Full body",92],["top","In game",91],["face","Detail",98]]:
		var id="camera:"+c[0]
		var hover=hot(id,x,136,c[2],35,"Camera  ·  "+c[1])
		if c[0]==view_tab or hover:box(x,136,c[2],35,Color("314957") if c[0]==view_tab else RAISE,7)
		center(x,159,c[2],c[1],15,FG if c[0]==view_tab else MUTED,1)
		x+=c[2]+3
	if last_view:btn("compare",797,132,148,43,"Compare","base","copy","Switch between two cached models  ·  Tab")
	btn("capture",1008,132,45,43,"","base","camera","Save the current frame as PNG",not info.is_empty())
	btn("spin",953,132,45,43,"","light" if auto_turn else "base","refresh","Auto rotate")
	var light_label=["Studio","Amber","Daylight"][stage.theme]
	btn("light",349,645,121,41,light_label,"base","edit","Change lighting")
	btn("bone",919,645,134,41,"Bones","light" if stage.ghost else "base","grid","Show bones  ·  B",not stage.skeletons.is_empty())

func draw_info():
	box(1094,115,354,726,PANEL,15,EDGE)
	if not info:
		tx(1117,155,"No model",21,MUTED)
		return
	tx(1116,157,title,25,FG,256,1)
	btn("locate",1385,126,44,40,"","ghost","folder","Show current file in its folder")
	var desc=summary_findings(info)
	var col=GOLD if desc else GREEN
	draw_circle(Vector2(1123,183),4,col,true,-1,true)
	tx(1136,189,desc if desc else "Geometry and weights checked",15,col,276)
	row(1116,207,1425,207)
	var rigs=info.rigs
	var rig=rigs[0] if rigs else {}
	var label="No skeleton"
	if rig:
		label=str(int(rig.joints))+" joints"
		if tech.available:label+="  ·  "+profile_list[tech.profile]
		elif rig.profile=="soma":label+="  ·  SOMA"
	var values=[["Bones",label],["Triangles",large_number(info.triangles)],["Materials",str(int(info.materials))],["Size","%.2f MB" % (float(info.bytes)/1048576.)]]
	for i in values.size():
		var y=236+i*33
		tx(1116,y,values[i][0],16,MUTED,135)
		tx(1250,y,values[i][1],16,FG,174,1,HORIZONTAL_ALIGNMENT_RIGHT)
	row(1116,354,1425,354)
	tx(1116,396,"Animations",21,FG,150,1)
	tx(1254,395,str(stage.clip_names.size()),17,MUTED,54,1)
	if stage.clip_names.size()>6:
		btn("clips:-1",1339,368,40,36,"↑","dim")
		btn("clips:1",1384,368,40,36,"↓","dim")
	if not stage.clip_names:
		var help="Use Copy GLB to add animations." if tech.get("motion",false) else "No animations in this GLB. You can inspect the bind pose and skeleton."
		para(1116,449,292,help,17,MUTED,5)
	else:
		for i in 6:
			var ix=move_start+i
			if ix>=stage.clip_names.size():break
			var key=stage.clip_names[ix]
			var sel=stage.clip==key
			var y=416+i*46
			var hv=hot("clip:"+str(ix),1108,y,325,42,key)
			if sel or hv:box(1108,y,325,42,Color("243e3e") if sel else RAISE,8)
			if sel:icon("play",1129,y+21,GREEN,.75)
			else:center(1110,y+26,38,"%02d"%(ix+1),13,MUTED)
			tx(1151,y+27,move_title(key),16,GREEN if sel else FG,204,1 if sel else 0)
			tx(1355,y+27,"%.2f s"%stage.player.get_animation(key).length,14,MUTED,65,0,HORIZONTAL_ALIGNMENT_RIGHT)
	if validation:
		var errors=int(validation.errors)
		var hints=int(validation.warnings)
		var label_check="Khronos  ·  "+(str(errors)+" errors" if errors else (str(hints)+" warnings" if hints else "no errors"))
		btn("report",1115,711,310,43,label_check,"warn" if errors else "light","check","Open the full report")
	else:btn("validate",1115,711,310,43,"Validate with Khronos","base","check","Check compliance with glTF",caps.get("khronos",false))
	btn("export",1115,765,155,51,"Copy GLB","base","copy","Change bone names or add clips" if tech.available else tech.get("reason",""),tech.available)
	btn("engines",1280,765,145,51,"Export","primary","export","Files for Godot, Unity or Unreal",tech.available)

func draw_playback():
	box(330,724,744,117,PANEL,14,EDGE)
	var active=not stage.clip.is_empty()
	tx(353,760,move_title(stage.clip) if active else "Bind pose",20,FG,385,1)
	tx(799,759,"%.2f / %.2f s" % [stage.position_sec(),stage.duration()],16,MUTED,147,0,HORIZONTAL_ALIGNMENT_RIGHT)
	btn("prev",346,778,32,42,"‹","ghost","","Previous clip  ·  ↑",active)
	btn("play",380,778,48,43,"","accent","" if active and stage.running else "play","Play or pause  ·  Space",active)
	if active and stage.running:
		for dx in [-4,4]:box(402+dx,792,4,15,INK,1)
	btn("next",431,778,32,42,"›","ghost","","Next clip  ·  ↓",active)
	box(474,797,474,5,Color("3b515e"),2)
	if active:
		var ratio=stage.position_sec()/maxf(.001,stage.duration())
		box(474,797,474*ratio,5,GREEN,2)
		draw_circle(Vector2(474+474*ratio,799.5),6.4,GREEN,true,-1,true)
		hot("timeline",468,778,486,43,"Drag to scrub. Left and right arrows step by 1/30 s.")
	btn("speed",968,777,84,43,str(SPEEDS[speed_index])+"×","base","","Change playback speed",active)

func draw_status():
	row(30,861,1448,861)
	var color=MUTED
	var text=hint if hint else (("Tab to compare     ·     " if last_view else "")+"Drag to rotate     ·     Space to pause     ·     F to frame")
	if status_timer>0:
		text=message
		color=RED if warning else GREEN
	if task:
		text=ACTS.get(task,"Working")+"   ·   %.1f s"%busy_time
		color=GOLD
		if awaiting_close:text="Finishing the current operation before closing"
	tx(33,897,text,16,color,1052)
	if info:
		var trace=("Rust" if backend=="rust" else "Python")+"   ·   %.1f ms"%t_ms+"      /      Godot   ·   %d ms"%stage.render_ms
		if timed_cache:trace="Cached    ·    Godot  %d ms"%stage.render_ms
		tx(1066,896,trace,15,MUTED,377,0,HORIZONTAL_ALIGNMENT_RIGHT)

func draw_dialog():
	var titles={"engines":"Export to engine","create":"Warden","export":"Create a GLB copy","humanoit":"Humanoit","report":"Khronos validation"}
	var left=401
	var top=161 if modal=="export" else 227
	var bottom=760 if modal=="export" else 693
	box(left,top,678,bottom-top,PANEL,19,Color("3b5260"))
	tx(440,top+60,titles.get(modal,""),32,FG,500,1)
	btn("dismiss",998,top+24,49,44,"","ghost","close","Close  ·  Esc")
	if modal=="export":
		tx(440,263,"Bone names",17,MUTED,300,1)
		var ix=0
		for tag in TAGS:
			var real=tech.profile==tag
			var sel=(tag==target) or (real and (target==""))
			var label=profile_list[tag]+("  ·  current" if real else "")
			btn("target:"+("" if real else tag),440+ix*202,281,190,45,label,"light" if sel else "base")
			ix+=1
		para(440,361,582,"Renaming keeps the bind pose. Check the Avatar in Unity or the retarget chains in Unreal.",16,MUTED,3)
		row(440,416,1035,416)
		tx(440,457,"Add animations",19,FG,328,1)
		var can=tech.get("motion",false)
		var remain=0
		for k in moves:
			if not ("Mayak_"+k) in stage.clip_names:remain+=1
		if can and remain>0:
			btn("all",876,430,158,36,"Clear all" if chosen_moves else "Select all","ghost")
			var i=0
			for key in moves:
				var exists=("Mayak_"+key) in stage.clip_names
				var label=moves[key]
				var on=key in chosen_moves
				btn("move:"+key,440+(i%3)*202,481+floori(i/3.)*45,190,37,label,"light" if on else "dim","check" if on or exists else "","",not exists)
				i+=1
		elif not can:para(440,500,572,"You can rename joints. Preview clips require a supported 52-joint rig with standard transforms.",17,MUTED,4)
		else:para(440,500,568,"This file includes all 12 clips. Pick another naming scheme to save a new copy.",17,MUTED,3)
		tx(440,710,"New folder in Results",16,MUTED,316)
		btn("submit",789,679,245,49,"Save GLB","primary","export","Keeps the original file intact",target!="" or not chosen_moves.is_empty())
	elif modal=="engines":
		tx(440,331,title+"    ·    "+str(stage.clip_names.size())+" clips",18,GREEN,572,1)
		para(440,374,589,"Choose a target. Files go into a fresh folder. Unity FBX requires Blender.",17,FG,3)
		for ix in 3:
			var key=["godot","unity","unreal"][ix]
			var engine=["Godot","Unity","Unreal"][ix]
			var glow=[GREEN,BLUE,Color("c3a7e9")][ix]
			var enabled=key!="unity" or caps.get("blender",false)
			var over=enabled and hot("package:"+key,438+ix*202,448,190,100)
			if not enabled:glow=MUTED
			box(438+ix*202,448,190,100,RAISE if over else DARK,9,glow if over else EDGE)
			center(438+ix*202,489,190,engine,19,glow,1)
			center(438+ix*202,521,190,["GLB","FBX · Humanoid","GLB · Interchange"][ix] if enabled else "Set up Blender",15,MUTED)
		btn("example",438,593,241,47,"Examples","base","folder","Three checked Warden files")
		btn("package:all",700,593,332,47,"Export all three","primary","export","Three separate files",caps.get("blender",false))
	elif modal=="create":
		para(440,332,599,"Change fabric, enamel and metal. The quick GLB keeps all 12 clips. Blender can rebuild the mesh without clips.",17,MUTED,3)
		for j in 3:
			var x=440+j*202
			var id="palette:"+str(j)
			var hv=hot(id,x,411,190,104)
			var colors=[["152F47","1D7680","62E4E7","D59749"],["51223D","AA3B35","FFD98A","F2BC75"],["364863","8CAFB2","8BDBFF","DFCCAC"]][j]
			box(x,411,190,104,RAISE if hv or palette==j else DARK,10,GREEN if palette==j else EDGE,2)
			for z in 4:box(x+17+z*40,429,36,37,Color(colors[z]),6)
			center(x,495,190,["Tide","Ember","Frost"][j],17,GREEN if j==palette else FG,1)
		btn("make:look",440,543,286,49,"Animated GLB","primary","plus")
		btn("make:create",747,543,286,49,"Build in Blender","base","edit","Save .blend and .glb in a new folder",caps.get("mpfb",false))
		para(440,635,592,"Both options create separate results. For your own character, use MPFB or Humanoit.",16,MUTED,2)
	elif modal=="humanoit":
		tx(440,329,"Companion "+str(caps.get("companion",""))+"   ·   "+"Installed locally" if caps.get("humanoit",false) else "Web editor available",17,GREEN)
		para(440,369,595,"Open the editor. Review any browser request before connecting. Character packs have separate terms. Approve editor control in Humanoit.",17,FG,5)
		para(440,488,595,"Export a game GLB with 52 joints and drop it here. Keep the Companion window open while connected.",17,MUTED,4)
		btn("web",440,572,264,48,"Web editor","base","arrow")
		btn("companion",718,572,316,48,"Start with Companion","primary","arrow","Opens the browser and a console",caps.get("humanoit",false))
		btn("help_h",440,632,256,39,"Humanoit terms","ghost","arrow")
		btn("browse:inbox",764,632,270,39,"Open Inbox","ghost","folder")
	elif modal=="report":
		var labels=["Errors","Warnings","Notes"]
		for i in 3:
			var count=int(validation[["errors","warnings","infos"][i]])
			var col=[RED,GOLD,BLUE][i] if count else GREEN
			tx(440+i*205,367,str(count),32,col,185,1)
			tx(440+i*205,392,labels[i],16,MUTED,195)
		row(440,421,1035,421)
		if validation.issues:
			var first=validation.issues[0]
			tx(440,463,first.code,17,GOLD,566,1)
			para(440,497,575,str(first.message),16,FG,4)
		else:para(440,474,576,"The validator found no errors or warnings. Also check the grip on props and foot contact during a walk.",18,FG,4)
		btn("see_report",440,598,298,48,"Show JSON report","base","folder")
		btn("dismiss",798,598,236,48,"Done","accent","check")
