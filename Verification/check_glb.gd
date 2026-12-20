extends SceneTree

func _initialize():
	var args=OS.get_cmdline_user_args()
	var path=args[0]
	var input=JSON.parse_string(FileAccess.get_file_as_string(path+"/request.json"))
	var doc=GLTFDocument.new()
	var state=GLTFState.new()
	var err=doc.append_from_file(path+"/Layout.glb",state)
	if err!=OK:
		push_error("GLB read error "+str(err))
		quit(1)
		return
	var level=doc.generate_scene(state)
	root.add_child(level)
	await process_frame
	var nodes={}
	var maxima=Vector2.ZERO
	var invalid=[]
	for n in level.find_children("*","MeshInstance3D",true,false):
		nodes[str(n.name)]=n
	for item in input.scene.items:
		if item.kind=="spawn":continue
		var key="SM_"+item.id
		if not nodes.has(key):
			invalid.append(key+" missing")
			continue
		var n=nodes[key]
		var size=Vector3(item.size[0],item.size[1],item.size[2])
		var pos=Vector3(item.position[0],item.position[1],-item.position[2])
		var angle=deg_to_rad(item.yaw)
		var ext=Vector3(abs(cos(angle))*size.x+abs(sin(angle))*size.z,size.y,abs(cos(angle))*size.z+abs(sin(angle))*size.x)
		if item.kind in ["lamp","pillar","mark"] and is_equal_approx(size.x,size.z):ext=size
		var bounds=n.global_transform*n.get_aabb()
		var d=bounds.get_center().distance_to(pos)
		var s=bounds.size.distance_to(ext)
		maxima.x=maxf(maxima.x,d)
		maxima.y=maxf(maxima.y,s)
		if d>.001 or s>.001 or n.mesh.get_surface_count()==0 or n.mesh.surface_get_material(0)==null:
			invalid.append([key,d,s])
	var outcome={"engine":Engine.get_version_info().string,"checked":nodes.size(),"expected":input.scene.items.size()-1,"max_center_m":maxima.x,"max_size_m":maxima.y,"errors":invalid,"result":invalid.is_empty() and nodes.size()==input.scene.items.size()-1}
	print("MAYAK_GLBCHECK ",JSON.stringify(outcome).left(430))
	var f=FileAccess.open(args[1],FileAccess.WRITE)
	f.store_string(JSON.stringify(outcome,"\t"))
	f.close()
	level.queue_free()
	quit(0 if outcome.result else 1)
