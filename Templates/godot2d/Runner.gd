extends Node2D
var t = 0.0
var stride = 0.0
var signx = 1
var running = 0.0
var air = false
var dash = false

func pose(dt,v,face,flooring,quick):
	t += dt
	signx = face
	stride += clampf(absf(v)/26.,0,19)*dt
	running = lerpf(running,clampf(absf(v)/300,0,1),minf(1,14*dt))
	air = not flooring
	dash = quick
	queue_redraw()

func poly(points,color):
	draw_colored_polygon(PackedVector2Array(points),Color(color))

func limb(a,b,c,col,width):
	var pts = PackedVector2Array([a,b,c])
	draw_polyline(pts,col,width,true)
	draw_circle(b,width*.5,col,true,-1,true)
	draw_circle(c,width*.49,col,true,-1,true)

func _draw():
	var ink = Color("122033")
	var brass = Color("e0a658")
	var cyan = Color("86ffe3")
	var bounce = sin(t*3)*1.1+absf(cos(stride))*running*3
	var lean = running*5 + (11 if dash else 0)
	var base = Vector2(lean,-32-bounce)
	draw_set_transform(Vector2.ZERO,0,Vector2(signx,1))
	for s in [-1,1]:
		var k = sin(stride)*s*running
		var col = ink if s<0 else Color("234157")
		var knee = Vector2(k*9+3,-17-maxf(0,k)*9)
		var foot = Vector2(k*16-s*5,-4-absf(minf(0,cos(stride)*s))*12*running)
		if air:
			knee = Vector2(s*9+4,-20-6*s)
			foot = Vector2(-5+s*10,-10-5*s)
		limb(base-Vector2(lean,0),knee,foot,col,10)
		draw_line(foot-Vector2(4,0),foot+Vector2(9,-1),ink,8,true)
		draw_line(foot+Vector2(2,-6),foot+Vector2(7,-4),brass,3,true)
	draw_set_transform(Vector2(signx*base.x,base.y),-.08*signx*running,Vector2(signx,1))
	var end = -34-running*23
	var yy = -13+sin(t*6)*5
	poly([Vector2(-4,-24),Vector2(end*.54,-21),Vector2(end,yy-3),Vector2(end+7,yy+1),Vector2(end+2,yy+6),Vector2(-4,-13)],"e04a2c")
	poly([Vector2(-13,4),Vector2(-11,-19),Vector2(-2,-26),Vector2(11,-17),Vector2(9,2),Vector2(14,9),Vector2(-16,8)],"131d32")
	poly([Vector2(-9,-18),Vector2(7,-18),Vector2(9,3),Vector2(-9,1)],"177378")
	draw_line(Vector2(-12,1),Vector2(10,1),brass,4,true)
	draw_circle(Vector2(1,-34),18,ink,true,-1,true)
	draw_circle(Vector2(2,-35),15,Color("f1ad4b"),true,-1,true)
	poly([Vector2(-11,-45),Vector2(0,-56),Vector2(13,-46),Vector2(8,-43),Vector2(-8,-40)],"ffcc6e")
	draw_circle(Vector2(8,-33),11,Color("0b2032"),true,-1,true)
	draw_line(Vector2(2,-34),Vector2(15,-34),cyan,4,true)
	draw_circle(Vector2(-10,-34),6,Color("804131"),true,-1,true)
	draw_circle(Vector2(-10,-34),3,Color("ffd473"),true,-1,true)
	draw_line(Vector2(-13,-21),Vector2(11,-18),Color("ee5931"),7,true)
	var wave = Vector2(-13+sin(stride)*13*running,-3 if not air else -17)
	limb(Vector2(-7,-14),Vector2(-14,-9),wave,ink,11)
	draw_circle(wave,5,Color("c56a40"),true,-1,true)
	draw_line(Vector2(-11,-13),Vector2(-4,-13),brass,4,true)
