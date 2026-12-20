@tool
extends Node2D

@export_enum("box","mark","spawn","lamp","sprite") var kind: String = "box":
	set(v):
		kind = v
		changed()
@export var dims := Vector3.ONE:
	set(v):
		dims = Vector3(maxf(v.x,.015),maxf(v.y,.015),maxf(v.z,.015))
		changed()
@export var tint := Color("597680"):
	set(v):
		tint = v
		changed()
@export var solid := true:
	set(v):
		solid = v
		changed()
@export var asset := "":
	set(v):
		asset = v
		changed()

var need_update = false
var generated: Node2D
var tex: Texture2D
var phase := 0.0
var picked := false

func _ready() -> void:
	phase = get_index()*1.324
	rebuild()

func changed() -> void:
	if is_inside_tree() and not need_update:
		need_update = true
		call_deferred("rebuild")

func rebuild() -> void:
	if not is_inside_tree():
		return
	need_update = false
	if is_instance_valid(generated):
		remove_child(generated)
		generated.queue_free()
	generated = Node2D.new()
	generated.name = "_Display"
	add_child(generated,false,Node.INTERNAL_MODE_BACK)
	if solid:
		var body := StaticBody2D.new()
		var shape := CollisionShape2D.new()
		shape.shape = RectangleShape2D.new()
		shape.shape.size = Vector2(dims.x,dims.y)*64
		body.add_child(shape)
		generated.add_child(body)
	tex = null
	if kind == "sprite" and not asset.is_empty() and asset.get_file() == asset and ResourceLoader.exists("res://models/"+asset):
		tex = load("res://models/"+asset) as Texture2D
	set_process(kind in ["lamp","mark"] and not Engine.is_editor_hint())
	z_index = 5 if kind in ["mark","lamp","spawn"] else 1
	queue_redraw()

func _process(dt: float) -> void:
	phase += dt
	if not picked:
		queue_redraw()

func glow(center: Vector2, radius: float, col: Color) -> void:
	for j in range(12,0,-1):
		draw_circle(center,radius*(.15+.85*j/12.),Color(col,.018+(12-j)*.003),true,-1,true)

func quad(a,b,c,d,col) -> void:
	draw_colored_polygon(PackedVector2Array([a,b,c,d]),col)

func _draw() -> void:
	var wh := Vector2(dims.x,dims.y)*64.0
	var l = -wh.x*.5
	var t = -wh.y*.5
	var w = wh.x
	var h = wh.y
	if kind == "box":
		draw_rect(Rect2(l,t,w,h),tint.darkened(.23))
		if minf(w,h)<14:
			draw_rect(Rect2(l,t,w,minf(4,h*.25)),tint.lightened(.52))
			return
		var cap = minf(13,h*.33)
		var rng := RandomNumberGenerator.new()
		rng.seed = hash(str(name))
		if h > 39:
			for k in range(ceili(w/70.0)):
				var fw = minf(w-70*k,70.)
				var x = l+70*k
				var fill = tint.darkened(rng.randf_range(.07,.31))
				draw_rect(Rect2(x,t+cap,maxf(fw-2,1),h-cap),fill)
				if fw>26:
					draw_line(Vector2(x+6,t+cap),Vector2(x+6,-t-5),Color(tint.lightened(.42),.25),2)
					draw_rect(Rect2(x+11,t+cap+7,fw-19,maxf(6,h-cap-23)),tint.darkened(.44))
					var a = Vector2(x+13,t+cap+10)
					var b = Vector2(x+fw-10,-t-19)
					draw_line(a,b.lerp(a,.06),tint.darkened(.12),6,true)
					for off in [15.,21.]:
						if off+cap<h:
							draw_line(Vector2(x+16,t+cap+off),Vector2(x+fw-14,t+cap+off),Color("bd7253"),2)
			for j in range(3):
				draw_rect(Rect2(l,t+h*(.56+j*.13),w,h*.14),Color("061729",.1+j*.13))
		draw_rect(Rect2(l,t,w,cap),Color("543748"))
		draw_rect(Rect2(l,t+3,w,cap*.54),Color("bc7350"))
		draw_line(Vector2(l,t),Vector2(-l,t),Color("ffe4a1"),3,true)
		for k in range(ceili(w/38.)):
			var x = l+k*38
			draw_line(Vector2(x,t+1),Vector2(x,t+cap),Color("4d3545"),2)
			if x+9 < -l:
				draw_circle(Vector2(x+6,t+cap*.58),1.6,Color("ffbd63"))
		if h>58 and w>65:
			for x in [l+9,-l-9]:
				draw_rect(Rect2(x-5,t+cap,10,22),Color("69443c"))
				draw_rect(Rect2(x-2.5,t+cap+2,5,13),Color("fbc673"))
				glow(Vector2(x,t+cap+9),28,Color("ff9527"))
	elif kind == "sprite":
		if tex:
			draw_texture_rect(tex,Rect2(l,t,w,h),false,tint)
		else:
			draw_rect(Rect2(l,t,w,h),Color("bf4f4a"),false,3)
	elif kind == "spawn" and Engine.is_editor_hint():
		draw_rect(Rect2(l,-h,w,h),Color(tint,.18))
		draw_rect(Rect2(l,-h,w,h),tint,false,2)
		draw_circle(Vector2.ZERO,5,tint)
	elif kind == "lamp":
		glow(Vector2.ZERO,w*(3+.2*sin(phase*4)),tint)
		draw_rect(Rect2(l,t,w,h),Color("502f33"))
		draw_rect(Rect2(l+w*.16,t+h*.12,w*.68,h*.76),tint)
		draw_rect(Rect2(l+w*.27,t+h*.24,w*.46,h*.56),Color("ffffda"))
		draw_line(Vector2(l,t),Vector2(0,t-7),Color("423241"),3)
		draw_line(Vector2(0,t-7),Vector2(-l,t),Color("423241"),3)
	elif kind == "mark" and not picked:
		var c = Vector2(0,4*sin(phase*2.4))
		glow(c,1.1*w,tint)
		var mid = w*.24
		var r = h*.3
		var a = c+Vector2(0,-r)
		var b = c+Vector2(mid,0)
		var f = c+Vector2(0,r)
		var e = c+Vector2(-mid,0)
		quad(a,b,f,e,Color("642f24"))
		quad(c.lerp(a,.87),c.lerp(b,.85),c.lerp(f,.86),c.lerp(e,.86),tint)
		draw_colored_polygon(PackedVector2Array([c.lerp(a,.87),c.lerp(e,.86),c+Vector2(0,4)]),Color("fffedf"))
		draw_arc(c,r+6,-.7+phase,.52+phase,16,Color("fff6ac"),1.5,true)
		draw_arc(c,r+6,2.3+phase,3.7+phase,16,Color("fff6ac"),1.5,true)
