extends SubViewport
## Isolated runtime GLB viewer. UI and cameras never enter the user's game projects.
const RES = Vector2i(1332,1062)
var anchor: Node3D
var actor: Node3D
var player: AnimationPlayer
var lens: Camera3D
var studio: Node3D
var picket: MeshInstance3D
var edge: DirectionalLight3D
var env: Environment
var clip_names=[]
var clip=""
var running=false
var rate=1.0
var yaw=0.
var pitch=0.
var zoom=1.0
var focus=Vector3.ZERO
var mid=Vector3.ZERO
var radius=1.
var aspect_mode="body"
var ghost=false
var skeletons=[]
var skel_mesh: MeshInstance3D
var lines: ImmediateMesh
var ink: StandardMaterial3D
var theme=0
var render_ms=0
var stage_size=0.0
var headroom=false

func configure():
	size=RES
	own_world_3d=true
	transparent_bg=true
	render_target_update_mode=SubViewport.UPDATE_ALWAYS
	msaa_3d=Viewport.MSAA_4X
	positional_shadow_atlas_size=2048
	studio=Node3D.new()
	add_child(studio)
	lens=Camera3D.new()
	lens.projection=Camera3D.PROJECTION_ORTHOGONAL
	lens.current=true
	lens.near=.01
	lens.far=150.
	studio.add_child(lens)
	var lighting=WorldEnvironment.new()
	env=Environment.new()
	env.background_mode=Environment.BG_COLOR
	env.background_color=Color(0,0,0,0)
	env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color=Color("b3c4d7")
	env.ambient_light_energy=.46
	env.tonemap_mode=Environment.TONE_MAPPER_ACES
	env.tonemap_exposure=.95
	lighting.environment=env
	studio.add_child(lighting)
	direct(Vector3(3.1,5.1,3.9),"ffefdb",1.50,true)
	direct(Vector3(-3.,1.55,4.),"d0dffa",.52,false)
	edge=direct(Vector3(-2.4,2.95,-3.6),"94cce4",1.36,false)
	anchor=Node3D.new()
	studio.add_child(anchor)
	make_floor()
	ink=StandardMaterial3D.new()
	ink.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
	ink.vertex_color_use_as_albedo=true
	ink.no_depth_test=true
	ink.render_priority=10
	skel_mesh=MeshInstance3D.new()
	lines=ImmediateMesh.new()
	skel_mesh.mesh=lines
	skel_mesh.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	skel_mesh.extra_cull_margin=50.
	studio.add_child(skel_mesh)
	view("body")

func direct(pos,col,power,shadow):
	var lamp=DirectionalLight3D.new()
	lamp.light_color=Color(col)
	lamp.light_energy=power
	lamp.shadow_enabled=shadow
	if shadow:
		lamp.directional_shadow_mode=DirectionalLight3D.SHADOW_ORTHOGONAL
		lamp.directional_shadow_max_distance=15.0
		lamp.shadow_opacity=.86
		lamp.shadow_normal_bias=.6
		lamp.shadow_bias=.035
	studio.add_child(lamp)
	lamp.position=pos
	lamp.look_at(Vector3.ZERO)
	return lamp

func finish_mat(tone,rough=.6,metal=.0):
	var mat=StandardMaterial3D.new()
	mat.albedo_color=Color(tone)
	mat.roughness=rough
	mat.metallic=metal
	mat.metallic_specular=.10
	mat.specular_mode=BaseMaterial3D.SPECULAR_DISABLED
	return mat

func disc(r1,r2,y,h,mat):
	var shape=CylinderMesh.new()
	shape.top_radius=r1
	shape.bottom_radius=r2
	shape.height=h
	shape.radial_segments=120
	shape.material=mat
	var ob=MeshInstance3D.new()
	ob.mesh=shape
	ob.position.y=y
	ob.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	picket.add_child(ob)

