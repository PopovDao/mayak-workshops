extends GLTFDocumentExtension
## A bounded cache for repeated GLB imports of different takes with the same materials.
## Only the currently visible and parked actors own material sets. No texture files are written.
const KEY="mayak_look"
const LIMIT=64*1024*1024
const MIN_EMBEDDED=1024*1024

static func appearance(j:Dictionary,bin:PackedByteArray)->Dictionary:
	if bin.size()<MIN_EMBEDDED or bin.size()>LIMIT:return {}
	if not (j.has("images") and j.has("materials") and j.has("textures")):return {}
	for extension in j.get("extensionsUsed",[]):
		if extension not in ["KHR_materials_emissive_strength","KHR_texture_transform","KHR_materials_unlit"]:return {}
	if j.has("extensions") or j.has("extensionsRequired"):return {}
	var meta=[j.materials,j.textures,j.get("samplers",[]),j.get("extensionsUsed",[])]
	var total=0
	var views=[]
	for im in j.images:
		if not (im is Dictionary and im.has("bufferView")):return {}
		var index=int(im.bufferView)
		if index<0 or index>=j.bufferViews.size() or im.has("extensions") or im.has("uri"):return {}
		var v=j.bufferViews[index]
		var lo=int(v.get("byteOffset",0))
		var n=int(v.get("byteLength",0))
		if v.get("buffer",0)!=0 or lo<0 or n<1 or lo>bin.size()-n or v.has("extensions"):return {}
		total+=n
		if total>LIMIT:return {}
		views.append(Vector2i(lo,n))
		var descriptor=im.duplicate()
		descriptor.erase("bufferView")
		meta.append([descriptor,n])
	if total<MIN_EMBEDDED:return {}
	# Vertex colors and UV choices can affect how an importer constructs a material.
	var layout=[]
	for m in j.meshes:
		var surfaces=[]
		for p in m.primitives:
			if p.has("extensions") or not p.has("material"):return {}
			var mat=int(p.material)
			if mat<0 or mat>=j.materials.size():return {}
			var attrs=p.attributes.keys()
			attrs.sort()
			surfaces.append([mat,p.get("mode",4),attrs])
		layout.append(surfaces)
	meta.append(layout)
	# Byte-for-byte comparison avoids hash collisions and repeated decoding.
	var parts=[]
	for v in views:parts.append(bin.slice(v.x,v.x+v.y))
	return {"schema":var_to_bytes(meta),"data":parts}

func _import_preflight(state:GLTFState,_extensions:PackedStringArray)->Error:
	var plan=state.get_additional_data(KEY)
	if not plan is Dictionary:return OK
	var j=state.json
	var look=appearance(j,state.get_glb_data())
	if look.is_empty():return OK
	plan.look=look
	for prev in plan.sets:
		if prev.look.schema!=look.schema:continue
		if prev.look.data!=look.data:continue
		plan.matching=prev
		break
	if not plan.matching:return OK
	plan.look=plan.matching.look
	# Only mutate this instance's runtime JSON. The file, mesh data, skin and all clips stay intact.
	j.erase("images")
	j.erase("textures")
	j.erase("samplers")
	for i in j.materials.size():j.materials[i]={"name":j.materials[i].get("name","")}
	state.json=j
	plan.hit=true
	return OK

static func surfaces_for(state:GLTFState)->Array:
	var slots=[]
	for gm in state.get_meshes():
		if not gm or not gm.mesh:return []
		var set_for_mesh=[]
		for s in gm.mesh.get_surface_count():
			var mat=gm.mesh.get_surface_material(s)
			if not is_instance_valid(mat):return []
			set_for_mesh.append(mat)
		slots.append(set_for_mesh)
	return slots

static func bind_set(state:GLTFState,slots:Array)->bool:
	var list=state.get_meshes()
	if list.size()!=slots.size():return false
	for idx in slots.size():
		if not list[idx] or not list[idx].mesh or list[idx].mesh.get_surface_count()!=slots[idx].size():return false
		for mat in slots[idx]:
			if not is_instance_valid(mat):return false
	for idx in slots.size():
		for s in slots[idx].size():list[idx].mesh.set_surface_material(s,slots[idx][s])
	return true

static func read_scene(file:String,active:Dictionary,parked:Dictionary,enabled:bool)->Dictionary:
	var doc=GLTFDocument.new()
	var state=GLTFState.new()
	var plan={"look":{},"sets":[],"hit":false,"matching":{}}
	for group in [active,parked]:
		if not group.is_empty():plan.sets.append(group)
	var err=OK
	if enabled:
		state.set_additional_data(KEY,plan)
		var ext=load("res://CharacterMaterials.gd").new()
		GLTFDocument.register_gltf_document_extension(ext,true)
		err=doc.append_from_file(file,state)
		GLTFDocument.unregister_gltf_document_extension(ext)
	else:
		err=doc.append_from_file(file,state)
	var group={}
	if plan.hit:
		if err!=OK or not bind_set(state,plan.matching.slots):
			return read_scene(file,{}, {},false)
		group=plan.matching
	elif err==OK and not plan.look.is_empty():
		var slots=surfaces_for(state)
		if slots:group={"look":plan.look,"slots":slots}
	if err!=OK:return {"error":"Godot could not load the GLB · "+error_string(err)}
	var body=doc.generate_scene(state)
	if not body and plan.hit:return read_scene(file,{},{},false)
	return {"error":"" if body else "No 3D scene to preview","scene":body,"group":group,"reused":plan.hit}
