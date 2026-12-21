extends "res://Paint.gd"

const CANVAS = Rect2(32,154,1018,682)
var source_doc = {}
var plan_doc = {}
var plan_hash = ""
var active_id = ""
var grid_result = {}
var plan_key = ""
var old_steps = []
var zoom_step = 24.
var offset = Vector2.ZERO
var grabbing = ""
var drag_start = Vector2.ZERO
var drag_pos = Vector2.ZERO
var old_center = Vector2.ZERO
var fields = {}
var grid_snap = true
var plan_settings = false
var edit_warning = ""
var plan_roll = 0
var plan_display = ""

func init_fields():
	for id in ["x","y","z","w","h","d","angle","color","speed","jump","dash","gravity"]:
		var e = input_box(id,16)
		e.text_submitted.connect(apply_text.bind(id))
		e.focus_exited.connect(end_text.bind(id))
		fields[id]=e

func init_layout(data):
	grid_result={}
	source_doc=data.scene.duplicate(true)
	plan_doc=source_doc.duplicate(true)
	plan_hash=data.hash
	plan_key=data.key
	plan_display=data.name
	old_steps.clear()
	plan_settings=false
	plan_roll=0
	grabbing=""
	edit_warning=""
	for it in plan_doc.items:
		if it.kind=="spawn":active_id=it.id
	fit_plan()
	update_fields()

func hide_layout():
	for e in fields.values():e.hide()

func is_flat():
	return plan_doc.dimension=="2d"

func axes(p):
	return Vector2(p[0],-p[1] if is_flat() else -p[2])

func footprint(o):
	return Vector2(o.size[0],o.size[1] if is_flat() else o.size[2])

func project_xy(v):
	return CANVAS.get_center()+(v-offset)*zoom_step

func unproject(p):
	return (p-CANVAS.get_center())/zoom_step+offset

func fit_plan():
	if plan_doc.is_empty():return
	var b=Rect2(axes(plan_doc.items[0].position),Vector2.ZERO)
	for i in plan_doc.items:
		var a=axes(i.position)
		var half=footprint(i)*.5
		b=b.expand(a-half).expand(a+half)
	offset=b.get_center()
	zoom_step=clampf(minf((CANVAS.size.x-112)/maxf(2,b.size.x),(CANVAS.size.y-115)/maxf(2,b.size.y)),.065,168.)

func part(id):
	for item in plan_doc.items:
		if item.id==id:return item
	return {}

func find_part(p):
	var found=[]
	for item in plan_doc.items:
		var a=project_xy(axes(item.position))
		var d=(p-a).rotated(deg_to_rad(-item.yaw)).abs()
		var half=footprint(item)*zoom_step*.5
		if d.x<=maxf(7,half.x) and d.y<=maxf(7,half.y):
			found.append([item.id,half.x*half.y])
	if found.is_empty():return ""
	found.sort_custom(func(a,b):return a[1]<b[1])
	return found[0][0]

func number(s):
	return str(snapped(float(s),.00001))

func update_fields():
	if grid_result:
		hide_layout()
		return
	if plan_doc.is_empty():return
	var n=part(active_id)
	if n:
		for j in 3:
			fields[["x","y","z"][j]].text=number(n.position[j])
			fields[["w","h","d"][j]].text=number(n.size[j])
		fields.angle.text=number(n.yaw)
		fields.color.text=n.color
	for k in ["speed","jump","dash","gravity"]:fields[k].text=number(plan_doc.movement[k])
	hide_layout()
	if plan_settings:
		for i in 4:place(fields[["speed","jump","dash","gravity"][i]],1096+163*(i%2),290+90*floori(i/2.),146,42)
	elif n:
		for j in 3:
			if j==2 and is_flat():continue
			place(fields[["x","y","z"][j]],1096+105*j,301,97,40)
			place(fields[["w","h","d"][j]],1096+105*j,386,97,40)
		place(fields.angle,1096,477,144,40)
		place(fields.color,1255,477,148,40)
	queue_redraw()

func apply_text(_value,id):
	fields[id].release_focus()

