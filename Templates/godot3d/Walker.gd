extends Node3D
# A small articulated reference rig. Front is negative Z.
var hips: Node3D
var left: Node3D
var right: Node3D
var shoulder_l: Node3D
var shoulder_r: Node3D
var scarf: Node3D
var gait = 0.0
var elapsed = 0.0
var weight = 0.0
var paint = {}

func pivot(parent,xyz):
	var n=Node3D.new()
	parent.add_child(n)
	n.position=xyz
	return n

func part(parent,xyz,whd,tone,roundness=0):
	var m = MeshInstance3D.new()
	match roundness:
		1:
			var form = SphereMesh.new()
			form.radial_segments = 16
			form.rings = 8
			m.mesh = form
			m.scale = whd
		2:
			var form = CylinderMesh.new()
			form.height = 1.
			form.rings=1
			form.radial_segments=14
			m.mesh=form
			m.scale=whd
		_:
			var form=BoxMesh.new()
			form.size=whd
			m.mesh=form
	parent.add_child(m)
	m.position=xyz
	m.material_override=paint[tone]
	return m

func setup(height,color):
	scale=Vector3.ONE*height/1.74
	var colors=[Color("1c2d40"),Color("332939"),Color("feb258"),color,Color("d54221"),Color("8effe6"),Color("775249")]
	for j in colors.size():
		var mat=StandardMaterial3D.new()
		mat.albedo_color=colors[j]
		mat.roughness=.59
		if j==5:
			mat.emission_enabled=true
			mat.emission=colors[j]
			mat.emission_energy_multiplier=1.9
		paint[j]=mat
	hips=pivot(self,Vector3(0,.68,0))
	for s in [-1,1]:
		var leg=pivot(hips,Vector3(s*.125,0,0))
		if s<0:left=leg
		else:right=leg
		part(leg,Vector3(0,-.24,0),Vector3(.195,.54,.21),0,2)
		part(leg,Vector3(0,-.445,0),Vector3(.23,.18,.24),6,2)
		part(leg,Vector3(0,-.586,-.043),Vector3(.234,.17,.34),1)
		part(leg,Vector3(0,-.445,-.018),Vector3(.238,.05,.25),2,2)
		var arm=pivot(hips,Vector3(s*.3,.4,0))
		if s<0:shoulder_l=arm
		else:shoulder_r=arm
		arm.rotation.z=.12*s
		part(arm,Vector3.ZERO,Vector3(.21,.24,.28),2,1)
		part(arm,Vector3(0,-.23,0),Vector3(.154,.42,.176),0,2)
		part(arm,Vector3(0,-.28,0),Vector3(.189,.15,.2),3,2)
		part(arm,Vector3(0,-.437,-.024),Vector3(.2,.24,.243),6,1)
	part(hips,Vector3(0,.24,0),Vector3(.57,.61,.4),3,1)
	part(hips,Vector3(0,.041,0),Vector3(.52,.132,.414),6,2)
	part(hips,Vector3(0,.041,-.21),Vector3(.183,.104,.06),2)
	part(hips,Vector3(0,.315,.183),Vector3(.42,.45,.19),0)
	part(hips,Vector3(0,.309,.29),Vector3(.208,.206,.066),2).rotation.z=.785
	part(hips,Vector3(0,.304,.331),Vector3(.108,.108,.028),5).rotation.z=.785
	part(hips,Vector3(0,.511,0),Vector3(.61,.142,.52),4,2)
	scarf=pivot(hips,Vector3(-.184,.54,.184))
	part(scarf,Vector3(-.06,-.28,.14),Vector3(.17,.645,.052),4).rotation.x=-.47
	part(hips,Vector3(0,.79,0),Vector3(.644,.61,.61),2,1)
	part(hips,Vector3(0,.77,-.043),Vector3(.657,.31,.6),0,2)
	part(hips,Vector3(0,.79,-.307),Vector3(.32,.063,.095),5,1)
	for s in [-1,1]:
		part(hips,Vector3(s*.299,.788,0),Vector3(.133,.258,.255),6,1)
		part(hips,Vector3(s*.353,.788,0),Vector3(.068,.148,.15),3,1)
	part(hips,Vector3(0,.772,.269),Vector3(.21,.062,.05),5)

func pose(dt,s,ground,fast):
	elapsed+=dt
	gait+=clampf(s,0,8)*2.63*dt
	weight=lerpf(weight,clampf(s*.19,0,1),minf(1,dt*11.))
	var swing=sin(gait)*weight
	left.rotation.x=swing*.845 if ground else .76
	right.rotation.x=-swing*.845 if ground else -.51
	shoulder_l.rotation.x=-swing*.726 if ground else -.62
	shoulder_r.rotation.x=swing*.726 if ground else 1.2
	hips.position.y=.68+.052*weight*absf(cos(gait))+.012*sin(elapsed*3.5)
	hips.rotation.x=-.48 if fast else -.115*weight
	hips.rotation.y=.165*swing
	scarf.rotation.x=-.12-.85*weight+.12*sin(elapsed*5)
