@tool
extends Node3D

@export_enum("box","pillar","mark","spawn","lamp","mesh") var kind: String = "box":
	set(v):
		kind = v
		changed()
@export var dims := Vector3.ONE:
	set(v):
		dims = Vector3(maxf(v.x,.015),maxf(v.y,.015),maxf(v.z,.015))
		changed()
@export var tint := Color("697680"):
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
var generated: Node3D
var phase := 0.0
var picked = false
var animate: Node3D
var glow: OmniLight3D

func _ready():
	phase = get_index()*.74
	rebuild()

func changed():
	if is_inside_tree() and not need_update:
		need_update = true
		call_deferred("rebuild")

func surface(color: Color, energy=0.0, metal=0.0) -> StandardMaterial3D:
	var m = StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = .74 if metal==0 else .41
	m.metallic = metal
	if energy>0:
		m.emission_enabled = true
		m.emission = color
		m.emission_energy_multiplier = energy
	return m

func mesh(parent,form,loc,mat=null) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = form
	m.position = loc
	if mat: m.material_override = mat
	parent.add_child(m)
	return m

func box(size,loc,mat,parent=null):
	var form = BoxMesh.new()
	form.size = size
	return mesh(generated if not parent else parent,form,loc,mat)

func pillar(size,loc,mat,radial=24,parent=null):
	var form = CylinderMesh.new()
	form.height = size.y
	form.top_radius = size.x*.5
	form.bottom_radius = size.x*.5
	form.radial_segments = radial
	form.rings = 1
	var ob = mesh(generated if not parent else parent,form,loc,mat)
	ob.scale.z = size.z/size.x
	return ob

func bounds(root: Node, xform: Transform3D, a: Array):
	var current = xform
	if root is Node3D: current = xform*root.transform
	if root is MeshInstance3D and root.mesh:
		var b = current*root.get_aabb()
		a[0] = a[0].merge(b) if a[1] else b
		a[1] = true
	for n in root.get_children(): bounds(n,current,a)

func import_model() -> bool:
	if asset.is_empty() or asset.get_file()!=asset or not asset.ends_with(".glb"):
		return false
	var path = "res://models/"+asset
	if not ResourceLoader.exists(path):return false
	var packed = load(path) as PackedScene
	if not packed: return false
	var inst = packed.instantiate()
	if not inst is Node3D:
		inst.free()
		return false
	var a = [AABB(),false]
	bounds(inst,Transform3D.IDENTITY,a)
	if not a[1]:
		inst.free()
		return false
	var b: AABB = a[0]
	var target = dims/b.size.max(Vector3.ONE*.0001)
	var container = Node3D.new()
	container.scale = Vector3.ONE*target[target.min_axis_index()]
	container.position = -b.get_center()*container.scale
	generated.add_child(container)
	container.add_child(inst)
	return true