func end_text(id):
	if plan_doc.is_empty() or not fields[id].visible:return
	var n=part(active_id)
	if not n and not plan_settings:return
	var text=fields[id].text.strip_edges().replace(",",".")
	var value
	var orig
	var pidx=["x","y","z"].find(id)
	var sidx=["w","h","d"].find(id)
	if id=="color":
		value=text.trim_prefix("#").to_upper()
		orig=n.color
		if not value.length()==6 or not value.is_valid_hex_number(false):
			fields[id].text=orig
			edit_warning="Enter six HEX digits"
			queue_redraw()
			return
	else:
		var low=.1
		var high=90.
		if id=="angle":
			orig=n.yaw
			low=-360
			high=360
		elif pidx>=0:
			orig=n.position[pidx]
			low=-2000
			high=2000
		elif sidx>=0:
			orig=n.size[sidx]
			low=.015
			high=1500
		else:orig=plan_doc.movement[id]
		value=text.to_float()
		if not text.is_valid_float() or not is_finite(value) or value<low or value>high:
			edit_warning="Enter a value from "+str(low)+" to "+str(high)
			fields[id].text=number(orig)
			queue_redraw()
			return
	if orig==value:return
	stash()
	if id=="color":n.color=value
	elif id=="angle":n.yaw=value
	elif pidx>=0:n.position[pidx]=value
	elif sidx>=0:n.size[sidx]=value
	else:plan_doc.movement[id]=value
	edit_warning=""
	queue_redraw()

func stash():
	old_steps.append([plan_doc.duplicate(true),active_id])
	if old_steps.size()>64:old_steps.pop_front()

func undo_step():
	if grid_result:exit_grid()
	if old_steps.is_empty():return
	var undo=old_steps.pop_back()
	plan_doc=undo[0]
	active_id=undo[1]
	edit_warning=""
	update_fields()

func make_part(kind):
	if plan_doc.items.size()>=500:
		edit_warning="Scene limit is 500 objects"
		return
	var k=kind.capitalize().replace(" ","")
	var i=1
	while not part(k+str(i)).is_empty():i+=1
	stash()
	active_id=k+str(i)
	var dim=[2.,.42,1.] if is_flat() else [1.7,1.25,1.7]
	if kind=="mark":dim=[.73,1.,.73]
	if kind=="lamp":dim=[.43,.68,.43]
	if kind=="pillar":dim=[1.,2.7,1.]
	var pos=[snapped(offset.x,.25),snapped(-offset.y,.25) if is_flat() else dim[1]*.5,0 if is_flat() else snapped(-offset.y,.25)]
	var entry={"id":active_id,"kind":kind,"position":pos,"size":dim,"yaw":0,"solid":kind in ["box","pillar"],"color":"FFB45E" if kind in ["lamp","mark"] else "588897","asset":""}
	plan_doc.items.append(entry)
	plan_settings=false
	update_fields()

func settings_delta():
	var changes={}
	for k in ["theme","scenery","movement"]:
		if plan_doc[k]!=source_doc[k]:changes[k]=plan_doc[k]
	return changes

func operations():
	var actions=[]
	var by={}
	for it in source_doc.items:by[it.id]=it
	for item in plan_doc.items:
		var values={}
		var add=not by.has(item.id)
		for key in ["position","size","color","yaw","solid","asset"]:
			if add or by[item.id][key]!=item[key]:values[key]=item[key]
		if add:actions.append({"op":"add","id":item.id,"kind":item.kind,"values":values})
		elif not values.is_empty():actions.append({"op":"set","id":item.id,"values":values})
		by.erase(item.id)
	for key in by:actions.append({"op":"remove","id":key})
	var settings=settings_delta()
	if settings:actions.append({"op":"scene","values":settings})
	return actions

func can_offer(ops):
	if ops.is_empty():return false
	for o in ops:
		if o.op!="set":return false
		for key in o.values:
			if key not in ["position","size","yaw"]:return false
	return true

func choose_part(m):
	if not part(m).is_empty():
		active_id=m
		plan_settings=false
		edit_warning=""
		update_fields()