func make_floor():
	picket=MeshInstance3D.new()
	studio.add_child(picket)
	disc(.86,.88,-.056,.048,finish_mat("162432"))
	disc(.848,.862,-.032,.006,finish_mat("a58052",.65,.22))
	disc(.82,.847,-.015,.03,finish_mat("334049",.65,.10))
	disc(.78,.78,.0008,.0016,finish_mat("202832",.92,.06))
	var sm=ImmediateMesh.new()
	sm.surface_begin(Mesh.PRIMITIVE_LINES,finish_mat("A38C65",.45,.47))
	for i in range(96):
		var dir=Vector3(sin(i*TAU/96.),0,cos(i*TAU/96.))
		sm.surface_add_vertex(dir*.808+Vector3.UP*.003)
		sm.surface_add_vertex(dir*(.782 if i%8==0 else .799)+Vector3.UP*.003)
	sm.surface_end()
	picket.mesh=sm
	picket.scale=Vector3(.944,1.,.944)
	picket.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

var parked:Node3D
var cache_key=""
var actor_key=""
var cache_bounds=AABB()
var actor_bounds=AABB()
var cache_pose=Transform3D.IDENTITY
var base_pose=Transform3D.IDENTITY
var used_cache=false
const Materials=preload("res://CharacterMaterials.gd")
var keep_looks=true
var reused_look=false
var active_look={}
var parked_look={}

func _exit_tree():
	if is_instance_valid(parked):
		parked.free()
		parked=null

func show_model(file,preferred="",signature=""):
	var tick=Time.get_ticks_usec()
	var fresh:Node3D
	var next_look={}
	reused_look=false
	var bounds=AABB()
	used_cache=signature!="" and signature==cache_key and is_instance_valid(parked)
	if used_cache:
		fresh=parked
		next_look=parked_look
		parked=null
		bounds=cache_bounds
		fresh.transform=cache_pose
		anchor.add_child(fresh)
	else:
		var imported=Materials.read_scene(file,active_look,parked_look,keep_looks)
		if imported.error:return imported.error
		fresh=imported.scene
		next_look=imported.group
		reused_look=imported.reused
		for type in ["Camera3D","Light3D"]:
			for node in fresh.find_children("*",type,true,false):
				node.get_parent().remove_child(node)
				node.free()
		var any=false
		anchor.add_child(fresh)
		for mesh in fresh.find_children("*","MeshInstance3D",true,false):
			if mesh.mesh:
				var part=mesh.global_transform*mesh.get_aabb()
				if part.size.is_finite() and part.position.is_finite() and part.size.length_squared()>.0000001:
					bounds=bounds.merge(part) if any else part
					any=true
		if not any or bounds.size.length()>1e6:
			fresh.free()
			return "Could not determine model bounds"
	if is_instance_valid(parked):parked.free()
	parked=null
	parked_look={}
	cache_key=""
	if actor:
		if actor_key!="" and actor_key!=signature:
			if player:player.stop()
			anchor.remove_child(actor)
			parked=actor
			parked_look=active_look
			cache_pose=base_pose
			cache_bounds=actor_bounds
			cache_key=actor_key
		else:actor.free()
	actor_key=signature
	active_look=next_look
	actor_bounds=bounds
	base_pose=fresh.transform
	actor=fresh
	var old_t=actor.transform
	var span=maxf(maxf(bounds.size.y,bounds.size.x*.72),bounds.size.z*.72)
	var scaling=1.76/maxf(.00001,span)
	var base=Vector3(bounds.get_center().x,bounds.position.y,bounds.get_center().z)
	actor.transform=Transform3D(Basis.IDENTITY.scaled(Vector3.ONE*scaling),-base*scaling)*old_t
	skeletons=actor.find_children("*","Skeleton3D",true,false)
	stage_size=bounds.size.y*scaling
	mid=Vector3(0.,stage_size*.49,0.)
	radius=maxf(1.08,stage_size*.66)
	clip_names.clear()
	player=null
	clip=""
	running=false
	for candidate in actor.find_children("*","AnimationPlayer",true,false):
		if candidate.get_animation_list().size()>0:
			player=candidate
			break
	if player:
		for key in player.get_animation_list():
			if str(key)!="RESET":
				clip_names.append(str(key))
		var start=preferred
		if not start in clip_names:
			start=""
			for label in ["Mayak_Idle","Idle_Loop","Idle","Survey","Animation"]:
				if label in clip_names:
					start=label
					break
		if not start and clip_names:start=clip_names[0]
		if start:choose(start)
	if not skeletons:ghost=false
	headroom=false
	view("body")
	render_ms=roundi((Time.get_ticks_usec()-tick)/1000.)
	return ""

