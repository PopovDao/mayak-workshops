extends Control

var scene
var secs = 0.0
func setup(ref):
	scene = ref
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE

func _process(dt):
	secs += dt
	queue_redraw()

func poly(pts,col):
	draw_colored_polygon(PackedVector2Array(pts),col)

func box(x,y,w,h,col):
	draw_rect(Rect2(x,y,w,h),col)

func ridge(col,offset,height,rough,seednum):
	var rng = RandomNumberGenerator.new()
	rng.seed = seednum
	var points = []
	var dx = 34
	var scroll = int(offset/dx)
	var details = floori(size.x/dx)+7
	for k in range(-3,details):
		var slot = k+scroll
		var x = slot*dx-offset
		var y = height+rough*(sin(slot*.58+seednum)+.42*sin(slot*1.37+1)+.2*cos(slot*7.89))
		points.append(Vector2(x,y))
	points.append(Vector2(size.x+300,size.y+300))
	points.append(Vector2(-300,size.y+300))
	poly(points,col)

func lighthouse(cx,cy,f,col):
	draw_set_transform(Vector2(cx,cy),0,Vector2.ONE*f)
	poly([Vector2(-22,0),Vector2(-11,-153),Vector2(11,-153),Vector2(22,0)],col)
	poly([Vector2(-30,-5),Vector2(23,-4),Vector2(89,62),Vector2(115,170),Vector2(-118,170),Vector2(-72,56)],col)
	box(-16,-153,32,8,col)
	box(-13,-179,26,27,col)
	box(-7,-172,14,15,Color("ffebaa"))
	poly([Vector2(-15,-179),Vector2(15,-179),Vector2(0,-193)],col)
	draw_line(Vector2(0,-192),Vector2(0,-226),col,2)
	poly([Vector2(1,-222),Vector2(27,-218),Vector2(1,-209)],Color("bd5741"))
	for i in 3:
		box(-3,-35-i*40,6,15,Color("ffb56d"))
	for s in [1,-1]:
		poly([Vector2(7*s,-171),Vector2(418*s,-192),Vector2(418*s,-142),Vector2(7*s,-159)],Color("fff7bb25"))
	draw_set_transform(Vector2.ZERO,0,Vector2.ONE)

func span(cx,cy,f,col):
	draw_set_transform(Vector2(cx,cy),0,Vector2.ONE*f)
	for x in [-54.,-30.,-22.,-13.,17.,38.,53.,71.]:
		var h = 8+15*absf(cos(x*28))
		box(x, -h,16,h,col)
		if h>14:
			box(x+4,-h+6,3,5,Color("fdba71"))
	box(-86,0,196,6,col)
	for j in [0.,73.]:
		box(-46+j,2,16,300,col)
		for s in [-1,1]:
			draw_line(Vector2(-39+j,40),Vector2(-39+j+34*s,2),col,7)
	draw_line(Vector2(7,0),Vector2(7,-61),col,3)
	draw_line(Vector2(7,-58),Vector2(86,-74),col,3)
	draw_line(Vector2(7,-43),Vector2(80,-72),col,2)
	draw_line(Vector2(71,-71),Vector2(71,-36),col,1.5)
	draw_set_transform(Vector2.ZERO,0,Vector2.ONE)

func _draw():
	if not is_instance_valid(scene) or not scene.camera:
		return
	var cx = scene.camera.position.x
	var cy = clampf(-scene.camera.position.y-124,-180,190)
	var w = size.x
	var h = size.y
	if not scene.scenery:
		draw_rect(Rect2(Vector2.ZERO,size),Color("132330"))
		for j in range(ceili(w/64)+2):
			var x = j*64-fposmod(cx-w*.5,64)
			draw_line(Vector2(x,0),Vector2(x,h),Color("253844"),1)
		for j in range(ceili(h/64)+2):
			var y = j*64-fposmod(scene.camera.position.y-h*.5,64)
			draw_line(Vector2(0,y),Vector2(w,y),Color("253844"),1)
		return
	var night = scene.lighting=="night"
	var gradient = [Color("303563"),Color("b85b77"),Color("ffa960"),Color("ffdc87"),Color("bc6267")]
	if night:
		gradient = [Color("091433"),Color("153957"),Color("35647a"),Color("8b999c"),Color("142e44")]
	elif scene.lighting=="dawn":
		gradient = [Color("165476"),Color("6397a9"),Color("ffc588"),Color("ffefbe"),Color("ce7466")]
	for k in 240:
		var u = k/240.*4
		box(0,h*k/240.,w,h/240.+1,gradient[int(u)].lerp(gradient[int(u)+1],fmod(u,1.)))
	var sun = Vector2(w*.66-cx*.034,h*.406+cy*.03)
	var radius = minf(h*.123,w*.105)
	var warm = Color("ffca71") if not night else Color("a2d8fe")
	for k in range(16,0,-1):
		draw_circle(sun,radius*(1+k*.14),Color(warm,.037),true,-1,true)
	draw_circle(sun,radius,Color("fff0bd") if not night else Color("cef0ff"),true,-1,true)
	var rng = RandomNumberGenerator.new()
	rng.seed = 1989
	for j in 72:
		var y = rng.randf_range(.03,.58)*h
		var x = fposmod(rng.randf()*(w+920)+secs*(1+6*y/h)-cx*.04,w+920)-460
		var length = rng.randf_range(56.,468.)
		var height = rng.randf_range(3.,17.)
		var col = Color(gradient[0],rng.randf_range(.06,.18))
		poly([Vector2(x,y),Vector2(x+length*.54,y-height),Vector2(x+length,y),Vector2(x+length*.62,y+height*.14)],col)
		if night:
			draw_circle(Vector2(x,y),rng.randf_range(.5,2),Color("d8faffaf"))
	for j in 9:
		var x = fposmod(w*.26+j*18+secs*15-cx*.12,w+280)-110
		var y = h*.29+sin(j)*21+j*3+cos(secs+j)*6
		var flap = sin(j+secs*3)*4-2
		draw_polyline(PackedVector2Array([Vector2(x-6,y+flap),Vector2(x,y),Vector2(x+6,y+flap)]),Color("503546"),2,true)
	var distant = Color("ac626c") if not night else Color("2d5067")
	ridge(distant,.11*cx,h*.562+cy*.19,60,760)
	var city = Color("75455b") if not night else Color("213e56")
	for k in range(-3,10):
		var x = k*314+48-cx*.25
		var y = h*(.56+.065*sin(k*5.21))+cy*.18
		if k%4==1:
			lighthouse(x,y,.95,city)
		else:
			span(x,y,.66+.27*sin(k),city)
	ridge(city,cx*.25,h*.587+cy*.25,33,35)
	var foreground = Color("382f49") if not night else Color("10283e")
	var baseline = h*.728+cy*.36
	for k in range(-4,10):
		var x = k*492+80-cx*.46
		span(x+196,baseline-50,1.18,foreground)
		box(x-5,baseline-140,10,425,foreground)
		box(x-17,baseline-132,34,5,foreground)
		var wire = PackedVector2Array()
		for j in 25:
			wire.append(Vector2(x+j*20.5,baseline-129+sin(PI*j/24.)*68))
		draw_polyline(wire,foreground,3,true)
	ridge(foreground,cx*.46,baseline,43,125)
	ridge(Color("172637"),cx*.74,baseline+105,43,910)
	for k in 49:
		var pos = Vector2(fposmod(k*213.4+secs*(16+k%13)-cx*.83,w+20),h-fposmod(k*71+secs*(9+k%5),h*.74))
		draw_circle(pos,1+k%3*.5,Color("ffcc77a9"))