func plan_input(e):
	if e is InputEventMouseMotion and grabbing:
		if grabbing=="move":
			offset=old_center-(e.position-drag_start)/zoom_step
		else:
			var n=part(grabbing)
			if n.is_empty():return
			var delta=(e.position-drag_start)/zoom_step
			var pos=drag_pos+delta
			if grid_snap and not Input.is_key_pressed(KEY_ALT):
				pos=pos.snapped(Vector2(.25,.25))
			n.position[0]=clampf(snapped(pos.x,.001),-2000,2000)
			n.position[1 if is_flat() else 2]=clampf(snapped(-pos.y,.001),-2000,2000)
			update_fields()
		queue_redraw()
	elif e is InputEventMouseButton:
		if not e.pressed and e.button_index in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_RIGHT,MOUSE_BUTTON_MIDDLE]:
			if grabbing:
				grabbing=""
				queue_redraw()
			return
		if not CANVAS.has_point(e.position) or not e.pressed:return
		if e.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			var v=unproject(e.position)
			zoom_step=clampf(zoom_step*(1.18 if e.button_index==MOUSE_BUTTON_WHEEL_UP else 1./1.18),.045,284)
			offset+=v-unproject(e.position)
			queue_redraw()
			return
		if grid_result and e.button_index==MOUSE_BUTTON_LEFT and not Input.is_key_pressed(KEY_SPACE):
			stage_point(e.position)
			return
		drag_start=e.position
		var selected=find_part(e.position)
		if (e.button_index==MOUSE_BUTTON_LEFT and selected) and not Input.is_key_pressed(KEY_SPACE):
			choose_part(selected)
			var current=part(selected)
			grabbing=selected
			drag_pos=axes(current.position)
			stash()
		else:
			grabbing="move"
			old_center=offset
		queue_redraw()

func plan_click(k,v):
	if k in ["startgrid","stopgrid","resample"]:
		if k=="resample" or not grid_result:request_grid()
		else:exit_grid()
		return
	if grid_result and k not in ["fit","grid"]:exit_grid()
	var n=part(active_id)
	match k:
		"item":
			plan_settings=false
			update_fields()
		"prev","next":
			var idx=plan_doc.items.find(n)
			choose_part(plan_doc.items[posmod(idx+(-1 if k=="prev" else 1),plan_doc.items.size())].id)
		"settings":
			plan_settings=true
			update_fields()
		"new":make_part(v)
		"fit":fit_plan()
		"grid":grid_snap=not grid_snap
		"undo":undo_step()
		"solid":
			stash()
			n.solid=not n.solid
		"sky":
			stash()
			plan_doc.theme=v
		"scenery":
			stash()
			plan_doc.scenery=not plan_doc.scenery
		"del":
			if n and n.kind!="spawn":
				stash()
				plan_doc.items.erase(n)
				active_id=plan_doc.items[0].id
				update_fields()
		"dup":
			if n and n.kind!="spawn" and plan_doc.items.size()<500:
				stash()
				var clone=n.duplicate(true)
				var i=2
				while not part(n.id.left(40)+"_"+str(i)).is_empty():i+=1
				clone.id=n.id.left(40)+"_"+str(i)
				clone.position[0]+=.75
				plan_doc.items.append(clone)
				active_id=clone.id
				update_fields()
	queue_redraw()

