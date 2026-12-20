extends Node2D

@export_group("Motion in metres")
@export_range(0.1,90.0,.1) var speed := 5.5
@export_range(0.1,90.0,.1) var jump := 8.4
@export_range(0.1,90.0,.1) var gravity := 22.0
@export_range(0.1,90.0,.1) var dash := 11.0
@export_group("Horizon")
@export_enum("dawn","dusk","night") var lighting = "dusk"
@export var scenery = true
var camera: Camera2D
var actor: CharacterBody2D
var skin
var hud
var marks: Array = []
var origin := Vector2.ZERO
var look = 1
var walking = false
var cool = 0.0
var burst = 0.0
var grace = 0.0
var buffered = 0.0
var last_space = false
var last_shift = false
var sparks := []
var rear
var footsteps := []
var sfx
var px := 64.0
var height = 76.0

func _ready():
	var spawn = null
	for part in $Layout.get_children():
		if part.get("kind")=="spawn": spawn = part
		if part.get("kind")=="mark": marks.append(part)
	if spawn:
		origin = spawn.position
		height = clampf(spawn.dims.y*px,6,550)
	actor = CharacterBody2D.new()
	actor.name = "Walker"
	actor.z_index = 7
	actor.floor_snap_length = 7.0
	var collision = CollisionShape2D.new()
	collision.shape = CapsuleShape2D.new()
	collision.shape.radius = minf(height*.4,spawn.dims.x*px*.42 if spawn else 14)
	collision.shape.height = height
	collision.position.y = -height*.5
	actor.add_child(collision)
	skin = preload("Runner.gd").new()
	skin.scale = Vector2.ONE*height/89.0
	actor.add_child(skin)
	add_child(actor)
	camera = Camera2D.new()
	add_child(camera)
	var backdrop = CanvasLayer.new()
	backdrop.layer = -3
	add_child(backdrop)
	rear = preload("Horizon.gd").new()
	backdrop.add_child(rear)
	rear.setup(self)
	var overlay = CanvasLayer.new()
	overlay.layer = 9
	add_child(overlay)
	hud = preload("Hud.gd").new()
	overlay.add_child(hud)
	hud.setup(self)
	sfx = preload("Chime.gd").new()
	add_child(sfx)
	reset()

func reset():
	look = 1
	actor.position = origin
	actor.velocity = Vector2.ZERO
	camera.position = origin+Vector2(145,-121)
	actor.reset_physics_interpolation()
	walking = false
	grace = 0.0
	buffered = 0
	cool = 0
	burst = 0
	for mark in marks:
		mark.picked = false
		mark.queue_redraw()
	hud.clear()
	sparks.clear()
	footsteps.clear()

func dust(p: Vector2,count: int,c: Color,strength: float):
	for i in count:
		sparks.append([p,Vector2(randf_range(-1.,1.),randf_range(-1.2,-.1))*strength,randf_range(.16,.49),c])

func down(code):
	return Input.is_physical_key_pressed(code)

func _physics_process(dt: float):
	var dir = int(down(KEY_D) or down(KEY_RIGHT))-int(down(KEY_A) or down(KEY_LEFT))
	var grounded = actor.is_on_floor()
	var up = down(KEY_SPACE) or down(KEY_W) or down(KEY_UP)
	var shift = down(KEY_SHIFT)
	if dir or up or shift:
		walking = true
	if dir and burst<=0: look = dir
	grace = .105 if grounded else maxf(0,grace-dt)
	buffered = .13 if up and not last_space else maxf(0,buffered-dt)
	cool = maxf(0,cool-dt)
	burst = maxf(0,burst-dt)
	if shift and not last_shift and cool<=0:
		burst = .148
		cool = .74
		sfx.play_note("dash")
		dust(actor.position,11,Color("aaffdf"),152)
	if buffered>0 and grace>0 and burst<=0:
		actor.velocity.y = -jump*px
		buffered = 0
		grace = 0
		sfx.play_note("jump")
		dust(actor.position,8,Color("f7d69c"),130)
	if not up and last_space and actor.velocity.y<0: actor.velocity.y *= .6
	if burst>0:
		actor.velocity.x = look*dash*px
		actor.velocity.y = 0
		dust(actor.position-Vector2(0,height*.5),1,Color("79e3dd"),110)
	else:
		actor.velocity.x = move_toward(actor.velocity.x,dir*speed*px,px*(74 if grounded else 47)*dt)
		actor.velocity.y = minf(1620.,actor.velocity.y+gravity*dt*px)
	last_space = up
	last_shift = shift
	var before = actor.velocity.y
	actor.move_and_slide()
	if actor.is_on_floor() and not grounded and before>200:
		dust(actor.position,7,Color("f7d69c"),before*.2)
		sfx.play_note("land")
	skin.pose(dt,actor.velocity.x,look,actor.is_on_floor(),burst>0)
	if actor.position.y>origin.y+760:
		reset()
	for mark in marks:
		if mark.picked: continue
		var test = actor.position-Vector2(0,clampf(actor.position.y-mark.position.y,0,height))
		if test.distance_to(mark.position)<maxf(39,mark.dims.x*px*.66):
			mark.picked = true
			mark.queue_redraw()
			sfx.play_note("gem",hud.collected)
			hud.hit()
			dust(mark.position,29,Color("ffda70"),258)
	var desired = actor.position+Vector2(145*look,-121)
	camera.position.x = lerpf(camera.position.x,desired.x,1-exp(-4.8*dt))
	camera.position.y = lerpf(camera.position.y,desired.y,1-exp(-4.1*dt))
	for i in range(sparks.size()-1,-1,-1):
		var p = sparks[i]
		p[0]+=p[1]*dt
		p[1].y+=380*dt
		p[2]-=dt
		if p[2]<=0:sparks.remove_at(i)
	queue_redraw()

func _draw():
	for p in sparks:
		draw_circle(p[0],clampf(p[2]*12,1,4),Color(p[3],minf(p[2]*7,1)),true,-1,true)