func choose(key):
	if not player or not key in clip_names:return
	clip=key
	player.get_animation(key).loop_mode=Animation.LOOP_LINEAR
	player.play(key)
	player.seek(0.,true)
	player.speed_scale=rate
	running=true

func duration():
	return float(player.current_animation_length) if player and clip else 0.

func position_sec():
	return minf(duration(),player.current_animation_position) if player and clip else 0.

func pause_play():
	if not player or not clip:return
	if running:
		player.pause()
	else:
		player.play()
	running=not running

func seek_to(s):
	if not player or not clip:return
	if running:pause_play()
	player.seek(clampf(s,0.,maxf(0.,duration()-.0001)),true)

func speed(value):
	rate=value
	if player:player.speed_scale=rate

func view(mode):
	aspect_mode=mode
	yaw=-.32
	pitch=.184
	zoom=1.
	focus=mid
	if headroom and mode=="body":
		focus=mid+Vector3.UP*.31
		zoom=.738
	if mode=="top":
		pitch=1.02
		yaw=.48
		zoom=.64
		focus=mid*.73
	elif mode=="face":
		pitch=.05
		yaw=.29
		zoom=2.6
		focus=mid*1.58
	elif mode=="side":
		yaw=PI*.5
		pitch=.082
	update_lens()

func update_lens():
	var dir=Vector3(sin(yaw)*cos(pitch),sin(pitch),cos(yaw)*cos(pitch))
	lens.position=focus+dir*6.
	lens.look_at(focus)
	lens.size=2.*radius/zoom

func rotate_view(vec):
	yaw-=vec.x*.009
	pitch=clampf(pitch+vec.y*.007,-.56,1.43)
	update_lens()

func slide_view(vec):
	focus+=(-lens.basis.x*vec.x+lens.basis.y*vec.y)*lens.size/590.
	focus=focus.clamp(Vector3(-2,-.4,-2),Vector3(2,2.5,2))
	update_lens()

func zoom_by(factor):
	zoom=clampf(zoom*factor,.32,6.)
	update_lens()

func set_lamp(next):
	theme=next
	edge.light_color=Color(["94cce4","ffd190","dfedff"][theme])
	env.ambient_light_energy=[.46,.38,.82][theme]
	edge.light_energy=[1.36,1.38,.96][theme]

func _process(_dt):
	if not skel_mesh:return
	skel_mesh.visible=ghost and not skeletons.is_empty()
	if not skel_mesh.visible:return
	lines.clear_surfaces()
	lines.surface_begin(Mesh.PRIMITIVE_LINES,ink)
	var total=0
	for sk in skeletons:
		for i in sk.get_bone_count():
			var parent=sk.get_bone_parent(i)
			if parent<0:continue
			var p=sk.global_transform*sk.get_bone_global_pose(parent).origin
			var q=sk.global_transform*sk.get_bone_global_pose(i).origin
			lines.surface_set_color(Color("67fed4"))
			lines.surface_add_vertex(p)
			lines.surface_set_color(Color("fdd797"))
			lines.surface_add_vertex(q)
			for axis in [lens.basis.x,lens.basis.y]:
				lines.surface_set_color(Color("ffecc3"))
				lines.surface_add_vertex(q-axis*.009/zoom)
				lines.surface_add_vertex(q+axis*.009/zoom)
			total+=1
			if total>=600:break
		if total>=600:break
	if total==0:
		lines.surface_add_vertex(Vector3.ZERO)
		lines.surface_add_vertex(Vector3.ZERO)
	lines.surface_end()
