extends SceneTree
# Disposable-project UI verification. Run with --script ... -- <output folder> <name>.
var app
var dir
var name_tag
var checks=[]
var images=[]
func _initialize():
    go.call_deferred()
func step(ok,tag):
    if not ok:
        printerr("MAYAK FAIL ",tag," ",app.get("message") if app else "")
        quit(47)
    else:
        checks.append(tag)
func pause(n=3):
    for i in n: await process_frame
func snap(tag):
    await pause(3)
    await RenderingServer.frame_post_draw
    var path=dir+"/"+name_tag+"-"+tag+".png"
    var err=root.get_texture().get_image().save_png(path)
    step(err==OK,tag+" screenshot")
    images.append(tag)
func wait_job():
    var until=Time.get_ticks_msec()+60000
    await pause(3)
    while app.get("task") and Time.get_ticks_msec()<until:await process_frame
    step(not app.task,"job returned")
    await pause(4)
func wait_scene(what):
    var until=Time.get_ticks_msec()+15000
    while (not current_scene or current_scene.name!=what) and Time.get_ticks_msec()<until:await process_frame
    app=current_scene
    step(app and app.name==what,"scene "+what)
    await pause(6)
func mouse_event(v,pressed):
    var m=InputEventMouseButton.new()
    m.position=v
    m.button_index=MOUSE_BUTTON_LEFT
    m.pressed=pressed
    app._gui_input(m)
func tap(key):
    await pause(2)
    for z in app.zones:
        if z[0]==key:
            var v=z[1].get_center()
            mouse_event(v,true)
            mouse_event(v,false)
            await pause(2)
            return
    step(false,"visible control "+key)
func go():
    var args=OS.get_cmdline_user_args()
    dir=args[0]
    name_tag=args[1]
    change_scene_to_file("res://Dashboard.tscn")
    if not "--characters" in args:
        await wait_scene("Main")
        while app.job:await process_frame
        await snap("hub")
        await tap("tab:characters")
    await wait_scene("Characters")
    await wait_job()
    step(app.title=="Warden","built-in asset label")
    step(app.stage.clip_names.size()==12 and app.stage.player and app.stage.skeletons.size()==1,"animated model")
    step(app.stage.skeletons[0].get_bone_count()==52,"bone count")
    await snap("home")
    print("MAYAK initial ",app.stage.render_ms," ",app.t_ms)
    await tap("play")
    step(not app.stage.running,"pause")
    await tap("timeline")
    step(abs(app.stage.position_sec()-.5*app.stage.duration())<.04,"scrub")
    await tap("speed")
    step(app.stage.player.speed_scale==1.5,"speed")
    await tap("clip:3")
    step(app.stage.clip=="Mayak_Cast","select clip")
    await tap("camera:top")
    step(app.view_tab=="top","game view")
    await snap("top")
    await tap("camera:face")
    await tap("bone")
    step(app.stage.ghost,"rig")
    await snap("skeleton")
    await tap("bone")
    await tap("camera:body")
    await tap("engines")
    await snap("package")
    await tap("dismiss")
    await tap("launch:humanoit")
    step(app.modal=="humanoit","permission shown before companion")
    await snap("humanoit")
    await tap("dismiss")
    await tap("create")
    await tap("palette:1")
    await snap("look")
    if "read-only" in args:
        await tap("dismiss")
    else:
        await tap("make:look")
        await wait_job()
        step("ember" in app.path and app.stage.clip_names.size()==12,"additive palette")
        await snap("ember")
    await tap("model:1")
    await wait_job()
    step(app.stage.clip_names.is_empty(),"bind only")
    await tap("export")
    await tap("target:godot")
    await tap("all")
    step(app.chosen_moves.size()==12 and app.target=="godot","choose all")
    await snap("export")
    if not "read-only" in args:
        await tap("submit")
        await wait_job()
        step(app.stage.clip_names.size()==12 and app.tech.profile=="godot","derived GLB")
        if app.caps.khronos:
            await tap("validate")
            await wait_job()
            step(app.modal=="report" and app.validation.errors==0 and app.validation.warnings==0,"Khronos")
            await snap("report")
            await tap("dismiss")
    else:await tap("dismiss")
    for j in [0,2]:
        app.model_start=0
        app.queue_redraw()
        await pause()
        await tap("model:"+str(j))
        await wait_job()
        step(app.path==app.items[j].path,"file "+str(j))
        await snap("sample"+str(j))
    app.stage.seek_to(.46 * app.stage.duration())
    await tap("compare")
    step(app.stage.used_cache and not app.stage.running and app.path==app.items[0].path,"cached comparison")
    await tap("compare")
    step(app.stage.used_cache and app.path==app.items[2].path,"cached return")
    app.open_file(dir+"/Missing.glb")
    await wait_job()
    step(app.warning and app.stage.clip_names.size()==12,"missing-file recovery")
    await tap("back")
    await wait_scene("Main")
    while app.job:await process_frame
    var f=FileAccess.open(dir+"/"+name_tag+"-result.json",FileAccess.WRITE)
    f.store_string(JSON.stringify({"checks":checks,"images":images,"ok":true},"\t"))
    f.close()
    print("MAYAK PASS ",checks.size()," ",images.size())
    quit(0)
