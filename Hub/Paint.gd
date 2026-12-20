extends Control
const TEXT = preload("res://art/GolosText.ttf")
const SERIF = preload("res://art/Alegreya.ttf")
const LOGO = preload("res://art/mark.svg")
const G2 = preload("res://art/g2.png")
const G3 = preload("res://art/g3.png")

const PAGE = Color("0e151d")
const PANEL = Color("151f29")
const DARK = Color("101922")
const RAISE = Color("202e39")
const EDGE = Color("2b3b46")
const FG = Color("f4f1e9")
const MUTED = Color("a0b3c1")
const GREEN = Color("82d1b6")
const GOLD = Color("f6bf70")
const INK = Color("1b2024")
const RED = Color("ff9c88")
const BLUE = Color("82bce6")
const UI_SIZE = Vector2(1480,920)
const ENGINES = ["godot2d","godot3d","unity","unreal"]
const TITLES = ["Godot 2D","Godot 3D","Unity 6","Unreal Engine 5"]
const ACCENTS = [Color("ffaf75"),Color("82d4bc"),Color("98c0ea"),Color("c3a7e9")]
const SHORT = ["G2","G3","U6","UE"]
var zones = []
var mouse := Vector2(-1,-1)
var hovering = ""
var font_heavy
var main_style
var selected_style

func init_paint():
	font_heavy = FontVariation.new()
	font_heavy.base_font=TEXT
	font_heavy.variation_opentype={TextServerManager.get_primary_interface().name_to_tag("weight"):610}
	main_style=style(9,DARK,EDGE,1)
	main_style.content_margin_left=12
	main_style.content_margin_right=12
	selected_style=style(9,DARK,GREEN,1)
	selected_style.content_margin_left=12
	selected_style.content_margin_right=12

func style(radius,fill,border=Color.TRANSPARENT,w=0):
	var s=StyleBoxFlat.new()
	s.bg_color=fill
	s.set_corner_radius_all(radius)
	s.set_border_width_all(w)
	s.border_color=border
	s.anti_aliasing=true
	return s

func box(x,y,w,h,fill=PANEL,radius=10,border=Color.TRANSPARENT,bw=1):
	if radius<=0 and border==Color.TRANSPARENT:
		draw_rect(Rect2(x,y,w,h),fill)
	else:
		draw_style_box(style(radius,fill,border,0 if border==Color.TRANSPARENT else bw),Rect2(x,y,w,h))

func row(a,b,c,d,col=EDGE,width=1):
	draw_line(Vector2(a,b),Vector2(c,d),col,width,true)

func project_name(row)->String:
	return str(row.get("name",""))

