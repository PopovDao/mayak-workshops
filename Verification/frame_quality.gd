extends SceneTree

# Inspect the real player PNG. A sky gradient may have high total variance.
# Horizontal differences help distinguish visible objects from a bare horizon.
func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1:
		quit(2)
		return
	var frame := Image.new()
	if frame.load(args[0]) != OK or frame.get_size() != Vector2i(1280, 720):
		quit(3)
		return
	var edges := 0
	for y in range(0, 720, 2):
		for x in range(2, 1280, 2):
			var delta := frame.get_pixel(x, y) - frame.get_pixel(x - 2, y)
			if maxf(absf(delta.r), maxf(absf(delta.g), absf(delta.b))) > 0.075:
				edges += 1
	print("MAYAK_FRAME_CHECK ", JSON.stringify({"width":1280, "height":720,
			"edges":edges, "detail_detected":edges >= 120}))
	quit()
