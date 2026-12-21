extends RefCounted
## Optional installed-app diagnostics. All evidence is local and unique. No project edits.
static func finish(ui,report):
	for i in 8:await ui.get_tree().process_frame
	var folder=ui.base.path_join("Cache/CharacterQA")
	if DirAccess.make_dir_recursive_absolute(folder)!=OK:
		ui.get_tree().quit(11)
		return
	var stem=folder.path_join("launch-"+str(OS.get_process_id())+"-"+str(int(Time.get_unix_time_from_system()*1000)))
	var image=ui.get_viewport().get_texture().get_image()
	report.image=image!=null and not image.is_empty() and image.save_png(stem+".png")==OK
	report.passed=report.passed and report.image
	var record=FileAccess.open(stem+".json",FileAccess.WRITE)
	if record:
		record.store_string(JSON.stringify(report,"  "))
		record.close()
	else:report.passed=false
	print("MAYAK CHECK ", JSON.stringify(report))
	ui.get_tree().quit(0 if report.passed else 12)

static func grid(ui):
	var until=Time.get_ticks_msec()+45000
	while ui.job and Time.get_ticks_msec()<until:await ui.get_tree().process_frame
	if not ui.job and not ui.last_error:
		ui.send({"action":"inspect","name":"Atrium"})
		while ui.job and Time.get_ticks_msec()<until:await ui.get_tree().process_frame
	if ui.page=="edit" and not ui.job and not ui.last_error:
		ui.request_grid()
		while ui.job and Time.get_ticks_msec()<until:await ui.get_tree().process_frame
	var result=ui.grid_result
	var passed=not ui.job and result and result.counts.clear>0 and ui.operations().is_empty()
	await finish(ui,{"passed":passed,"view":"grid","counts":result.get("counts",{}),"backend":result.get("backend",""),"error":ui.last_error})

static func character(ui):
	var until=Time.get_ticks_msec()+45000
	while ui.task and Time.get_ticks_msec()<until:await ui.get_tree().process_frame
	var stage=ui.stage
	var passed=not ui.task and not ui.warning and ui.path and is_instance_valid(stage.actor) and stage.skeletons and stage.clip_names
	var details={"passed":passed,"view":"character","model":ui.path.get_file(),"skeletons":stage.skeletons.size(),"clips":stage.clip_names.size(),"backend":ui.backend,"message":ui.message,"load_ms":stage.render_ms}
	if passed and "--takes-proof" in OS.get_cmdline_user_args():
		details.imports=[]
		for take in ["Warden-ember.glb","Warden-Motion.glb"]:
			var records=ui.items.filter(func(r):return r.path.get_file()==take)
			if records.size()!=1:
				details.passed=false
				break
			ui.open_file(records[0].path)
			while ui.task and Time.get_ticks_msec()<until:await ui.get_tree().process_frame
			if ui.path!=records[0].path or ui.warning:
				details.passed=false
				break
			details.imports.append({"file":take,"shared":stage.reused_look,"ms":stage.render_ms})
		if details.passed:
			stage.seek_to(.46*stage.duration())
			ui.trigger("compare")
			details.switched=stage.used_cache and not stage.running and ui.path.get_file()=="Warden-ember.glb"
			details.passed=details.switched and not details.imports[0].shared
	await finish(ui,details)