func tx(x,y,s,px=17,col=FG,w=-1,typ=0,align=HORIZONTAL_ALIGNMENT_LEFT):
	var f=SERIF if typ==2 else (font_heavy if typ==1 else TEXT)
	var st=str(s)
	if w>0 and f.get_string_size(st,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x>w:
		var limit=st.length()-1
		while limit>0 and f.get_string_size(st.left(limit)+"…",HORIZONTAL_ALIGNMENT_LEFT,-1,px).x>w-1:limit-=1
		st=st.left(limit)+"…"
	draw_string(f,Vector2(x,y),st,align,w,px,col)

func center(x,y,w,s,px=17,col=FG,typ=0):
	tx(x,y,s,px,col,w,typ,HORIZONTAL_ALIGNMENT_CENTER)

func para(x,y,w,text,px=16,col=MUTED,max_lines=4):
	draw_multiline_string(TEXT,Vector2(x,y),text,HORIZONTAL_ALIGNMENT_LEFT,w,px,max_lines,col,TextServer.BREAK_MANDATORY|TextServer.BREAK_WORD_BOUND|TextServer.BREAK_ADAPTIVE)

func pic(tex,x,y,w,h):
	var sz=tex.get_size()
	var scale=maxf(w/sz.x,h/sz.y)
	var part=Vector2(w,h)/scale
	draw_texture_rect_region(tex,Rect2(x,y,w,h),Rect2((sz-part)*.5,part))

func hot(key,x,y,w,h,help=""):
	zones.append([key,Rect2(x,y,w,h),help])
	return key==hovering

func tagged(pos: Vector2):
	for idx in range(zones.size()-1,-1,-1):
		if zones[idx][1].has_point(pos):return zones[idx]
	return ["",Rect2(), ""]

func btn(key,x,y,w,h,label,kind="base",symbol="",tip="",enabled=true):
	var over=hot(key,x,y,w,h,tip) if enabled else false
	var back=RAISE
	var color=FG
	var outline=Color("354651")
	match kind:
		"primary":
			back=GOLD
			color=INK
			outline=Color.TRANSPARENT
		"accent":
			back=GREEN
			color=INK
			outline=Color.TRANSPARENT
		"ghost":
			back=Color.TRANSPARENT
			outline=Color.TRANSPARENT
			color=MUTED
		"light":
			back=Color("213735")
			outline=Color("32544e")
			color=GREEN
		"warn":
			back=Color("432f30")
			outline=Color("644041")
			color=RED
		"dim":
			back=DARK
			outline=EDGE
			color=MUTED
	if over:
		back=EDGE if kind=="ghost" else back.lightened(.09)
		if kind in ["ghost","dim"]:color=FG
	if not enabled:
		back=Color("18232c")
		color=Color("637685")
		outline=Color("2a3841")
	box(x,y,w,h,back,9,outline)
	if not symbol.is_empty():
		icon(symbol,x+(w*.5 if label.is_empty() else 22),y+h*.5,color,1.)
	if not label.is_empty():
		var b=24 if not symbol.is_empty() else 0
		center(x+5+b,y+h*.5+(6 if h>=40 else 5),w-10-b,label,17 if h>=40 else 15,color,1)

func icon(id,x,y,c,z=1.):
	draw_set_transform(Vector2(x,y),0,Vector2.ONE*z)
	match id:
		"plus","close":
			if id=="close":draw_set_transform(Vector2(x,y),PI*.25,Vector2.ONE*z)
			row(0,-8,0,8,c,1.9)
			row(-8,0,8,0,c,1.9)
		"play":draw_colored_polygon(PackedVector2Array([Vector2(-5,-8),Vector2(8,0),Vector2(-5,8)]),c)
		"edit":
			for i in [-5,5]:
				row(i,-9,i,9,c,1.7)
				draw_circle(Vector2(i,i*.72),3.5,c,true,-1,true)
		"folder":
			draw_polyline(PackedVector2Array([Vector2(-9,7),Vector2(-9,-7),Vector2(-3,-7),Vector2(0,-4),Vector2(9,-4),Vector2(9,7),Vector2(-9,7)]),c,1.7,true)
			row(-7,-1,8,-1,c,1.3)
		"arrow":
			row(-6,6,6,-6,c,1.8)
			row(-3,-6,6,-6,c,1.8)
			row(6,-6,6,3,c,1.8)
		"copy":
			box(-8,-4,12,13,Color.TRANSPARENT,2,c,2)
			row(-4,-8,8,-8,c,1.6)
			row(8,-8,8,5,c,1.6)
		"camera":
			box(-10,-6,20,14,Color.TRANSPARENT,3,c,2)
			box(-5,-9,9,4,c,1)
			draw_arc(Vector2(0,1),3.5,0,TAU,24,c,1.6,true)
		"import","export":
			var sig=1 if id=="export" else -1
			row(0,-8*sig,0,4*sig,c,1.7)
			row(-5,-3*sig,0,-8*sig,c,1.7)
			row(5,-3*sig,0,-8*sig,c,1.7)
			row(-9,0,-9,8,c,1.6)
			row(-9,8,9,8,c,1.6)
			row(9,8,9,0,c,1.6)
		"refresh":
			draw_arc(Vector2.ZERO,7,-1,4.,32,c,1.8,true)
			row(5,-9,5,-4,c,2)
			row(5,-4,0,-4,c,2)
		"back":
			row(-8,0,8,0,c,1.8)
			row(-8,0,-2,-6,c,1.8)
			row(-8,0,-2,6,c,1.8)
		"check":
			row(-7,0,-1,6,c,2)
			row(-1,6,8,-6,c,2)
		"grid":
			for i in [0,1]:
				for j in [0,1]:box(-8+i*10,-8+j*10,6,6,c,1)
		"gear":
			for r in [4,8]:draw_arc(Vector2.ZERO,r,0,TAU,18,c,1.5,true)
	draw_set_transform(Vector2.ZERO,0,Vector2.ONE)

func emblem(index,x,y,k=1.):
	var c=ACCENTS[index]
	draw_set_transform(Vector2(x,y),0,Vector2(k,k))
	var hi=c.lightened(.28)
	if index==0:
		for q in [[-21,11,15],[-2,0,11],[10,-11,12]]:
			box(q[0],q[1],q[2],5,c,1)
		draw_circle(Vector2(-13,1),4,hi,true,-1,true)
		draw_arc(Vector2(-5,3),13,PI+.1,TAU-.35,12,c,1.6,true)
	elif index==1:
		var p=PackedVector2Array([Vector2(0,-20),Vector2(18,-10),Vector2(18,10),Vector2(0,20),Vector2(-18,10),Vector2(-18,-10),Vector2(0,-20)])
		draw_polyline(p,c,2.2,true)
		row(-17,-10,0,0,c,2)
		row(0,0,18,-10,c,2)
		row(0,0,0,20,c,2)
		row(-9,-15,9,-5,hi,1.7)
		row(9,-5,9,14,hi,1.7)
	elif index==2:
		for n in 3:
			draw_set_transform(Vector2(x,y),n*TAU/3,Vector2(k,k))
			draw_colored_polygon(PackedVector2Array([Vector2(2,-20),Vector2(19,-11),Vector2(19,6),Vector2(12,2),Vector2(12,-7),Vector2(2,-12)]),c)
			row(3,-2,14,-9,hi,2)
	else:
		for j in 3:
			var top=-18+j*10
			var zz=PackedVector2Array([Vector2(-19,top+8),Vector2(0,top),Vector2(19,top+8),Vector2(0,top+16),Vector2(-19,top+8)])
			draw_colored_polygon(zz,c.darkened(.62-j*.09))
			draw_polyline(zz,c,1.7,true)
	draw_set_transform(Vector2.ZERO,0,Vector2.ONE)

func input_box(hint,px=18):
	var e=LineEdit.new()
	e.placeholder_text=hint
	e.add_theme_font_override("font",TEXT)
	e.add_theme_font_size_override("font_size",px)
	for k in ["normal","read_only"]: e.add_theme_stylebox_override(k,main_style)
	e.add_theme_stylebox_override("focus",selected_style)
	e.add_theme_color_override("font_color",FG)
	e.add_theme_color_override("font_placeholder_color",MUTED)
	e.add_theme_color_override("caret_color",GOLD)
	e.add_theme_color_override("selection_color",Color("456982"))
	e.select_all_on_focus=true
	e.context_menu_enabled=true
	e.visible=false
	add_child(e)
	return e

func place(e,x,y,w,h):
	e.position=Vector2(x,y)
	e.size=Vector2(w,h)
	e.visible=true