func draw_plan():
	box(0,0,1480,920,PAGE,0)
	var ops=operations()
	btn("pback",30,20,124,44,"Back","base","back")
	tx(180,53,plan_display,30,FG,466,2)
	tx(666,48,"Changes  "+str(ops.size()),16,GREEN,146)
	btn("pe:undo",816,20,124,44,"Undo","dim","","Ctrl+Z",not old_steps.is_empty())
	btn("poffer",955,20,236,44,"Send to Godot" if get("engine")<2 else ("Send to Unity" if get("engine")==2 else "Send to Unreal"),"base","","Submit position, size and yaw for review",can_offer(ops) and plan_key==get("chosen"))
	btn("psave",1205,20,243,44,"Save version","primary","copy","New project in this workshop",not ops.is_empty())
	row(0,81,1480,81)
	var x=32
	for spec in [["box","Block",113],["pillar","Pillar",132],["lamp","Light",113],["mark","Target",116]]:
		if is_flat() and spec[0]=="pillar":continue
		btn("pe:new:"+spec[0],x,96,spec[2],41,spec[1],"base","plus")
		x+=spec[2]+10
	btn("pe:startgrid",553,96,142,41,"Start points","light" if grid_result else "base","","Check support and obstacles in this view")
	btn("pe:grid",707,96,185,41,"Grid  0.25 m" if grid_snap else "Free drag","light" if grid_snap else "base","grid")
	btn("pe:fit",904,96,146,41,"Fit","base")
	tx(1076,122,"Side view" if is_flat() else "Top view",17,MUTED,205,1)
	tx(1296,122,"X, Y" if is_flat() else "X, Z",17,GREEN,126,1,HORIZONTAL_ALIGNMENT_RIGHT)
	draw_canvas()
	box(1072,154,376,682,PANEL,15,EDGE)
	if grid_result:
		draw_grid_card()
		return
	btn("pe:item",1095,175,146,41,"Object","base" if not plan_settings else "dim")
	btn("pe:settings",1251,175,171,41,"Scene","base" if plan_settings else "dim")
	if plan_settings:
		for j in 4:tx(1096+163*(j%2),273+90*floori(j/2.),["Speed, m/s","Jump, m/s","Dash, m/s","Gravity, m/s²"][j],15,MUTED,150)
		tx(1096,477,"Godot lighting",17,FG,304,1)
		for i in 3:
			var label=["dawn","dusk","night"][i]
			btn("pe:sky:"+label,1096+i*108,498,101,39,["Dawn","Dusk","Night"][i],"light" if plan_doc.theme==label else "dim")
		btn("pe:scenery",1096,559,313,43,"Scenery on" if plan_doc.scenery else "Enable scenery","light" if plan_doc.scenery else "base")
		para(1096,652,306,"All workshops share units. Character and lighting depend on the engine. Unreal receives layout only.",16,MUTED,7)
	else:
		var n=part(active_id)
		if n:
			btn("pe:prev",1096,234,33,33,"‹","base")
			center(1131,259,228,n.id,19,FG,1)
			btn("pe:next",1364,234,36,33,"›","base")
			for i in (2 if is_flat() else 3):
				tx(1096+105*i,293,["X, m","Y, m","Z, m"][i],14,MUTED)
				tx(1096+105*i,377,["Width","Height","Depth"][i],14,MUTED,104)
			tx(1096,467,"Yaw, °",15,MUTED)
			tx(1255,467,"Colour HEX",15,MUTED)
			box(1375,449,22,22,Color(n.color),5)
			if n.kind=="spawn":
				btn("pe:startgrid",1096,541,306,47,"Check start points","light","grid")
				tx(1096,622,"Find clear ground for the player",15,MUTED,311)
			else:
				btn("pe:solid",1096,538,306,44,"Collisions on" if n.solid else "Collisions off","light" if n.solid else "base","","",n.kind not in ["spawn","mark","lamp"])
				btn("pe:dup",1096,600,154,42,"Copy","base","copy","",n.kind!="spawn")
				btn("pe:del",1262,600,140,42,"Remove","warn","","From copy only",n.kind!="spawn")
			row(1096,667,1418,667)
			para(1096,698,306,"Changes stay in your draft until you save a new version. The original project is preserved.",16,MUTED,6)
	if edit_warning:tx(1096,811,edit_warning,14,RED,310)
	tx(36,872,"Left click    select      ·      Right drag    pan      ·      Wheel    zoom      ·      Alt    free drag      ·      Ctrl+Z    undo",16,MUTED,1140)
	tx(1130,873,str(plan_doc.items.size())+" objects",16,GREEN,292,1,HORIZONTAL_ALIGNMENT_RIGHT)

