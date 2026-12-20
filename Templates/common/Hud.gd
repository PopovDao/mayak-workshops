extends Control

const TEXT = preload("res://art/GolosText.ttf")
const INK = Color("0b1925ed")
const IVORY = Color("fff0d4")
const MINT = Color("84eed2")
const AMBER = Color("ffbf62")
var scene
var d2: bool
var visible_hints = true
var collected: int = 0
var total: int = 0
var pulse = 0.0
var elapsed = 0.0
var start_time = -1.0
var end_time = -1.0
var tip = ""
var capturing = false

func setup(ref) -> void:
	scene = ref
	d2 = scene is Node2D
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	total = scene.marks.size()

func _unhandled_key_input(event) -> void:
	if not event.pressed or event.echo:
		return
	match event.physical_keycode:
		KEY_R:
			scene.reset()
		KEY_F1:
			visible_hints = not visible_hints
		KEY_F12:
			take_picture()
		KEY_ESCAPE:
			get_tree().quit()

func take_picture() -> void:
	if capturing:
		return
	capturing = true
	await RenderingServer.frame_post_draw
	var out = "user://shots"
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(out))
	var path = out+"/"+Time.get_datetime_string_from_system().replace(":","-")+".png"
	if get_viewport().get_texture().get_image().save_png(path) == OK:
		tip = "Saved frame  ·  "+ProjectSettings.globalize_path(out)
		pulse = 3
	capturing = false

func _process(dt: float) -> void:
	elapsed += dt
	if not is_instance_valid(scene):
		return
	if start_time < 0.0 and scene.walking:
		start_time = elapsed
	pulse = maxf(0,pulse-dt)
	queue_redraw()

func hit() -> void:
	collected += 1
	tip = "Spark  %d  /  %d" % [collected,total]
	pulse = 1.1
	if collected == total:
		end_time = elapsed
		tip = "Course complete  ·  R  restart"
		pulse = 4

func clear() -> void:
	collected = 0
	start_time = -1
	end_time = -1
	pulse = 0

func panel(r: Rect2) -> void:
	var s := StyleBoxFlat.new()
	s.bg_color = INK
	s.set_corner_radius_all(11)
	draw_style_box(s,r)

func label(x,y,s,px,col=IVORY,align=HORIZONTAL_ALIGNMENT_LEFT,span=-1) -> void:
	draw_string(TEXT,Vector2(x,y),s,align,span,px,col)

func _draw() -> void:
	if scene == null or not visible_hints:
		return
	var span = minf(size.x*.49,540)
	var title = str(ProjectSettings.get_setting("application/config/name"))
	var width = clampf(TEXT.get_string_size(title,HORIZONTAL_ALIGNMENT_LEFT,-1,21).x+72,196,span)
	panel(Rect2(24,22,width,58))
	draw_colored_polygon(PackedVector2Array([Vector2(44,52),Vector2(50,39),Vector2(56,52),Vector2(50,63)]),AMBER)
	label(70,59,title,21,IVORY,HORIZONTAL_ALIGNMENT_LEFT,width-82)
	if total > 0:
		var ox = size.x-250.0
		panel(Rect2(ox,22,226,58))
		label(ox+18,58,"◆  %02d  /  %02d" % [collected,total],19,AMBER if collected < total else MINT)
		draw_line(Vector2(ox+119,37),Vector2(ox+119,65),Color("49555d"),1)
		var secs = 0.0 if start_time<0 else maxf(0,(elapsed if end_time<0 else end_time)-start_time)
		label(ox+133,58,"%02d:%04.1f" % [floori(secs/60),fmod(secs,60.0)],18)
	var hints = "A D   move      Space   jump      Shift   dash" if d2 else "WASD   move      RMB   look      Space   jump      Shift   dash"
	hints += "      R   reset      F1   HUD"
	var hw = TEXT.get_string_size(hints,HORIZONTAL_ALIGNMENT_LEFT,-1,16).x+42
	panel(Rect2((size.x-hw)/2,size.y-68,hw,44))
	label(0,size.y-40,hints,16,Color("e8e5d7"),HORIZONTAL_ALIGNMENT_CENTER,size.x)
	if pulse > 0:
		var sw = TEXT.get_string_size(tip,HORIZONTAL_ALIGNMENT_LEFT,-1,18).x+44
		panel(Rect2((size.x-sw)/2,86,sw,43))
		label(0,114,tip,18,MINT,HORIZONTAL_ALIGNMENT_CENTER,size.x)
	if scene.cool > 0:
		var left = size.x*.5-48
		draw_rect(Rect2(left,size.y-86,96,4),INK)
		draw_rect(Rect2(left,size.y-86,96*clampf(1-scene.cool/.74,0,1),4),MINT)
