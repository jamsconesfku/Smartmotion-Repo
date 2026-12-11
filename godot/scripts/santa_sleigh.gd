class_name SantaSleigh
extends Node3D
## Santa's sleigh (v1.28.0), built in code: a red sleigh with gold trim and curled runners, Santa in the seat
## holding the reins, a sack of presents behind him, and a team of eight reindeer in four pairs with Rudolph
## (glowing red nose) out in front. The reindeer gallop through the air; the faster you go, the faster they run.
## Frame: forward -Z, up +Y. The origin is the sleigh's floor, in the middle. The whole team is about 17 m long.
## In the cockpit view (and VR) you are Santa: his head and hat are hidden and you look out over the team.

const EYE := Vector3(0, 1.22, 0.28)           # Santa's eyes, in the seat
const RUNNER_Y := -0.58                       # the bottom of the runners (what touches the snow)
const PAIRS := [-4.3, -6.6, -8.9, -11.2]      # z of each pair of reindeer
const RUDOLPH_Z := -13.6
const DEER_X := 0.72

var deer: Array = []           # [node, legs[4], phase, base y]
var head_parts: Array = []     # hidden in the first-person view
var reins_l: MeshInstance3D
var reins_r: MeshInstance3D
var hands: Array = []          # Santa's mittens [left, right]
var nose_light: OmniLight3D
var lamp_lights: Array = []
var sack_presents: Array = []
var t := 0.0
var gallop := 0.0
var first_person := false

const RED := Color("#b3121b")
const DARK_RED := Color("#7d0c12")
const GOLD := Color("#d9a43a")
const FUR := Color("#f4f1ea")
const SKIN := Color("#e9b69a")
const DEER_BROWN := Color("#5a3820")
const DEER_LIGHT := Color("#b48a62")


func _init() -> void:
	_sleigh()
	_santa()
	_sack()
	for i in PAIRS.size():
		for s in [-1.0, 1.0]:
			_reindeer(Vector3(s * DEER_X, 0.0, PAIRS[i]), float(i) * 0.9 + (0.45 if s > 0.0 else 0.0), false)
	_reindeer(Vector3(0, 0.0, RUDOLPH_Z), 3.3, true)
	_harness()


# ---------------------------------------------------------------- materials
static func _m(c: Color, rough := 0.55, metal := 0.0) -> StandardMaterial3D:
	return GameMode.mat(c, rough, metal)


static func _paint(c: Color) -> StandardMaterial3D:
	var m := GameMode.mat(c, 0.28, 0.0)
	m.clearcoat_enabled = true
	m.clearcoat = 0.6
	m.clearcoat_roughness = 0.15
	return m


