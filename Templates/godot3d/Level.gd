extends Node3D

@export_group("Motion in metres")
@export_range(0.1,90,.1) var speed = 5.5
@export_range(0.1,90,.1) var jump = 8.4
@export_range(0.1,90,.1) var gravity = 22.0
@export_range(0.1,90,.1) var dash = 11.0
@export_group("Atmosphere")
@export_enum("dawn","dusk","night") var lighting = "dawn"
@export var scenery = true

var camera: Camera3D
var actor: CharacterBody3D
var pivot: Node3D
var spring: SpringArm3D
var skin
var hud
var sfx
var marks: Array = []
var origin := Vector3.ZERO
var height := 1.64
var initial_angle := 0.0
var angle = 0.0
var tilt = -.142
var distance = 5.9
var look = Vector3.FORWARD
var walking = false
var cool = 0.0
var burst = 0.0
var grace = 0.0
var buffered = 0.0
var last_space = false
var last_shift = false
var heading = Vector3.FORWARD
var world
var orbiting := false

func _ready():
	var spawn
	for item in $Layout.get_children():
		if item.get("kind")=="spawn": spawn=item
		if item.get("kind")=="mark": marks.append(item)
	if spawn:
		origin=spawn.position
		initial_angle=spawn.rotation.y
		height=clampf(spawn.dims.y,.2,6)
	actor=CharacterBody3D.new()
	actor.name="Walker"
	actor.floor_snap_length=.21
	actor.floor_max_angle=.87266
	var collision=CollisionShape3D.new()
	collision.shape=CapsuleShape3D.new()
	collision.shape.radius=minf(height*.41,spawn.dims.x*.43 if spawn else .31)
	collision.shape.height=height
	collision.position.y=height*.5
	actor.add_child(collision)
	add_child(actor)
	skin=preload("Walker.gd").new()
	actor.add_child(skin)
	skin.setup(height,spawn.tint if spawn else Color("14acbc"))
	world=preload("Sky.gd").new()
	add_child(world)
	world.setup(lighting,scenery)
	if scenery:
		for s in [-1,1]:
			var crown = $Layout.get_node_or_null("LeftCrown" if s<0 else "RightCrown")
			if crown:world.flag(crown.position+Vector3(s*.64,0,.16),s)
	pivot=Node3D.new()
	add_child(pivot)
	spring=SpringArm3D.new()
	spring.shape=SphereShape3D.new()
	spring.shape.radius=.204
	spring.margin=.095
	spring.spring_length=distance
	spring.add_excluded_object(actor.get_rid())
	pivot.add_child(spring)
	camera=Camera3D.new()
	spring.add_child(camera)
	camera.fov=59
	camera.near=.065
	camera.far=164
	camera.current=true
	var overlay=CanvasLayer.new()
	overlay.layer=9
	add_child(overlay)
	hud=preload("Hud.gd").new()
	overlay.add_child(hud)
	hud.setup(self)
	sfx=preload("Chime.gd").new()
	add_child(sfx)
	reset()

func _unhandled_input(e):
	if e is InputEventMouseButton:
		if e.button_index==MOUSE_BUTTON_RIGHT:
			orbiting = e.pressed
			Input.mouse_mode=Input.MOUSE_MODE_CAPTURED if e.pressed else Input.MOUSE_MODE_VISIBLE
		if e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			distance=clampf(distance+(-.55 if e.button_index==MOUSE_BUTTON_WHEEL_UP else .55),2.5,10.)
	if e is InputEventMouseMotion and orbiting:
		angle-=e.relative.x*.0031
		tilt=clampf(tilt-e.relative.y*.0024,-1.18,.19)

func _notification(what):
	if what==NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		orbiting = false
		Input.mouse_mode=Input.MOUSE_MODE_VISIBLE

