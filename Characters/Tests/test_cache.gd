extends SceneTree
# Memory-only negative checks on the cache key. No changed GLB is saved or rendered.
const Cache=preload("res://CharacterMaterials.gd")
var count=0
var failures=[]
func require(ok,label):
	count+=1
	if not ok:failures.append(label)
func same(a,b):
	return a and b and a.schema==b.schema and a.data==b.data
func _initialize():
	var bytes=PackedByteArray()
	bytes.resize(1024*1024+52)
	var j={"materials":[{"name":"A","doubleSided":false}],"textures":[{"source":0}],"images":[{"name":"T","bufferView":0}],"bufferViews":[{"byteOffset":8,"byteLength":1024*1024}],"meshes":[{"primitives":[{"attributes":{"POSITION":2,"NORMAL":3},"material":0}]}]}
	var original=Cache.appearance(j,bytes)
	require(same(original,Cache.appearance(j,bytes)),"reuse unaltered")
	bytes[0]=123
	require(same(original,Cache.appearance(j,bytes)),"unrelated bytes")
	bytes[8]=43
	require(not same(original,Cache.appearance(j,bytes)),"first pixel data byte")
	bytes[8]=0
	bytes[1024*1024+7]=94
	require(not same(original,Cache.appearance(j,bytes)),"last byte")
	bytes[1024*1024+7]=0
	var x=j.duplicate(true)
	x.materials[0].doubleSided=true
	require(not same(original,Cache.appearance(x,bytes)),"different culling")
	x=j.duplicate(true)
	x.meshes[0].primitives[0].attributes.COLOR_0=6
	require(not same(original,Cache.appearance(x,bytes)),"different vertex colors")
	x=j.duplicate(true)
	x.images[0].uri="external.png"
	require(not Cache.appearance(x,bytes),"no external files")
	x=j.duplicate(true)
	x.extensionsUsed=["KHR_animation_pointer"]
	require(not Cache.appearance(x,bytes),"animated materials")
	x=j.duplicate(true)
	x.bufferViews[0].byteOffset=54
	require(not Cache.appearance(x,bytes),"out of bounds")
	x=j.duplicate(true)
	x.samplers=[{"magFilter":9728}]
	require(not same(original,Cache.appearance(x,bytes)),"sampler change")
	print("MAYAK MATERIAL TEST ",count," problems ",failures)
	quit(17 if failures else 0)
