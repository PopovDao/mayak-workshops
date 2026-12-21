extends SceneTree
func _initialize():
    probe.call_deferred()

func fail(text):
    printerr("MAYAK ",text)
    quit(16)

func probe():
    var args=OS.get_cmdline_user_args()
    var doc=GLTFDocument.new()
    var state=GLTFState.new()
    var e=doc.append_from_file(args[0],state)
    if e!=OK:
        fail("Load error")
        return
    var actor=doc.generate_scene(state)
    root.add_child(actor)
    var skeletons=actor.find_children("*","Skeleton3D",true,false)
    var players=actor.find_children("*","AnimationPlayer",true,false)
    var meshes=actor.find_children("*","MeshInstance3D",true,false)
    if skeletons.size()!=1 or players.size()!=1 or meshes.is_empty():
        fail("Expected skinned actor")
        return
    var sk=skeletons[0]
    var player=players[0]
    var profile=SkeletonProfileHumanoid.new()
    var missing=[]
    for i in profile.bone_size:
        if profile.is_required(i) and sk.find_bone(profile.get_bone_name(i))<0:missing.append(profile.get_bone_name(i))
    var report={"godot":Engine.get_version_info().string,"joints":sk.get_bone_count(),"missing_required":missing,"frames":{},"meshes":meshes.size(),"materials":meshes[0].mesh.get_surface_count(),"height":meshes[0].get_aabb().size.y}
    var foot=sk.find_bone("LeftFoot")
    var hand=sk.find_bone("RightHand")
    if foot<0 or hand<0:
        fail("Missing labels")
        return
    player.callback_mode_process=AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
    for key in player.get_animation_list():
        player.play(key)
        player.seek(0,true)
        player.advance(0)
        var f=sk.get_bone_global_pose(foot).origin
        var h=sk.get_bone_global_pose(hand).origin
        var dur=player.current_animation_length
        var steps=maxi(2,roundi(dur*30))
        var vf=0.
        var vh=0.
        for ix in range(1,steps+1):
            player.seek(dur*ix/steps,true)
            player.advance(0)
            var toe=sk.get_bone_global_pose(foot).origin
            var wrist=sk.get_bone_global_pose(hand).origin
            if not toe.is_finite() or not wrist.is_finite():
                fail("Invalid joint")
                return
            vf=maxf(vf,f.distance_to(toe))
            vh=maxf(vh,h.distance_to(wrist))
        report.frames[key]={"duration":dur,"foot_m":vf,"hand_m":vh,"samples":steps+1}
    report["passed"]=report.joints==52 and missing.is_empty() and report.frames.size()==12 and report.frames.has("Mayak_Walk") and report.frames["Mayak_Walk"].foot_m>.05 and report.frames["Mayak_Walk"].hand_m>.02 and report.materials==9
    var writer=FileAccess.open(args[1],FileAccess.WRITE)
    writer.store_string(JSON.stringify(report,"\t"))
    writer.close()
    print("MAYAK ",report.joints," ",report.frames.size()," ",report.frames.get("Mayak_Walk")," ",report.passed)
    actor.free()
    quit(0 if report.passed else 2)