func reset():
	angle=initial_angle
	tilt=-.142
	actor.position=origin
	actor.velocity=Vector3.ZERO
	actor.reset_physics_interpolation()
	pivot.position=origin+Vector3.UP*height*1.05
	pivot.rotation=Vector3(tilt,angle,0)
	skin.rotation.y=initial_angle
	heading=Vector3.FORWARD.rotated(Vector3.UP,angle)
	walking=false
	buffered=0
	grace=0
	burst=0
	cool=0
	for mark in marks:
		mark.picked=false
		mark.generated.visible=true
	hud.clear()

func celebrate(at: Vector3):
	var bits=CPUParticles3D.new()
	bits.amount=35
	bits.lifetime=.59
	bits.one_shot=true
	bits.explosiveness=.98
	bits.direction=Vector3.UP
	bits.spread=102
	bits.initial_velocity_min=1.37
	bits.initial_velocity_max=4.36
	bits.gravity=Vector3(0,-7,0)
	bits.mesh=BoxMesh.new()
	bits.mesh.size=Vector3(.047,.074,.047)
	bits.mesh.material=world.material(Color("ffcf72"),2.2)
	bits.position=at
	add_child(bits)
	bits.finished.connect(bits.queue_free)
	bits.emitting=true

func down(code):
	return Input.is_physical_key_pressed(code)

func _physics_process(dt: float):
	var grounded=actor.is_on_floor()
	var dx=int(down(KEY_D) or down(KEY_RIGHT))-int(down(KEY_A) or down(KEY_LEFT))
	var dz=int(down(KEY_S) or down(KEY_DOWN))-int(down(KEY_W) or down(KEY_UP))
	var dir=Vector3(dx,0,dz).normalized().rotated(Vector3.UP,angle)
	var up=down(KEY_SPACE)
	var shift=down(KEY_SHIFT)
	if dir!=Vector3.ZERO or up or shift: walking=true
	grace=.105 if grounded else maxf(0,grace-dt)
	buffered=.13 if up and not last_space else maxf(0,buffered-dt)
	cool=maxf(0,cool-dt)
	burst=maxf(0,burst-dt)
	if dir.length_squared()>.01 and burst<=0:
		heading=dir
	if shift and not last_shift and cool<=0:
		look=heading
		burst=.148
		cool=.74
		sfx.play_note("dash")
	if buffered>0 and grace>0 and burst<=0:
		actor.velocity.y=jump
		buffered=0
		grace=0
		sfx.play_note("jump")
	if not up and last_space and actor.velocity.y>0:actor.velocity.y*=.6
	if burst>0:
		actor.velocity=look*dash
	else:
		actor.velocity.x=move_toward(actor.velocity.x,dir.x*speed,(74 if grounded else 47)*dt)
		actor.velocity.z=move_toward(actor.velocity.z,dir.z*speed,(74 if grounded else 47)*dt)
		actor.velocity.y=maxf(-42,actor.velocity.y-gravity*dt)
	last_space=up
	last_shift=shift
	var before=actor.velocity.y
	actor.move_and_slide()
	if actor.is_on_floor() and not grounded and before<-3:
		sfx.play_note("land")
	var walk=Vector2(actor.velocity.x,actor.velocity.z).length()
	skin.pose(dt,walk,actor.is_on_floor(),burst>0)
	skin.rotation.y=lerp_angle(skin.rotation.y,atan2(-heading.x,-heading.z),1-exp(-17*dt))
	if actor.position.y<origin.y-13.5:reset()
	for mark in marks:
		if mark.picked:continue
		var pos=actor.position+Vector3.UP*clampf(mark.position.y-actor.position.y,0,height)
		if pos.distance_to(mark.position)<maxf(.8,mark.dims.x*.67):
			mark.picked=true
			mark.generated.visible=false
			sfx.play_note("gem",hud.collected)
			hud.hit()
			celebrate(mark.position)
	var target=actor.position+Vector3.UP*height*1.05
	pivot.position=pivot.position.lerp(target,1-exp(-16*dt))
	pivot.rotation=Vector3(tilt,angle,0)
	spring.spring_length=lerpf(spring.spring_length,distance,1-exp(-11*dt))
	camera.fov=lerpf(camera.fov,63 if burst>0 else 59,1-exp(-9*dt))
