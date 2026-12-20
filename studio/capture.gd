extends SceneTree

var frames = 0

func _initialize():
	change_scene_to_file("res://Level.tscn")

func _process(_dt):
	frames+=1
	if frames==3 and OS.get_cmdline_user_args()[1]=="hide" and current_scene and current_scene.get("hud"):
		current_scene.hud.visible=false
	if frames==42:
		take_frame()
	return false

func take_frame():
	await RenderingServer.frame_post_draw
	var f=OS.get_cmdline_user_args()[0]
	var image=root.get_texture().get_image()
	print("MAYAK_FRAME ",image.save_png(f))
	quit()