func draw_canvas():
	box(32,154,1018,682,Color("111d26"),0)
	var grid=1.0
	while zoom_step*grid<22:grid*=2
	while zoom_step*grid>76:grid/=2
	var step=zoom_step*grid
	var zero=project_xy(Vector2.ZERO)
	for j in 2:
		var start=CANVAS.position[j]+fposmod(zero[j]-CANVAS.position[j],step)
		var stop=CANVAS.end[j]
		while start<stop:
			var c=Color("44636c") if absf(start-zero[j])<.01 else Color("1e303c")
			if j==0:row(start,154,start,836,c,1)
			else:row(32,start,1050,start,c,1)
			start+=step
	var order=plan_doc.items.duplicate()
	order.sort_custom(func(a,b):
		var sa=footprint(a)
		var sb=footprint(b)
		return sa.x*sa.y>sb.x*sb.y)
	for n in order:
		if n.id!=active_id:shape(n,false)
	shape(part(active_id),not grid_result)
	if grid_result:plot_grid()
	# Mask the plan strictly to the canvas. The toolbar is redrawn by separate layers.
	box(0,154,32,682,PAGE,0)
	box(1050,154,22,682,PAGE,0)
	draw_rect(CANVAS,EDGE,false,1)
	box(48,169,146,33,DARK,5)
	tx(61,192,str(snapped(grid,.001))+" m  /  cell",14,MUTED,125)
	if CANVAS.has_point(mouse) and not grid_result:
		var v=unproject(mouse)
		box(806,789,226,33,DARK,6)
		center(806,812,226,"%.2f    ·    %.2f m" % [v.x,-v.y],15,GREEN)

func shape(n,selected):
	if not n:return
	var p=project_xy(axes(n.position))
	var wh=(footprint(n)*zoom_step).max(Vector2(4.,4.))
	var color=Color(n.color)
	var angle=deg_to_rad(n.yaw)
	var ring=GOLD if selected else color.lightened(.19)
	var alpha=.8 if selected else .50
	var half=wh*.5
	var pts=PackedVector2Array()
	if n.kind in ["pillar","mark","lamp","spawn"]:
		for i in 24:
			pts.append(p+(Vector2.from_angle(i*TAU/24)*half.max(Vector2(5,5))).rotated(angle))
	else:
		for v in [Vector2(-1,-1),Vector2(1,-1),Vector2(1,1),Vector2(-1,1)]:
			pts.append(p+(half*v).rotated(angle))
	var rect=PackedVector2Array([CANVAS.position,Vector2(1050,154),CANVAS.end,Vector2(32,836)])
	var clipped=Geometry2D.intersect_polygons(pts,rect)
	for poly in clipped:
		if poly.size()<3:continue
		draw_colored_polygon(poly,Color(color,alpha))
		poly.append(poly[0])
		draw_polyline(poly,ring,2.7 if selected else 1.1,true)
	if not CANVAS.grow(-14).has_point(p):return
	if n.kind in ["lamp","mark","spawn"]: draw_circle(p,3.6,Color("fff0cc"),true,-1,true)
	if selected:
		var txw=clampf(TEXT.get_string_size(n.id,HORIZONTAL_ALIGNMENT_LEFT,-1,14).x+22,70,232)
		var xx=clampf(p.x-txw*.5,40,1040-txw)
		var yy=clampf(p.y-minf(60.,half.y+36),161,794)
		box(xx,yy,txw,27,GOLD,5)
		center(xx,yy+19,txw,n.id,14,INK,1)

# Candidate previews operate on the draft. A click only stages an ordinary, undoable move.
func exit_grid():
	grid_result={}
	grabbing=""
	edit_warning=""
	update_fields()
	queue_redraw()

func request_grid():
	if get("job"):return
	grabbing=""
	edit_warning=""
	var a=unproject(CANVAS.position+Vector2(28,32))
	var b=unproject(CANVAS.end-Vector2(28,32))
	call("send",{"action":"spawn-grid","name":plan_key,"ops":operations(),"expected":plan_hash,
		"view":[a.x,b.x,-b.y,-a.y],"snap":grid_snap})

func show_grid(d):
	if d.project!=plan_key or d.base_hash!=plan_hash:return
	grid_result=d
	active_id=d.spawn
	plan_settings=false
	grabbing=""
	hide_layout()
	queue_redraw()

