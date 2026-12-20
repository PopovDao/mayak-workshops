extends Node
var voices = []
var next = 0
var samples = {}

func _ready():
	for j in 6:
		var voice = AudioStreamPlayer.new()
		add_child(voice)
		voices.append(voice)
	for key in ["jump","land","dash"]:
		samples[key] = sound(key,0)
	for j in 5:
		samples["gem"+str(j)] = sound("gem",j)

func sound(tag,step):
	var stream = AudioStreamWAV.new()
	var rate = 24000
	var span = .58 if tag=="gem" else .21
	var buff = PackedByteArray()
	var n = int(span*rate)
	buff.resize(n*2)
	var rng = RandomNumberGenerator.new()
	rng.seed = 11
	var noise = 0.0
	for i in n:
		var t = float(i)/rate
		var a = clampf(1-t/span,0,1)
		var v = 0.0
		noise = .84*noise+rng.randf_range(-.16,.16)
		match tag:
			"gem":
				var f = [523.25,659.25,783.99,987.77,1046.50][step]
				v = (sin(t*f*TAU)+sin(t*f*2.004*TAU)*.43+sin(t*f*3.0*TAU)*.16)*a*a*.29
			"jump":v = sin(TAU*(143*t+675*t*t))*a*a*.19+noise*a*.2
			"land":v = (noise+.3*sin(TAU*(104*t-t*t*152)))*a*a*a*.74
			"dash":v = noise*a*minf(t*38,1)*.88
		buff.encode_s16(i*2,int(clampf(v*minf(t*470,1),-1,1)*27000))
	stream.data = buff
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = rate
	return stream

func play_note(tag,idx=0):
	var v = voices[next]
	next = (next+1)%voices.size()
	v.stream = samples[tag+str(idx%5) if tag=="gem" else tag]
	v.play()