static func _glow(c: Color, e := 3.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.emission_enabled = true
	m.emission = c
	m.emission_energy_multiplier = e
	return m


# ---------------------------------------------------------------- the sleigh
func _sleigh() -> void:
	var red := _paint(RED)
	var gold := _m(GOLD, 0.3, 0.9)
	var wood := _m(Color("#5a3820"), 0.7)
	var seat := _m(Color("#2a5a2e"), 0.85)   # green velvet
	# side panels: a high curl at the front, low in the middle, the seat back raised (top edge: forward, height)
	var top := [[1.78, 0.42], [1.74, 0.72], [1.62, 0.98], [1.38, 1.08], [1.08, 0.96], [0.78, 0.72], [0.25, 0.6], [-0.45, 0.62],
		[-0.92, 0.78], [-1.28, 1.04], [-1.5, 1.16], [-1.64, 1.12]]
	for s in [-1.0, 1.0]:
		var mi := MeshInstance3D.new()
		mi.mesh = _panel(top, s * 0.74, 0.07)
		mi.material_override = red
		add_child(mi)
		# gold trim along the top edge, ending in a scroll at the front
		var pts: Array = []
		for k in range(top.size() - 1, -1, -1):
			pts.append(Vector3(s * 0.78, float(top[k][1]) + 0.02, -float(top[k][0])))
		for k in 14:
			var a := k / 13.0 * PI * 1.6
			var r := 0.2 * (1.0 - k / 18.0)
			pts.append(Vector3(s * 0.78, 0.42 + 0.2 - cos(a) * r, -1.78 - sin(a) * r * 0.9 + 0.0))
		var tm := MeshInstance3D.new()
		tm.mesh = GameMode.tube_mesh(pts, 0.035, Color.WHITE, 8)
		tm.material_override = gold
		add_child(tm)
		# a gold swirl painted on the side
		var sw: Array = []
		for k in 22:
			var a := k * 0.42
			var r := 0.04 + k * 0.009
			sw.append(Vector3(s * 0.785, 0.42 + sin(a) * r, 0.1 + cos(a) * r * 1.3))
		var swm := MeshInstance3D.new()
		swm.mesh = GameMode.tube_mesh(sw, 0.014, Color.WHITE, 6)
		swm.material_override = gold
		add_child(swm)
	# floor, front dash, back
	GameMode.add_box(self, Vector3(1.5, 0.08, 3.1), Vector3(0, 0.06, 0.05), wood)
	GameMode.add_box(self, Vector3(1.48, 0.6, 0.07), Vector3(0, 0.36, -1.62), red, Vector3(-0.35, 0, 0))
	GameMode.add_box(self, Vector3(1.48, 0.9, 0.07), Vector3(0, 0.5, 1.6), red, Vector3(0.12, 0, 0))
	# the seat: cushion and a high back
	GameMode.add_box(self, Vector3(1.38, 0.18, 0.62), Vector3(0, 0.5, 0.48), seat)
	GameMode.add_box(self, Vector3(1.38, 0.7, 0.14), Vector3(0, 0.88, 0.86), seat, Vector3(0.18, 0, 0))
	GameMode.add_box(self, Vector3(1.42, 0.42, 0.8), Vector3(0, 0.22, 0.5), red)
	# runners: struts down to two long gold runners that curl up at the front
	for s in [-1.0, 1.0]:
		var rp: Array = []
		for k in 13:
			var z := 1.55 - k * 0.26
			rp.append(Vector3(s * 0.62, RUNNER_Y, z))
		for k in 10:
			var a := k / 9.0 * PI * 1.15
			rp.append(Vector3(s * 0.62, RUNNER_Y + 0.42 - cos(a) * 0.42, -1.57 - sin(a) * 0.42))
		var rm := MeshInstance3D.new()
		rm.mesh = GameMode.tube_mesh(rp, 0.045, Color.WHITE, 8)
		rm.material_override = gold
		add_child(rm)
		for z in [1.2, 0.2, -0.8]:
			GameMode.add_rod(self, Vector3(s * 0.62, RUNNER_Y, z), Vector3(s * 0.66, 0.05, z - 0.08), 0.03, gold)
	# two lanterns on the front corners (they light up the reindeer at night)
	for s in [-1.0, 1.0]:
		var lp := Vector3(s * 0.8, 1.2, -1.7)
		GameMode.add_rod(self, lp + Vector3(0, -0.25, 0.05), lp + Vector3(0, -0.05, 0), 0.015, gold)
		GameMode.add_cyl(self, 0.07, 0.09, 0.16, lp, gold)
		GameMode.add_sphere(self, 0.07, lp + Vector3(0, 0.02, 0), _glow(Color(1.0, 0.75, 0.35), 5.0), Vector3(1, 1.2, 1), 10)
		var ll := OmniLight3D.new()
		ll.light_color = Color(1.0, 0.75, 0.42)
		ll.light_energy = 1.4
		ll.omni_range = 9.0
		ll.position = lp + Vector3(0, 0.1, -0.15)
		ll.shadow_enabled = false
		add_child(ll)
		lamp_lights.append(ll)
	# a soft warm light over the back of the sleigh, so Santa and the sack show up at night from behind
	var back := OmniLight3D.new()
	back.light_color = Color(1.0, 0.85, 0.7)
	back.light_energy = 0.9
	back.omni_range = 6.0
	back.position = Vector3(0, 2.6, 2.8)
	back.shadow_enabled = false
	add_child(back)
	lamp_lights.append(back)


## A side panel at x: strips from the bottom edge up to the top edge (top: [forward, height], front first).
static func _panel(top: Array, x: float, thick: float) -> ArrayMesh:
	var k := MeshKit.new()
	var h := thick / 2.0
	var bot := func(f: float) -> float: return 0.05 + maxf(f - 1.35, 0.0) * 0.8
	for i in top.size() - 1:
		var f0: float = top[i][0]
		var f1: float = top[i + 1][0]
		var t0 := Vector3(0, float(top[i][1]), -f0)
		var t1 := Vector3(0, float(top[i + 1][1]), -f1)
		var b0 := Vector3(0, bot.call(f0), -f0)
		var b1 := Vector3(0, bot.call(f1), -f1)
		for sx in [-1.0, 1.0]:
			var o := Vector3(x + sx * h, 0, 0)
			k.add_quad(b0 + o, t0 + o, t1 + o, b1 + o, Vector3(sx, 0, 0), Color.WHITE)
		var e := t1 - t0
		var n := Vector3(0, -e.z, e.y).normalized()
		if n.y < 0.0:
			n = -n
		k.add_quad(t0 + Vector3(x - h, 0, 0), t0 + Vector3(x + h, 0, 0), t1 + Vector3(x + h, 0, 0), t1 + Vector3(x - h, 0, 0), n, Color.WHITE)
	# the ends
	for i in [0, top.size() - 1]:
		var f: float = top[i][0]
		var tt := Vector3(0, float(top[i][1]), -f)
		var bb := Vector3(0, bot.call(f), -f)
		k.add_quad(bb + Vector3(x - h, 0, 0), bb + Vector3(x + h, 0, 0), tt + Vector3(x + h, 0, 0), tt + Vector3(x - h, 0, 0), Vector3(0, 0, -1.0 if i == 0 else 1.0), Color.WHITE)
	return k.build()


# ---------------------------------------------------------------- Santa
func _santa() -> void:
	var suit := _m(RED, 0.8)
	var fur := _m(FUR, 0.95)
	var black := _m(Color(0.04, 0.04, 0.04), 0.4)
	var gold := _m(GOLD, 0.3, 0.9)
	var skin := _m(SKIN, 0.6)
	var sb := Vector3(0, 0.62, 0.42)   # where he sits
	# body and belt
	# (his body, upper arms and head are hidden in the seat view, where your own eyes are)
	head_parts.append(GameMode.add_sphere(self, 0.36, sb + Vector3(0, 0.3, 0), suit, Vector3(1.0, 1.05, 0.9), 18))
	head_parts.append(GameMode.add_cyl(self, 0.335, 0.335, 0.1, sb + Vector3(0, 0.2, 0), black, Vector3.ZERO, 18))
	head_parts.append(GameMode.add_box(self, Vector3(0.13, 0.1, 0.03), sb + Vector3(0, 0.2, -0.33), gold))
	head_parts.append(GameMode.add_box(self, Vector3(0.08, 0.6, 0.04), sb + Vector3(0, 0.42, -0.31), fur, Vector3(0.25, 0, 0)))   # fur down the front
	# legs and boots, in the footwell
	for s in [-1.0, 1.0]:
		GameMode.add_rod(self, sb + Vector3(s * 0.16, 0.08, -0.05), sb + Vector3(s * 0.17, 0.02, -0.5), 0.11, suit, 10)
		GameMode.add_rod(self, sb + Vector3(s * 0.17, 0.02, -0.5), sb + Vector3(s * 0.18, -0.42, -0.62), 0.09, suit, 10)
		GameMode.add_box(self, Vector3(0.16, 0.14, 0.3), sb + Vector3(s * 0.18, -0.5, -0.7), black)
	# arms out to the reins, with fur cuffs and black mittens
	for s in [-1.0, 1.0]:
		var sh := sb + Vector3(s * 0.33, 0.55, -0.02)
		var el := sb + Vector3(s * 0.38, 0.28, -0.28)
		var hd := Vector3(s * 0.22, 0.95, -0.42)
		head_parts.append(GameMode.add_rod(self, sh, el, 0.085, suit, 10))
		GameMode.add_rod(self, el, hd, 0.075, suit, 10)
		GameMode.add_cyl(self, 0.085, 0.085, 0.07, el.lerp(hd, 0.85), fur, Vector3(1.2, 0, 0), 12)
		var h := GameMode.add_sphere(self, 0.07, hd, black, Vector3(1, 0.9, 1.2), 12)
		hands.append(h)
	# head: face, beard, moustache, nose, hat with fur brim and a bobble
	var hp := sb + Vector3(0, 0.78, -0.02)
	head_parts.append(GameMode.add_sphere(self, 0.15, hp, skin, Vector3.ONE, 16))
	head_parts.append(GameMode.add_sphere(self, 0.17, hp + Vector3(0, -0.12, -0.06), fur, Vector3(1.0, 1.15, 0.75), 16))
	head_parts.append(GameMode.add_sphere(self, 0.05, hp + Vector3(0, -0.01, -0.15), fur, Vector3(2.2, 0.8, 1.0), 10))
	head_parts.append(GameMode.add_sphere(self, 0.035, hp + Vector3(0, 0.03, -0.155), _m(Color("#e07a6a"), 0.5), Vector3.ONE, 10))
	for s in [-1.0, 1.0]:
		head_parts.append(GameMode.add_sphere(self, 0.018, hp + Vector3(s * 0.05, 0.07, -0.135), black, Vector3.ONE, 8))
	head_parts.append(GameMode.add_cyl(self, 0.165, 0.165, 0.07, hp + Vector3(0, 0.12, 0), fur, Vector3.ZERO, 18))
	var hat := GameMode.add_cyl(self, 0.02, 0.15, 0.34, hp + Vector3(0, 0.26, 0.07), suit, Vector3(0.6, 0, 0), 16)
	head_parts.append(hat)
	head_parts.append(GameMode.add_sphere(self, 0.055, hp + Vector3(0, 0.35, 0.24), fur, Vector3.ONE, 10))


func _sack() -> void:
	var cloth := _m(Color("#7a5a36"), 0.95)
	GameMode.add_sphere(self, 0.5, Vector3(0, 0.75, 1.22), cloth, Vector3(1.15, 1.0, 0.75), 18)
	GameMode.add_cyl(self, 0.12, 0.2, 0.2, Vector3(0, 1.28, 1.22), cloth)
	var cols := [Color("#1f6fd1"), Color("#22a04a"), Color("#e8c547"), Color("#c21d7a"), Color("#e8e8e8")]
	var spots := [Vector3(-0.32, 1.32, 1.15), Vector3(0.28, 1.38, 1.25), Vector3(0.02, 1.45, 1.05), Vector3(-0.1, 1.3, 1.45)]
	for i in spots.size():
		var p := present_mesh(cols[i % cols.size()], 0.24 + 0.05 * (i % 2))
		p.position = spots[i]
		p.rotation = Vector3(0.3 * (i - 1.5), 0.7 * i, 0.2)
		add_child(p)
		sack_presents.append(p)


## A wrapped present: a box with a crossed ribbon and a bow. Also used for the presents you drop.
static func present_mesh(col: Color, size: float) -> Node3D:
	var n := Node3D.new()
	var ribbon_c := Color("#f2d25a") if col.g < 0.6 or col.r > 0.8 else Color("#c8141e")
	var paper := _paint(col)
	var ribbon := _m(ribbon_c, 0.3, 0.3)
	GameMode.add_box(n, Vector3.ONE * size, Vector3.ZERO, paper)
	GameMode.add_box(n, Vector3(size * 1.02, size * 1.02, size * 0.18), Vector3.ZERO, ribbon)
	GameMode.add_box(n, Vector3(size * 0.18, size * 1.02, size * 1.02), Vector3.ZERO, ribbon)
	for s in [-1.0, 1.0]:
		GameMode.add_sphere(n, size * 0.16, Vector3(s * size * 0.13, size * 0.55, 0), ribbon, Vector3(1.3, 0.8, 0.6), 8)
	return n


# ---------------------------------------------------------------- the reindeer
func _reindeer(at: Vector3, phase: float, rudolph: bool) -> void:
	var root := Node3D.new()
	root.position = at
	add_child(root)
	var coat := _m(DEER_BROWN.lightened(0.08) if rudolph else DEER_BROWN, 0.9)
	var light := _m(DEER_LIGHT, 0.9)
	var dark := _m(Color(0.12, 0.08, 0.05), 0.7)
	var antler := _m(Color("#d8c7a2"), 0.8)
	var strap := _m(Color("#8a1016"), 0.6)
	var gold := _m(GOLD, 0.3, 0.9)
	var by := 0.15     # body centre height (the deer fly level with the sleigh)
	# body (a long capsule) and a pale belly
	var body := MeshInstance3D.new()
	var cap := CapsuleMesh.new()
	cap.radius = 0.3
	cap.height = 1.35
	body.mesh = cap
	body.material_override = coat
	body.rotation = Vector3(PI / 2.0, 0, 0)
	body.position = Vector3(0, by, 0)
	root.add_child(body)
	GameMode.add_sphere(root, 0.27, Vector3(0, by - 0.1, 0.05), light, Vector3(0.9, 0.7, 2.0), 12)
	# neck and head
	var nb := Vector3(0, by + 0.12, -0.55)
	var hb := Vector3(0, by + 0.62, -0.88)
	GameMode.add_rod(root, nb, hb, 0.15, coat, 10)
	GameMode.add_sphere(root, 0.16, hb, coat, Vector3(0.9, 0.9, 1.1), 12)
	GameMode.add_sphere(root, 0.11, hb + Vector3(0, -0.06, -0.2), light, Vector3(0.85, 0.8, 1.4), 12)   # muzzle
	for s in [-1.0, 1.0]:
		GameMode.add_sphere(root, 0.025, hb + Vector3(s * 0.1, 0.05, -0.1), dark, Vector3.ONE, 6)          # eyes
		GameMode.add_sphere(root, 0.05, hb + Vector3(s * 0.14, 0.1, 0.06), coat, Vector3(1.6, 0.5, 0.8), 8)   # ears
		# antlers: a main beam back and up, with three tines
		var a0 := hb + Vector3(s * 0.06, 0.13, 0.02)
		var a1 := a0 + Vector3(s * 0.16, 0.26, 0.08)
		var a2 := a1 + Vector3(s * 0.1, 0.2, 0.12)
		GameMode.add_rod(root, a0, a1, 0.022, antler, 6)
		GameMode.add_rod(root, a1, a2, 0.018, antler, 6)
		GameMode.add_rod(root, a0.lerp(a1, 0.5), a0.lerp(a1, 0.5) + Vector3(s * 0.02, 0.14, -0.1), 0.015, antler, 6)
		GameMode.add_rod(root, a1, a1 + Vector3(s * 0.02, 0.15, -0.08), 0.014, antler, 6)
		GameMode.add_rod(root, a2, a2 + Vector3(s * 0.08, 0.06, -0.06), 0.012, antler, 6)
	if rudolph:
		GameMode.add_sphere(root, 0.065, hb + Vector3(0, -0.04, -0.36), _glow(Color(1.0, 0.08, 0.05), 6.0), Vector3.ONE, 12)
		nose_light = OmniLight3D.new()
		nose_light.light_color = Color(1.0, 0.15, 0.1)
		nose_light.light_energy = 2.5
		nose_light.omni_range = 7.0
		nose_light.position = hb + Vector3(0, -0.04, -0.5)
		root.add_child(nose_light)
	else:
		GameMode.add_sphere(root, 0.04, hb + Vector3(0, -0.04, -0.36), dark, Vector3.ONE, 8)
	# white tail
	GameMode.add_sphere(root, 0.08, Vector3(0, by + 0.12, 0.72), _m(FUR, 0.95), Vector3(1, 1.2, 0.8), 8)
	# harness: a red collar with gold bells, and a strap round the middle
	GameMode.add_cyl(root, 0.17, 0.2, 0.08, nb + Vector3(0, 0.05, -0.05), strap, Vector3(1.0, 0, 0), 12)
	GameMode.add_cyl(root, 0.32, 0.32, 0.09, Vector3(0, by, -0.2), strap, Vector3(PI / 2.0, 0, 0), 14)
	for k in 3:
		var bx := (k - 1) * 0.12
		GameMode.add_sphere(root, 0.04, nb + Vector3(bx, -0.12, -0.12), gold, Vector3.ONE, 8)
	# legs: pivots at the shoulders and hips, so they swing as the deer gallops
	var legs: Array = []
	for e in [[-0.13, -0.45, true], [0.13, -0.45, true], [-0.13, 0.45, false], [0.13, 0.45, false]]:
		var pv := Node3D.new()
		pv.position = Vector3(e[0], by - 0.1, e[1])
		root.add_child(pv)
		GameMode.add_rod(pv, Vector3.ZERO, Vector3(0, -0.38, 0.03 if e[2] else -0.05), 0.065, coat, 8)
		GameMode.add_rod(pv, Vector3(0, -0.38, 0.03 if e[2] else -0.05), Vector3(0, -0.72, 0.0), 0.04, coat, 8)
		GameMode.add_cyl(pv, 0.045, 0.05, 0.07, Vector3(0, -0.74, 0), dark, Vector3.ZERO, 8)
		legs.append([pv, e[2]])
	deer.append([root, legs, phase, at.y])


## The traces from the sleigh to each pair, and Santa's reins.
func _harness() -> void:
	var leather := _m(Color("#3a2414"), 0.7)
	var gold := _m(GOLD, 0.3, 0.9)
	# a pole down the middle of the team, with a gold bell bar at each pair
	GameMode.add_rod(self, Vector3(0, 0.25, -1.75), Vector3(0, 0.22, RUDOLPH_Z + 0.4), 0.03, leather, 6)
	for z in PAIRS:
		GameMode.add_rod(self, Vector3(-DEER_X, 0.17, z - 0.2), Vector3(DEER_X, 0.17, z - 0.2), 0.022, gold, 6)
	for s in [-1.0, 1.0]:
		GameMode.add_rod(self, Vector3(s * 0.62, 0.3, -1.8), Vector3(s * DEER_X, 0.17, PAIRS[0] + 0.5), 0.02, leather, 6)
		for i in range(PAIRS.size() - 1):
			GameMode.add_rod(self, Vector3(s * DEER_X, 0.17, PAIRS[i] - 0.55), Vector3(s * DEER_X, 0.17, PAIRS[i + 1] + 0.5), 0.018, leather, 6)
	# reins from Santa's hands to the front pair's collars (one rod each, re-aimed as the hands move)
	reins_l = GameMode.add_rod(self, Vector3.ZERO, Vector3(0, 0, -1), 0.012, leather, 5)
	reins_r = GameMode.add_rod(self, Vector3.ZERO, Vector3(0, 0, -1), 0.012, leather, 5)
	_aim_reins()


func _aim_reins() -> void:
	for i in 2:
		var r: MeshInstance3D = reins_l if i == 0 else reins_r
		var a: Vector3 = (hands[i] as Node3D).position
		var b := Vector3((-1.0 if i == 0 else 1.0) * DEER_X * 0.8, 0.45, PAIRS[0] - 0.55)
		var d := (b - a)
		var dn := d.normalized()
		var up := Vector3.UP if absf(dn.dot(Vector3.UP)) < 0.99 else Vector3.RIGHT
		var x := up.cross(dn).normalized()
		r.transform = Transform3D(Basis(x, dn * d.length(), x.cross(dn)), (a + b) * 0.5)   # a rod 1 m long, stretched


# ---------------------------------------------------------------- each frame
## speed 0..1 (how hard the reindeer run), pitch / roll -1..1 (Santa leans and pulls the reins).
func animate(speed: float, on_ground: bool, pitch: float, roll: float, dt: float) -> void:
	t += dt
	gallop = move_toward(gallop, speed, dt * 1.5)
	var rate := lerpf(0.9, 2.6, gallop)   # strides a second
	for d in deer:
		var root: Node3D = d[0]
		var ph: float = t * rate * TAU + float(d[2])
		var amp := lerpf(0.12, 0.75, gallop) * (1.0 if not on_ground or gallop > 0.05 else 0.0)
		root.position.y = float(d[3]) + sin(ph * 2.0) * 0.05 * gallop
		root.rotation.x = sin(ph) * 0.06 * gallop
		for leg in d[1]:
			var pv: Node3D = leg[0]
			var front: bool = leg[1]
			# flying gallop: front legs reach forward while the back legs kick back, then both gather in
			if front:
				pv.rotation.x = 0.45 * gallop + sin(ph) * amp * 0.6
			else:
				pv.rotation.x = -0.45 * gallop - sin(ph) * amp * 0.6
	# Santa's hands follow the stick a little (pull back to climb, lean into turns)
	for i in 2:
		var s := -1.0 if i == 0 else 1.0
		var h: Node3D = hands[i]
		h.position = Vector3(s * 0.22 + roll * 0.06, 0.95 + pitch * 0.06 + sin(t * 9.0 * gallop) * 0.01, -0.42 + pitch * 0.12)
	_aim_reins()
	if nose_light != null:
		nose_light.light_energy = 2.2 + sin(t * 3.0) * 0.4


## Where a VR hand holds the reins (global), with the palm along them.
func rein_grip(left: bool) -> Transform3D:
	var h: Node3D = hands[0 if left else 1]
	var b := Basis(Vector3(1, 0, 0), Vector3(0, 0, -1), Vector3(0, 1, 0)).rotated(Vector3.RIGHT, 0.3)
	return global_transform * Transform3D(b, h.position)


func set_first_person(on: bool) -> void:
	first_person = on
	for p in head_parts:
		(p as Node3D).visible = not on
	for h in hands:
		(h as Node3D).visible = true


## Lanterns and Rudolph's nose: brighter at night.
func set_night(on: bool) -> void:
	for l in lamp_lights:
		(l as OmniLight3D).visible = on
	if nose_light != null:
		nose_light.visible = on


## The sack empties as you deliver (k = 0..1 of the presents still to go).
func set_sack(k: float) -> void:
	for i in sack_presents.size():
		(sack_presents[i] as Node3D).visible = k > float(i) / sack_presents.size()