func grid_near(p):
	if not grid_result or not CANVAS.has_point(p):return {}
	var candidate={}
	var distance=15.
	for entry in grid_result.rows:
		var q=project_xy(axes(entry.position))
		if not CANVAS.grow(-9).has_point(q):continue
		var d=q.distance_to(p)
		if d<distance:
			candidate=entry
			distance=d
	return candidate

func stage_point(p):
	var point=grid_near(p)
	if point and point.state=="clear":
		var spawn=part(grid_result.spawn)
		if spawn.position!=point.position:
			stash()
			spawn.position=point.position.duplicate()
		exit_grid()

func dot_mark(p,status,hilite=false):
	if hilite:draw_circle(p,11.5,Color("ffe1a2"),false,1.8,true)
	if status=="clear":
		draw_circle(p,6.9,DARK,true,-1,true)
		draw_circle(p,4.45,GREEN,true,-1,true)
	elif status=="block":
		draw_circle(p,6.25,Color("371f24"),true,-1,true)
		draw_line(p-Vector2(2.6,2.6),p+Vector2(2.6,2.6),RED,2.0,true)
		draw_line(p-Vector2(-2.6,2.6),p+Vector2(-2.6,2.6),RED,2.0,true)
	else:
		draw_circle(p,3.5,Color("94a3ae"),false,1.5,true)

func plot_grid():
	var near=grid_near(mouse)
	draw_rect(CANVAS,Color(.02,.05,.09,.38))
	for point in grid_result.rows:
		var pos=project_xy(axes(point.position))
		if CANVAS.grow(-12).has_point(pos):dot_mark(pos,point.state,point==near)
	var spawn=project_xy(axes(part(grid_result.spawn).position))
	if CANVAS.grow(-13).has_point(spawn):
		draw_circle(spawn,10.2,GOLD,false,2.3,true)
		draw_circle(spawn,2.5,GOLD,true,-1,true)

func draw_grid_card():
	var data=grid_result
	var stats=data.counts
	tx(1099,203,"Start points",25,FG,310,1)
	var caption="Platform tops" if data.flat else "At player height  ·  %.2f m"%data.height
	tx(1099,233,caption,16,MUTED,315)
	var index=0
	for item in [["clear","Supported",GREEN],["block","Blocked",RED],["gap","No support",MUTED]]:
		var y=282+index*39
		dot_mark(Vector2(1108,y-6),item[0])
		tx(1128,y,item[1],17,FG,219)
		tx(1348,y,str(int(stats.get(item[0],0))),18,item[2],67,1,HORIZONTAL_ALIGNMENT_RIGHT)
		index+=1
	row(1098,385,1421,385)
	var h=grid_near(mouse)
	if h:
		var ok=h.state=="clear"
		var tone=GREEN if ok else (RED if h.state=="block" else MUTED)
		var what="Support" if ok else ("Blocked by" if h.state=="block" else "Check the floor")
		tx(1099,423,what+"  ·  "+str(h.object) if h.object else what,17,tone,316,1)
		var v=h.position
		tx(1099,454,("X %.2f    Y %.2f"%[v[0],v[1]])+("" if is_flat() else "    Z %.2f"%v[2]),16,FG,318)
		para(1099,491,303,"Click to move the start in this draft. Ctrl+Z undoes the move." if ok else "Choose a green point or edit the layout and check again.",16,MUTED,4)
	else:
		tx(1099,423,"Select a green point",18,FG,307,1)
		para(1099,459,310,"Hover for coordinates. A click changes the draft. A gold ring marks the current start.",16,MUTED,5)
	btn("pe:resample",1098,571,319,43,"Recheck view","base","refresh","Use the current camera bounds")
	btn("pe:stopgrid",1098,623,319,43,"Back to layout","light","back","Esc")
	para(1099,706,309,"Checks character bounds and floor support. Play the level to check that the goal is reachable.",15,MUTED,4)
	var title="Rust" if data.backend=="rust" else "Python"
	tx(1099,807,"%d points  ·  %s  ·  %.1f ms"%[data.rows.size(),title,data.elapsed_ms],15,BLUE,315)
	tx(36,872,"Click    place player      ·      Right drag    pan      ·      Wheel    zoom      ·      Esc    exit preview",16,MUTED,1392)
