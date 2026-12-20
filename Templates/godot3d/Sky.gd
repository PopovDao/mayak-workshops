extends Node3D

func material(color: Color, energy=0.0, metal=0.0):
	var m = StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = .78 if metal==0 else .39
	m.metallic = metal
	if energy>0:
		m.emission_enabled = true
		m.emission = color
		m.emission_energy_multiplier = energy
	return m

func shape(geo,loc,mat):
	var s = MeshInstance3D.new()
	s.mesh = geo
	s.material_override = mat
	s.position = loc
	add_child(s)
	return s

func block(loc,dims,mat):
	var geo = BoxMesh.new()
	geo.size=dims
	return shape(geo,loc,mat)

func peak(loc,r,h,mat,n):
	var g = CylinderMesh.new()
	g.top_radius = r*.22
	g.bottom_radius = r
	g.height = h
	g.rings = 1
	g.radial_segments = n
	return shape(g,loc,mat)

func setup(theme,scenery):
	var night = theme=="night"
	var dusk = theme=="dusk"
	var env = Environment.new()
	var sky = Sky.new()
	var mat = ProceduralSkyMaterial.new()
	mat.sky_top_color = Color("111931") if night else (Color("494c85") if dusk else Color("186995"))
	mat.sky_horizon_color = Color("477291") if night else (Color("ff907b") if dusk else Color("eab497"))
	mat.ground_horizon_color = mat.sky_horizon_color
	mat.ground_bottom_color = Color("54457b") if dusk else Color("2c6273")
	mat.sky_curve = .115
	mat.sun_angle_max = 15
	mat.sun_curve = .08
	sky.sky_material = mat
	env.sky=sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("a8c9ef") if not dusk else Color("bea8e2")
	env.ambient_light_energy = .51 if not night else .25
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = .88
	env.ssao_enabled = true
	env.ssao_radius = 1.7
	env.ssao_intensity = 2.7
	env.ssao_light_affect = .7
	env.glow_enabled = true
	env.glow_bloom = .018
	env.glow_intensity = .64
	env.glow_strength = .66
	env.glow_hdr_threshold = 1.28
	env.fog_enabled = scenery
	env.fog_light_color = Color("47719c") if night else (Color("e99a96") if dusk else Color("ffdbb3"))
	env.fog_density = .0032 if not night else .012
	env.fog_sun_scatter = .068
	env.fog_sky_affect = .08
	var world = WorldEnvironment.new()
	world.environment = env
	add_child(world)
	var sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-32,125,0)
	sun.light_color = Color("ffdfa5") if not night else Color("99caff")
	sun.light_energy = .36 if night else (1.23 if dusk else 1.37)
	sun.shadow_enabled = true
	sun.light_angular_distance = 1.4
	sun.directional_shadow_max_distance = 68
	sun.shadow_normal_bias = 1.1
	add_child(sun)
	if not scenery:return
	var rng = RandomNumberGenerator.new()
	rng.seed = 31
	var far_colors = [Color("464d64"),Color("585168"),Color("5a6475"),Color("736472")]
	var sky_mat = material(Color("ffc97e") if not night else Color("cfe6ff"),2.64)
	var disk = SphereMesh.new()
	disk.radius = 4.65
	disk.height = 9.3
	var orb = shape(disk,Vector3(14,10,-65),sky_mat)
	orb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for i in 68:
		var angle = rng.randf_range(0.,TAU)
		var radius = rng.randf_range(36,85)
		var h = rng.randf_range(13.,36.)
		var x = sin(angle)*radius
		var z = cos(angle)*radius
		if z<0 and abs(x)<13: h *= .55
		var a = Vector3(x,h*.5-19,z)
		var peak_mesh = peak(a,rng.randf_range(5.,21.),h,material(far_colors[rng.randi_range(0,3)]),rng.randi_range(4,9))
		peak_mesh.rotation.y=angle
		peak_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var lower = material(Color("29667a"))
	block(Vector3(0,-7,0),Vector3(196,.46,196),lower)
	var rock = material(Color("9d6554"))
	var sandstone = material(Color("bc815d"))
	var iron = material(Color("2f454c"))
	var gold = material(Color("d39d53"),.15,.12)
	for i in [-1.,1.]:
		for j in 9:
			var z = j*5-25
			var a = Vector3(i*rng.randf_range(15,23),0,z)
			var h = rng.randf_range(1,10)
			var r = rng.randf_range(1.6,5)
			peak(a+Vector3.UP*(h*.5-5),r,h,rock,5)
			if j%3==0:
				block(a+Vector3.UP*(h-2),Vector3(2,5.4,2),iron)
				block(a+Vector3.UP*(h+.92),Vector3(2.3,.42,2.3),gold)
				peak(a+Vector3.UP*(h+2.15),1.26,2.,sandstone,4)
	# Small groups of drifting dust beyond the playable plane.
	var p = GPUParticles3D.new()
	var mode = ParticleProcessMaterial.new()
	mode.emission_shape=ParticleProcessMaterial.EMISSION_SHAPE_BOX
	mode.emission_box_extents = Vector3(10,3.8,11)
	mode.gravity = Vector3(0,.012,0)
	mode.initial_velocity_min = .21
	mode.initial_velocity_max = .65
	mode.direction = Vector3(.53,.6,.18)
	mode.spread = 65
	mode.scale_min = .28
	mode.scale_max = 1.
	p.process_material=mode
	p.amount=174
	p.lifetime=8
	p.preprocess=4
	p.position = Vector3(0,3,-1)
	p.visibility_aabb=AABB(Vector3(-16,-8,-16),Vector3(32,20,32))
	var spark = BoxMesh.new()
	spark.size = Vector3(.022,.038,.023)
	spark.material=material(Color("ffd280"),2.8)
	p.draw_pass_1=spark
	add_child(p)

func flag(loc,side):
	var pole_mat = material(Color("625047"))
	block(loc+Vector3.UP*1.4,Vector3(.057,3,.057),pole_mat)
	var cloth = PlaneMesh.new()
	cloth.orientation=PlaneMesh.FACE_Z
	cloth.size = Vector2(.96,2.62)
	cloth.subdivide_width=7
	cloth.subdivide_depth=20
	var shader = Shader.new()
	shader.code = """shader_type spatial;
render_mode cull_disabled;
void vertex(){
	VERTEX.z+=UV.y*(sin(TIME*2.+UV.y*6.+UV.x*2.)*.16+cos(TIME*3.+UV.y*9.)*.05);
	VERTEX.x+=UV.y*UV.y*(.13+sin(TIME*2.+UV.y*3.)*.07);
}
void fragment(){
	if(UV.y>.88+abs(UV.x-.5)*.24){discard;}
	float k=step(abs(UV.x-.5),.45)-step(abs(UV.x-.5),.42);
	float d=abs(UV.x-.5)+abs(UV.y-.36)*2.8;
	k+=step(.2,d)-step(.26,d);
	k+=step(d,.12);
	ALBEDO=mix(vec3(.41,.034,.018),vec3(.94,.51,.098),k);
	ROUGHNESS=.93;
}"""
	var sm = ShaderMaterial.new()
	sm.shader=shader
	var pos = loc+Vector3(side*.45,1.48,0)
	shape(cloth,pos,sm)
	block(loc+Vector3(side*.46,2.83,0),Vector3(1.08,.055,.055),pole_mat)