func rebuild():
	if not is_inside_tree(): return
	need_update = false
	if is_instance_valid(generated):
		remove_child(generated)
		generated.queue_free()
	generated = Node3D.new()
	generated.name = "_Display"
	add_child(generated,false,Node.INTERNAL_MODE_BACK)
	animate = null
	glow = null
	set_process(false)
	var mat = surface(tint)
	if solid:
		var body = StaticBody3D.new()
		var hit = CollisionShape3D.new()
		if kind == "pillar" and is_equal_approx(dims.x,dims.z):
			hit.shape = CylinderShape3D.new()
			hit.shape.radius = dims.x*.5
			hit.shape.height = dims.y
		else:
			hit.shape = BoxShape3D.new()
			hit.shape.size = dims
		body.add_child(hit)
		generated.add_child(body)
	match kind:
		"box":
			box(dims,Vector3.ZERO,mat)
			if dims.y>.45 and minf(dims.x,dims.z)>.65:
				var upper = surface(tint.lightened(.21))
				var trim = surface(tint.darkened(.43))
				var line = minf(.09,dims.y*.09)
				var extra = Vector3(dims.x+.012,line,dims.z+.012)
				box(extra,Vector3.UP*(dims.y*.5-line*.52),upper)
				box(extra,Vector3.DOWN*(dims.y*.5-line*1.3),trim)
				if dims.y>2.9 and dims.x>1:
					for s in [-1,1]:
						box(Vector3(dims.x*.09,dims.y*.7,dims.z+.015),Vector3(s*dims.x*.31,0,0),surface(tint.darkened(.18)))
		"pillar":
			pillar(dims,Vector3.ZERO,mat)
			var brass = surface(tint.lightened(.33),.04,.16)
			var shade = surface(tint.darkened(.56))
			for s in [-1,1]:
				pillar(Vector3(dims.x*1.02,dims.y*.087,dims.z*1.02),Vector3.UP*s*dims.y*.451,shade)
				pillar(Vector3(dims.x*1.03,dims.y*.028,dims.z*1.03),Vector3.UP*s*dims.y*.397,brass)
			if dims.y>2.6:
				for j in 12:
					var a = PI*j/6
					var loc = Vector3(sin(a)*dims.x*.498,0,cos(a)*dims.z*.498)
					var flute = box(Vector3(.069*dims.x,dims.y*.68,.031*dims.z),loc,surface(tint.darkened(.21)))
					flute.rotation.y = a
		"lamp","mark":
			var is_token = kind=="mark"
			var bright = surface(tint,1.18 if is_token else .76)
			var frame = surface(Color("714526"),.07,.48)
			animate = Node3D.new()
			generated.add_child(animate)
			if is_token:
				for s in [-1,1]:
					var cone = CylinderMesh.new()
					cone.radial_segments = 5
					cone.rings = 1
					cone.top_radius = 0
					cone.bottom_radius = dims.x*.28
					cone.height = dims.y*.39
					var ob = mesh(animate,cone,Vector3.UP*s*dims.y*.195,bright)
					ob.scale.z=dims.z/dims.x
					if s<0: ob.rotation.z=PI
				var ring = TorusMesh.new()
				ring.inner_radius = dims.x*.47
				ring.outer_radius = dims.x*.51
				var obj = mesh(animate,ring,Vector3.ZERO,surface(Color("fff3ad"),1.72))
				obj.rotation.x = 1.2
			else:
				var ball = SphereMesh.new()
				ball.radial_segments = 16
				ball.rings = 7
				var ob = mesh(animate,ball,Vector3.ZERO,bright)
				ob.scale = dims*.9
				for s in [-1,1]:
					pillar(Vector3(dims.x*.84,dims.y*.18,dims.z*.84),Vector3.UP*s*dims.y*.41,frame,8,animate)
				for j in 4:
					var a=PI*(j*.5+.25)
					box(Vector3(dims.x*.06,dims.y*.79,dims.z*.06),Vector3(sin(a)*dims.x*.42,0,cos(a)*dims.z*.42),frame,animate)
			glow = OmniLight3D.new()
			glow.light_color = tint
			glow.shadow_enabled = false
			glow.omni_range = 2 if is_token else 4.4
			glow.light_energy = .85 if is_token else 2.4
			generated.add_child(glow)
			set_process(not Engine.is_editor_hint())
		"spawn":
			if Engine.is_editor_hint():
				mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				mat.albedo_color = Color(tint,.51)
				pillar(dims,Vector3.UP*dims.y*.5,mat)
				box(Vector3(dims.x*.16,.08,dims.z),Vector3(0,.04,-dims.z*.52),surface(tint,.5))
		"mesh":
			if not import_model():
				box(dims,Vector3.ZERO,surface(Color("df4c5d")))
				if not Engine.is_editor_hint(): push_error("Missing or empty GLB "+asset)

func _process(dt):
	phase += dt
	if not is_instance_valid(animate):return
	if kind=="mark":
		generated.visible = not picked
		animate.position.y = sin(phase*2.9)*.11
		animate.rotation.y = phase*1.58
	elif is_instance_valid(glow):
		glow.light_energy = 1.45+.2*sin(phase*5.12)+.07*sin(phase*11.41)
