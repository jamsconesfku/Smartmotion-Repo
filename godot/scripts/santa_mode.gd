class_name SantaMode
extends GameMode
## SmartMotion Santa (v1.28.0): Christmas Eve over the real villages round Duxford. You are Santa in the sleigh,
## pulled by eight reindeer with Rudolph in front. It is a moonlit night with snow on the ground and on the roofs.
## Take off from Duxford's runway, find the houses with a golden light shining up from them, and drop a present
## on each one before the time runs out. A present that lands on the roof is delivered (right by the chimney
## scores extra), and the house lights up with Christmas lights.
##
## Flying: like the spaceship over Duxford, but slower and gentler (up to 200 km/h). The stick turns and climbs,
## the throttle is how hard the reindeer run. On the ground the sleigh slides on its runners; at 50 km/h it can
## fly. A ring on the ground shows where a present would land if you dropped it now: green over a house that's
## waiting for one.
##   Easy: the wings level themselves, the sleigh lifts off by itself, it keeps you off the ground and roofs, and
##         it drops a present by itself when you fly over a waiting house low enough (so you can just fly past).
##   Pro:  no help: you drop each present yourself (Space), and hitting the ground or a house is a crash.
## The real houses come from the same map data as the buildings you see (RealScenery.bld). Checked by
## tests/test_santa.gd.

signal sfx(kind: String)

const VMAX := 55.0            # m/s at full power (about 200 km/h)
const LIFT_V := 14.0          # m/s: fast enough to fly (50 km/h)
const FLOOR_H := -SantaSleigh.RUNNER_Y   # the sleigh's floor above the ground, standing on its runners
const EDGE := 12000.0         # metres from Duxford: turn back
const CLEAR := 7.0            # Easy: the lowest it lets you fly over the ground and the roofs (m)
const DROP_EVERY := 0.4       # seconds between presents while the drop button is held
const HIT_MARGIN := 3.0       # a present counts if it lands this far beyond the house's own footprint
const CHIMNEY := 3.5          # ... and within this of the middle: "down the chimney" (extra points)
const ROUNDS := {
	"short": {"houses": 6, "time": 360.0, "near": 3200.0, "title": "Duxford round"},
	"long": {"houses": 12, "time": 720.0, "near": 5600.0, "title": "Big round"},
}
const G := 9.81
const PRESENT_COLS := [Color("#1f6fd1"), Color("#22a04a"), Color("#e8c547"), Color("#c21d7a"), Color("#e8e8e8"), Color("#d9381e"), Color("#7b3fc4")]

var terrain: Terrain
var sleigh: SantaSleigh
var q := Quaternion.IDENTITY
var pos := Vector3.ZERO
var vel := Vector3.ZERO
var spd := 0.0
var wv := Vector3.ZERO
var thr := 0.0
var assist := true
var on_ground := true
var crashed := false
var crash_t := 0.0
var agl := 0.0
var gy := 0.0
var acc_body := Vector3(0, G, 0)
var prev_vel := Vector3.ZERO
var t_total := 0.0
var time_left := 0.0
var round_key := "short"
var score := 0
var delivered := 0
var chimneys := 0
var drops := 0
var ended := false
var msg := ""
var msg_t := 0.0
var drop_cd := 0.0
var cam_q := Quaternion.IDENTITY
var cam_init := false
var hints := {}
var rng := RandomNumberGenerator.new()
var seed_override := -1

# the houses: candidates from the map, and this round's targets
var candidates: Array = []    # [Vector2 centre, radius, ground y, height, PackedVector2Array footprint]
var bgrid := {}               # Vector2i (64 m cell) -> Array of [x, z, radius, roof top y]: for crashes and Easy
var houses: Array = []        # this round: Dictionary per house (see _make_house)
var presents: Array = []      # falling presents: {"node", "pos", "vel", "spin", "rest"}
var marker: MeshInstance3D
var marker_mat: StandardMaterial3D
var aim_hit := -1             # the house the aim ring is on, or -1
var aim_pt := Vector3.ZERO
var snow_mm: MultiMeshInstance3D
var snow_mat: ShaderMaterial
var dash_label: Label3D
var dash_arrow: Node3D
var beam_shader: Shader
var lights_mat: ShaderMaterial
var sparkles: Array = []      # [CPUParticles3D, seconds left]


func mode_name() -> String:
	return "santa"


func uses_world() -> bool:
	return true


func parked_in_world() -> bool:
	return false   # the sleigh is only there while you play (it starts on the runway the aircraft use)


func start_throttle() -> float:
	return 0.0


func camera_modes() -> Array:
	return ["chase", "cockpit", "orbit"]


## The world at night with snow, while this game is chosen (main.gd _activate).
func world_look() -> Dictionary:
	return {"tod": "night", "snow": 1.0}


func build(w: World, qual: String) -> void:
	super.build(w, qual)
	terrain = w.terrain if w != null else Terrain.new()
	sleigh = SantaSleigh.new()
	add_child(sleigh)
	vehicle = sleigh
	eye = SantaSleigh.EYE
	beam_shader = Shader.new()
	beam_shader.code = BEAM_SHADER
	lights_mat = ShaderMaterial.new()
	var ls := Shader.new()
	ls.code = LIGHTS_SHADER
	lights_mat.shader = ls
	_find_houses(w)
	_marker()
	_snowfall()
	_dash()
	_park(false)


# ---------------------------------------------------------------- the houses
## Every house in the map round Duxford that could get a present: an ordinary home (not a shed, a block or the
## museum's hangars), not too big, a sensible height, away from the airfield.
func _find_houses(w: World) -> void:
	candidates.clear()
	bgrid.clear()
	var data: Dictionary = {}
	if w != null and w.scenery != null:
		data = w.scenery.bld
	if data.is_empty():
		data = _test_village()
	for key in data:
		for e in data[key]:
			var pts: PackedVector2Array = e[0]
			var h: float = e[1]
			var kind: int = e[2]
			if pts.size() < 3:
				continue
			var c := Vector2.ZERO
			for p in pts:
				c += p
			c /= pts.size()
			if c.length() > 9000.0:
				continue
			var r := 0.0
			for p in pts:
				r = maxf(r, c.distance_to(p))
			var g0 := terrain.height(c.x, c.y)
			var cell := Vector2i(int(floor(c.x / 64.0)), int(floor(c.y / 64.0)))
			if not bgrid.has(cell):
				bgrid[cell] = []
			bgrid[cell].append([c.x, c.y, r, g0 + h])
			var area := absf(_area(pts))
			var rw := terrain.to_runway(c.x, c.y)
			var airfield := absf(rw.x) < Terrain.RW_LEN * 0.5 + 700.0 and absf(rw.y) < 650.0
			if kind == 0 and area > 50.0 and area < 260.0 and h > 4.5 and h < 11.0 and r < 16.0 and not airfield and c.length() > 700.0:
				candidates.append([c, r, g0, h, pts])


static func _area(pts: PackedVector2Array) -> float:
	var a := 0.0
	for i in pts.size():
		var p: Vector2 = pts[i]
		var n: Vector2 = pts[(i + 1) % pts.size()]
		a += p.x * n.y - n.x * p.y
	return a * 0.5


## Headless checks (no map loaded): a small made-up village 1.5 km from the runway.
func _test_village() -> Dictionary:
	var out := {}
	var list: Array = []
	for i in 40:
		var cx := 1500.0 + (i % 8) * 60.0
		var cz := 900.0 + floorf(i / 8.0) * 70.0
		var pts := PackedVector2Array([Vector2(cx - 6, cz - 4), Vector2(cx + 6, cz - 4), Vector2(cx + 6, cz + 4), Vector2(cx - 6, cz + 4)])
		list.append([pts, 8.0, 0])
	out[Vector2i(0, 0)] = list
	return out


## Picks this round's houses: a route from the airfield out through the villages, each house a few hundred
## metres to a kilometre or two from the one before, never two close together.
func _pick_houses(n: int, near: float) -> Array:
	var pool: Array = []
	for c in candidates:
		if (c[0] as Vector2).length() < near:
			pool.append(c)
	if pool.is_empty():
		pool = candidates.duplicate()
	var picked: Array = []
	var at := Vector2.ZERO
	var tries := 0
	while picked.size() < n and tries < 4000 and not pool.is_empty():
		tries += 1
		var c: Array = pool[rng.randi() % pool.size()]
		var p: Vector2 = c[0]
		var d := p.distance_to(at)
		var lo := 250.0 if tries < 2500 else 60.0
		var hi := 1900.0 if tries < 1500 else 1e9
		if d < lo or d > hi:
			continue
		var ok := true
		for o in picked:
			if (o[0] as Vector2).distance_to(p) < (220.0 if tries < 2500 else 40.0):
				ok = false
				break
		if ok:
			picked.append(c)
			at = p
	return picked


func _clear_houses() -> void:
	for h in houses:
		(h["node"] as Node3D).queue_free()
	houses.clear()


## A house waiting for a present: a beam of golden light up from it (seen from far away), and a big present
## turning slowly above the roof. Christmas lights round the eaves come on when the present arrives.
func _make_house(c: Array) -> Dictionary:
	var ctr: Vector2 = c[0]
	var r: float = c[1]
	var g0: float = c[2]
	var h: float = c[3]
	var pts: PackedVector2Array = c[4]
	var n := Node3D.new()
	n.position = Vector3(ctr.x, g0, ctr.y)
	add_child(n)
	var beam := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 7.0
	cm.bottom_radius = 2.2
	cm.height = 260.0
	cm.radial_segments = 16
	cm.rings = 1
	cm.cap_top = false
	cm.cap_bottom = false
	beam.mesh = cm
	var bm := ShaderMaterial.new()
	bm.shader = beam_shader
	beam.material_override = bm
	beam.position = Vector3(0, h + 130.0, 0)
	beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.add_child(beam)
	var gift := SantaSleigh.present_mesh(PRESENT_COLS[rng.randi() % PRESENT_COLS.size()], 2.2)
	gift.position = Vector3(0, h + 9.0, 0)
	n.add_child(gift)
	for mi in gift.find_children("*", "MeshInstance3D", true, false):
		var sm := (mi as MeshInstance3D).material_override as StandardMaterial3D
		if sm != null:
			var gm := sm.duplicate() as StandardMaterial3D
			gm.emission_enabled = true
			gm.emission = sm.albedo_color
			gm.emission_energy_multiplier = 0.8
			(mi as MeshInstance3D).material_override = gm
	var glow := OmniLight3D.new()
	glow.light_color = Color(1.0, 0.8, 0.4)
	glow.light_energy = 2.0
	glow.omni_range = 22.0
	glow.position = Vector3(0, h + 6.0, 0)
	n.add_child(glow)
	var lights := _eave_lights(pts, ctr, g0, h)
	lights.visible = false
	n.add_child(lights)
	return {"c": ctr, "r": r, "g": g0, "h": h, "top": g0 + h, "done": false, "node": n, "beam": beam, "gift": gift,
		"glow": glow, "lights": lights, "falling": 0}


## Coloured bulbs round the house at the height of the eaves.
func _eave_lights(pts: PackedVector2Array, ctr: Vector2, g0: float, h: float) -> MultiMeshInstance3D:
	var spots: Array = []
	var eave := h * 0.58
	for i in pts.size():
		var a: Vector2 = pts[i]
		var b: Vector2 = pts[(i + 1) % pts.size()]
		var out := (a - ctr).normalized() * 0.25
		var k := int(maxf(a.distance_to(b) / 0.55, 1.0))
		for j in k:
			var p := a.lerp(b, float(j) / k) + out
			spots.append(Vector3(p.x - ctr.x, eave - 0.1 * sin(float(j) / k * PI), p.y - ctr.y))
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	var sm := SphereMesh.new()
	sm.radius = 0.09
	sm.height = 0.18
	sm.radial_segments = 6
	sm.rings = 3
	mm.mesh = sm
	mm.instance_count = spots.size()
	var cols := [Color(1, 0.1, 0.08), Color(0.1, 1, 0.2), Color(0.2, 0.45, 1), Color(1, 0.8, 0.15)]
	for i in spots.size():
		mm.set_instance_transform(i, Transform3D(Basis(), spots[i]))
		mm.set_instance_color(i, cols[i % cols.size()])
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = lights_mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mmi


const BEAM_SHADER := """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
uniform vec3 col = vec3(1.0, 0.72, 0.25);
void fragment() {
	float up = UV.y;   // 0 at the top, 1 at the bottom
	float edge = pow(abs(dot(NORMAL, VIEW)), 1.5);
	ALBEDO = col * (0.15 + 0.85 * up * up) * edge * (0.8 + 0.2 * sin(TIME * 3.0 + up * 12.0));
}
"""

const LIGHTS_SHADER := """
shader_type spatial;
render_mode unshaded, shadows_disabled;
varying vec3 v_col;
void vertex() {
	float tw = 0.65 + 0.35 * sin(TIME * 2.2 + float(INSTANCE_ID) * 1.7);
	v_col = COLOR.rgb * tw;
}
void fragment() {
	ALBEDO = v_col * 3.0;
}
"""

const SNOW_SHADER := """
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, world_vertex_coords;
uniform vec3 centre = vec3(0.0);
uniform float box = 90.0;
uniform float fall = 1.3;
uniform float flake = 0.07;
varying float v_fade;
void vertex() {
	vec3 base = INSTANCE_CUSTOM.xyz * box;
	float t = TIME;
	vec3 drift = vec3(sin(t * 0.45 + base.y * 0.31) * 0.9 + t * 0.6, -fall * t * (0.8 + 0.4 * INSTANCE_CUSTOM.w), cos(t * 0.38 + base.x * 0.27) * 0.9);
	vec3 p = mod(base + drift - centre + box * 0.5, box) + centre - box * 0.5;
	vec3 right = INV_VIEW_MATRIX[0].xyz;
	vec3 up = INV_VIEW_MATRIX[1].xyz;
	VERTEX = p + (right * VERTEX.x + up * VERTEX.y) * flake * (0.7 + 0.6 * INSTANCE_CUSTOM.w);
	float d = length(p - centre);
	v_fade = 1.0 - smoothstep(box * 0.25, box * 0.5, d);
}
void fragment() {
	vec2 c = UV - 0.5;
	float a = 1.0 - smoothstep(0.2, 0.5, length(c));
	ALBEDO = vec3(0.8, 0.84, 0.92);
	ALPHA = a * v_fade * 0.85;
}
"""


# ---------------------------------------------------------------- bits of the scene
## The aim ring: where a present dropped now would land.
func _marker() -> void:
	marker = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 2.1
	tm.outer_radius = 2.6
	tm.rings = 32
	tm.ring_segments = 6
	marker.mesh = tm
	marker_mat = StandardMaterial3D.new()
	marker_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	marker_mat.albedo_color = Color(1, 1, 1, 0.6)
	marker_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	marker_mat.no_depth_test = true
	marker.material_override = marker_mat
	marker.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	marker.visible = false
	add_child(marker)


## Snow falling round the camera: flakes fixed in the air (they drift down), so you fly through them.
func _snowfall() -> void:
	var n: int = {"low": 2500, "medium": 5000, "high": 8000}.get(quality, 5000)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	var qm := QuadMesh.new()
	qm.size = Vector2(1, 1)
	mm.mesh = qm
	mm.instance_count = n
	var r := RandomNumberGenerator.new()
	r.seed = 7
	for i in n:
		mm.set_instance_transform(i, Transform3D())
		mm.set_instance_custom_data(i, Color(r.randf(), r.randf(), r.randf(), r.randf()))
	snow_mm = MultiMeshInstance3D.new()
	snow_mm.multimesh = mm
	snow_mat = ShaderMaterial.new()
	var sh := Shader.new()
	sh.code = SNOW_SHADER
	snow_mat.shader = sh
	snow_mm.material_override = snow_mat
	snow_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	snow_mm.custom_aabb = AABB(Vector3(-1e6, -1e5, -1e6), Vector3(2e6, 2e5, 2e6))
	snow_mm.visible = false
	add_child(snow_mm)


## On the sleigh's dashboard (seen from the seat and in VR): presents left, time, and an arrow to the nearest house.
func _dash() -> void:
	dash_label = GameMode.label3d(sleigh, "", 34, Vector3(0, 0.86, -1.5), Color(1.0, 0.86, 0.55), 0.0014, false)
	dash_label.rotation = Vector3(-0.55, 0, 0)
	dash_label.outline_size = 6
	dash_label.outline_modulate = Color(0, 0, 0, 0.8)
	dash_arrow = Node3D.new()
	dash_arrow.position = Vector3(0, 1.08, -1.5)
	sleigh.add_child(dash_arrow)
	var gold := GameMode.glow_mat(Color(1.0, 0.78, 0.3), 1.6)
	GameMode.add_cyl(dash_arrow, 0.0, 0.07, 0.2, Vector3(0, 0, -0.08), gold, Vector3(-PI / 2.0, 0, 0), 12)
	GameMode.add_cyl(dash_arrow, 0.025, 0.025, 0.14, Vector3(0, 0, 0.08), gold, Vector3(-PI / 2.0, 0, 0), 8)


# ---------------------------------------------------------------- start, menu
## In the menu: the sleigh on the snow beside the runway. Playing: at the start of the runway.
func _park(on_runway: bool) -> void:
	var xz := terrain.from_runway(-Terrain.RW_LEN / 2.0 + (140.0 if on_runway else 260.0), 0.0 if on_runway else 70.0)
	gy = terrain.height(xz.x, xz.y)
	pos = Vector3(xz.x, gy + FLOOR_H, xz.y)
	q = Quaternion(Vector3.UP, -Terrain.RW_HEADING)
	vel = Vector3.ZERO
	prev_vel = Vector3.ZERO
	spd = 0.0
	wv = Vector3.ZERO
	on_ground = true
	crashed = false
	sleigh.visible = true
	sleigh.transform = Transform3D(Basis(q), pos)


func showcase() -> void:
	super.showcase()
	_park(false)
	_clear_houses()
	_clear_presents()
	marker.visible = false
	snow_mm.visible = true
	sleigh.set_night(true)
	sleigh.set_sack(1.0)
	dash_label.text = ""


func idle(dt: float) -> void:
	sleigh.animate(0.0, true, 0.0, 0.0, dt)


func start() -> void:
	super.start()
	assist = bool(opt("assist", true))
	round_key = str(opt("santa_round", "short"))
	if not ROUNDS.has(round_key):
		round_key = "short"
	if seed_override >= 0:
		rng.seed = seed_override
	else:
		rng.randomize()
	_park(true)
	_clear_houses()
	_clear_presents()
	var rd: Dictionary = ROUNDS[round_key]
	for c in _pick_houses(int(rd["houses"]), float(rd["near"])):
		houses.append(_make_house(c))
	time_left = float(rd["time"])
	t_total = 0.0
	score = 0
	delivered = 0
	chimneys = 0
	drops = 0
	ended = false
	thr = 0.0
	crash_t = 0.0
	hints = {}
	cam_init = false
	msg = ""
	snow_mm.visible = true
	sleigh.set_night(true)
	sleigh.set_sack(1.0)
	toast.emit("Ho ho ho! %d houses are waiting for presents: look for the golden lights. Push the power up (%s) to get the reindeer running; at 50 km/h the sleigh flies. Drop a present with %s." % [houses.size(), Keys.first("thr_up"), Keys.first("drop")], 9.0)


func _clear_presents() -> void:
	for p in presents:
		(p["node"] as Node3D).queue_free()
	presents.clear()


func set_cockpit(on: bool) -> void:
	super.set_cockpit(on)
	if sleigh != null:
		sleigh.set_first_person(on)


func grip(side: String) -> Array:
	if sleigh == null:
		return [Transform3D(), 0.0]
	return [sleigh.rein_grip(side == "l"), 0.16]


func sound() -> Array:
	return [thr if not on_ground or spd > 0.5 else 0.0, thr, spd]


func _say(t: String, secs := 1.8) -> void:
	msg = t
	msg_t = secs


func _hint(key: String, t: String, secs := 6.0) -> void:
	if not hints.has(key):
		hints[key] = true
		toast.emit(t, secs)


## Highest thing under a point: the ground or a roof.
func floor_at(x: float, z: float) -> float:
	var g := terrain.height(x, z)
	var cell := Vector2i(int(floor(x / 64.0)), int(floor(z / 64.0)))
	for j in range(cell.y - 1, cell.y + 2):
		for i in range(cell.x - 1, cell.x + 2):
			var k := Vector2i(i, j)
			if not bgrid.has(k):
				continue
			for b in bgrid[k]:
				var dx: float = float(b[0]) - x
				var dz: float = float(b[1]) - z
				var rr: float = float(b[2])
				if dx * dx + dz * dz < rr * rr:
					g = maxf(g, float(b[3]))
	return g


# ---------------------------------------------------------------- each frame
func step(dt: float, inp: Dictionary) -> void:
	if not running:
		return
	t_total += dt
	msg_t -= dt
	drop_cd -= dt
	_presents_step(dt)
	_sparkles_step(dt)
	_spin_gifts(dt)
	if crashed:
		crash_t += dt
		if crash_t > 1.6 and crash_t - dt <= 1.6 and not ended:
			finished.emit("Crashed", "Sleigh down", "The sleigh hit %s at %d km/h. In Pro there's no help near the ground: try Easy, or slow down and keep above the roofs. Presents delivered: %d of %d." % ["a house" if agl > 1.5 else "the ground", int(spd * 3.6), delivered, houses.size()], str(score))
		vel = Vector3.ZERO
		spd = 0.0
		_feel(dt)
		_tel()
		return
	if not ended:
		time_left -= dt
		if time_left <= 0.0:
			time_left = 0.0
			_finish(false)
	thr = float(inp["throttle"])
	# after the round the reindeer fly on by themselves and the sleigh looks after itself (it can't crash then)
	var help := assist or ended
	if ended:
		thr = maxf(thr, 0.55)
	var b := Basis(q)
	var fwd := -b.z
	var up := Vector3.UP
	# speed: the reindeer pull towards the throttle's speed; climbing slows you, diving speeds you up
	var vt := VMAX * thr
	spd += clampf((vt - spd) * 0.4, -7.0, 4.0) * dt   # 0 to 50 km/h in about 4 s
	if not on_ground:
		spd -= fwd.y * G * 0.45 * dt
	spd = clampf(spd, 0.0, VMAX * 1.35)
	var lift := clampf(spd / LIFT_V, 0.0, 1.0)
	gy = terrain.height(pos.x, pos.z)
	if on_ground:
		_ground_step(dt, inp, help)
	else:
		var wt := Vector3(float(inp["pitch"]) * 1.05, -float(inp["yaw"]) * 0.7, -float(inp["roll"]) * 2.1)
		var fu := fwd.dot(up)
		if help:
			if absf(float(inp["roll"])) < 0.1:
				wt.z -= b.x.dot(up) * 1.6 * (1.0 - absf(fu))
			# Easy: never steeper than 40 degrees up or down
			if fu > 0.64 and wt.x > 0.0:
				wt.x = 0.0
			if fu < -0.64 and wt.x < 0.0:
				wt.x = 0.0
		# banked turns, like an aircraft (the reindeer lean into them)
		var bank := b.x.dot(up)
		wt += b.inverse() * (up * bank * 1.0 * clampf(spd / 20.0, 0.0, 1.0))
		# Easy, near the ground or a roof: the stick can't push the nose down, and the sleigh pulls up by itself
		if help:
			var ah := pos + vel * 1.5
			var hh := pos.y - maxf(floor_at(pos.x, pos.z), floor_at(ah.x, ah.z))
			if hh < CLEAR * 3.0 and fu < 0.05:
				wt.x = maxf(wt.x, 0.0) + (1.0 - hh / (CLEAR * 3.0)) * 1.4
		# too slow to fly: the nose drops
		if lift < 1.0:
			wt.x -= (1.0 - lift) * 0.5 * (fu + 0.25)
		# the edge of the map: turn back towards Duxford
		var flat := Vector2(pos.x, pos.z)
		if flat.length() > EDGE:
			var home := -Vector3(flat.x, 0, flat.y).normalized()
			var side := fwd.cross(home).y
			wt.y += clampf(side, -1.0, 1.0) * 0.6 + (0.6 if fwd.dot(home) < -0.5 else 0.0)
			_say("TURN BACK: THE VILLAGES ARE BEHIND YOU", 0.5)
		_rotate(dt, wt)
		b = Basis(q)
		fwd = -b.z
		var want := fwd * spd + Vector3(0, -(1.0 - lift) * 7.0, 0)
		vel = vel.lerp(want, 1.0 - exp(-dt * 2.5))
		# Easy: keep clear of the ground and the roofs (further ahead when going fast)
		if help:
			var ahead := pos + vel * 1.2
			var fl := maxf(floor_at(pos.x, pos.z), floor_at(ahead.x, ahead.z))
			var h := pos.y - fl
			if h < CLEAR and vel.y < 3.0:
				vel.y += (CLEAR - h) * 3.0 * dt + maxf(-vel.y, 0.0) * 4.0 * dt
				if fwd.dot(up) < 0.1:
					q = (q * Quaternion(Vector3.RIGHT, minf(0.9 * dt, 0.1 - fwd.dot(up)))).normalized()
				if h < CLEAR * 0.5:
					_say("PULL UP", 0.6)
		pos += vel * dt
		gy = terrain.height(pos.x, pos.z)
		if help:
			var fl2 := floor_at(pos.x, pos.z)
			if pos.y < fl2 + FLOOR_H + 1.5 and fl2 > gy + 1.0:
				pos.y = fl2 + FLOOR_H + 1.5   # never through a roof
				vel.y = maxf(vel.y, 0.0)
		_check_landing(help)
	agl = pos.y - gy
	_aim(dt, inp)
	_finish_step(dt, inp)


## Sliding on the runners: the sleigh follows the ground and steers with the stick; pull up (or in Easy, just
## keep the power on) to fly once it is going fast enough.
func _ground_step(dt: float, inp: Dictionary, help: bool) -> void:
	var b := Basis(q)
	var f := -b.z
	var hd := atan2(-f.x, -f.z)
	var turn := (float(inp["roll"]) + float(inp["yaw"])) * clampf(spd / 6.0, 0.0, 1.0) * 0.6
	hd -= turn * dt
	q = Quaternion(Vector3.UP, hd)
	wv = Vector3(0, -turn, 0)
	var fh := -Basis(q).z
	spd = maxf(spd - spd * 0.05 * dt, 0.0)
	vel = fh * spd
	pos += vel * dt
	gy = terrain.height(pos.x, pos.z)
	pos.y = gy + FLOOR_H
	var go := spd > LIFT_V and (float(inp["pitch"]) > 0.25 or (help and spd > LIFT_V + 3.0))
	if go:
		on_ground = false
		q = (q * Quaternion(Vector3.RIGHT, 0.12)).normalized()
		vel.y = 2.5
		pos.y += 0.1
		_say("UP AND AWAY!", 2.0)
		sfx.emit("ho")
		_hint("flying", "You're flying! Follow the golden lights to the houses. The ring on the ground shows where a present would land: drop it (%s) when the ring turns green over the house%s." % [Keys.first("drop"), " (in Easy the sack drops it for you as you fly over)" if assist else ""], 8.0)
	elif spd > 3.0 and spd < LIFT_V:
		_hint("ground", "Keep the power up: the sleigh flies at 50 km/h%s." % ("" if assist else ", then pull back on the stick"), 5.0)


## Coming down onto the ground (or a roof): Easy and gentle landings slide on; Pro hard ones crash.
func _check_landing(help: bool) -> void:
	var fl := floor_at(pos.x, pos.z)
	if pos.y - FLOOR_H > fl:
		return
	var on_roof := fl > gy + 1.0
	var b := Basis(q)
	var level := b.y.dot(Vector3.UP) > 0.85 and (-b.z).dot(Vector3.UP) > -0.35
	if help or (not on_roof and level and -vel.y < 5.0):
		if on_roof:
			pos.y = fl + FLOOR_H
			vel.y = maxf(vel.y, 3.0)
			_say("MIND THE ROOFS!", 1.2)
			return
		on_ground = true
		pos.y = gy + FLOOR_H
		var f := -b.z
		q = Quaternion(Vector3.UP, atan2(-f.x, -f.z))
		spd = Vector2(vel.x, vel.z).length()
		vel.y = 0.0
		_say("LANDED IN THE SNOW", 1.5)
	else:
		agl = pos.y - gy
		crashed = true
		crash_t = 0.0
		sfx.emit("boom")


func _rotate(dt: float, wt: Vector3) -> void:
	wv = wv.lerp(wt, 1.0 - exp(-dt * 5.0))
	var ang := wv.length() * dt
	if ang > 0.0:
		q = (q * Quaternion(wv.normalized(), ang)).normalized()


func _feel(dt: float) -> void:
	var b := Basis(q)
	var acc := ((vel - prev_vel) / maxf(dt, 0.001)).limit_length(12.0)
	var f := b.inverse() * (acc + Vector3(0, G, 0))
	if on_ground and spd > 0.5:
		f.y += sin(t_total * 23.0) * 0.4 * clampf(spd / 20.0, 0.0, 1.0)   # a little bump from the runners
	acc_body = acc_body.lerp(f, 1.0 - exp(-dt * 10.0))
	prev_vel = vel


func _finish_step(dt: float, inp: Dictionary) -> void:
	sleigh.transform = Transform3D(Basis(q), pos)
	sleigh.animate(clampf(spd / VMAX, 0.0, 1.0) if spd > 0.5 else 0.0, on_ground, float(inp["pitch"]), float(inp["roll"]), dt)
	var left := houses.size() - delivered
	sleigh.set_sack(float(left) / maxf(houses.size(), 1.0))
	_feel(dt)
	_dash_update()
	_tel()


func _tel() -> void:
	make_tel(t_total, false, crashed, Basis(q), pos, vel, wv, acc_body, spd * 1.94384,
		{"speed_ms": snappedf(spd, 0.1), "agl": snappedf(agl, 0.1), "presents": delivered, "landed": on_ground})


# ---------------------------------------------------------------- presents
func _drop_point() -> Array:
	var b := Basis(q)
	return [pos + b * Vector3(0, 1.0, 1.4), vel * 0.97 + b * Vector3(0, 1.2, 1.0)]


## Works out where a present dropped now would land (the same sums as a real one, in bigger steps).
func predict() -> Array:
	var d := _drop_point()
	var p: Vector3 = d[0]
	var v: Vector3 = d[1]
	var h := 0.06
	for i in 260:
		v.y -= G * h
		v -= v * 0.08 * h
		p += v * h
		var hit := _hit_house(p)
		if hit >= 0:
			return [p, hit]
		if p.y < terrain.height(p.x, p.z):
			p.y = terrain.height(p.x, p.z)
			return [p, -1]
	return [p, -1]


## The waiting house a present at p would land on (inside its roof), or -1.
func _hit_house(p: Vector3) -> int:
	for i in houses.size():
		var hs: Dictionary = houses[i]
		if hs["done"]:
			continue
		var c: Vector2 = hs["c"]
		var dx := p.x - c.x
		var dz := p.z - c.y
		var rr: float = float(hs["r"]) + HIT_MARGIN
		if dx * dx + dz * dz < rr * rr and p.y < float(hs["top"]) + 1.0 and p.y > float(hs["g"]):
			return i
	return -1


## A waiting house whose doorstep (a few metres round it) p is on, or -1.
func _doorstep(p: Vector3) -> int:
	for i in houses.size():
		var hs: Dictionary = houses[i]
		if hs["done"]:
			continue
		var c: Vector2 = hs["c"]
		if Vector2(p.x, p.z).distance_to(c) < float(hs["r"]) + HIT_MARGIN + 3.0:
			return i
	return -1


## The aim ring, Easy's dropping for you, and the drop button.
func _aim(_dt: float, inp: Dictionary) -> void:
	aim_hit = -1
	if on_ground or ended:
		marker.visible = false
	else:
		var pr := predict()
		aim_pt = pr[0]
		aim_hit = pr[1]
		var far := aim_pt.distance_to(pos)
		marker.visible = far < 600.0
		marker.position = aim_pt + Vector3(0, 0.4, 0)
		var s := clampf(far / 60.0, 1.0, 4.0)
		marker.scale = Vector3(s, 1.0, s)
		marker_mat.albedo_color = Color(0.3, 1.0, 0.4, 0.85) if aim_hit >= 0 else Color(1, 1, 1, 0.45)
	var want: bool = bool(inp.get("drop", false))
	if assist and aim_hit >= 0 and int((houses[aim_hit] as Dictionary)["falling"]) == 0:
		# Easy waits until the ring is well over the house, not just touching its edge
		var hc: Vector2 = houses[aim_hit]["c"]
		if Vector2(aim_pt.x, aim_pt.z).distance_to(hc) < float(houses[aim_hit]["r"]):
			want = true
	if want and drop_cd <= 0.0 and not ended:
		drop()


func drop() -> void:
	drop_cd = DROP_EVERY
	drops += 1
	var d := _drop_point()
	var node := SantaSleigh.present_mesh(PRESENT_COLS[drops % PRESENT_COLS.size()], 0.55)
	add_child(node)
	node.position = d[0]
	var target := aim_hit
	if target >= 0:
		houses[target]["falling"] = int(houses[target]["falling"]) + 1
	presents.append({"node": node, "pos": d[0], "vel": d[1], "spin": Vector3(rng.randf_range(-3, 3), rng.randf_range(-3, 3), rng.randf_range(-3, 3)), "rest": -1.0, "target": target})
	sfx.emit("drop")


func _presents_step(dt: float) -> void:
	var k := 0
	while k < presents.size():
		var p: Dictionary = presents[k]
		var node: Node3D = p["node"]
		if float(p["rest"]) >= 0.0:
			p["rest"] = float(p["rest"]) - dt
			if float(p["rest"]) < 0.0:
				node.queue_free()
				presents.remove_at(k)
				continue
			k += 1
			continue
		var v: Vector3 = p["vel"]
		var ps: Vector3 = p["pos"]
		v.y -= G * dt
		v -= v * 0.08 * dt
		ps += v * dt
		p["vel"] = v
		p["pos"] = ps
		node.position = ps
		node.rotation += (p["spin"] as Vector3) * dt
		var hit := _hit_house(ps)
		if hit >= 0:
			_unfall(p)
			_delivered(hit, ps)
			node.queue_free()
			presents.remove_at(k)
			continue
		var g := floor_at(ps.x, ps.z)
		if ps.y < g + 0.27:
			ps.y = g + 0.27
			node.position = ps
			node.rotation = Vector3(0, node.rotation.y, 0)
			p["rest"] = 6.0
			_unfall(p)
			var door := _doorstep(ps)
			if door >= 0 and not ended:
				_delivered(door, ps)   # landed just by the house: on the doorstep counts too
				node.queue_free()
				presents.remove_at(k)
				continue
			if not ended and int(p["target"]) != -2:
				_say("MISSED: TRY AGAIN", 1.4)
				sfx.emit("thud")
				_hint("missed", "Missed! Drop the present when the ring on the ground turns green over the house. Lower and slower is easier.", 6.0)
		k += 1


func _unfall(p: Dictionary) -> void:
	var t: int = p["target"]
	if t >= 0:
		houses[t]["falling"] = maxi(int(houses[t]["falling"]) - 1, 0)
	p["target"] = -2


func _delivered(i: int, at: Vector3) -> void:
	var hs: Dictionary = houses[i]
	if hs["done"]:
		return
	hs["done"] = true
	delivered += 1
	var c: Vector2 = hs["c"]
	var chim := Vector2(at.x, at.z).distance_to(c) < CHIMNEY
	var pts := 100 + (50 if chim else 0)
	if chim:
		chimneys += 1
	score += pts
	(hs["beam"] as Node3D).visible = false
	(hs["gift"] as Node3D).visible = false
	(hs["glow"] as OmniLight3D).light_energy = 0.8
	(hs["lights"] as Node3D).visible = true
	_sparkle(Vector3(c.x, float(hs["top"]) + 1.0, c.y))
	sfx.emit("chime")
	var left := houses.size() - delivered
	_say(("DOWN THE CHIMNEY! +%d" if chim else "DELIVERED! +%d") % pts, 2.2)
	if left > 0:
		toast.emit("Present delivered! %d to go." % left, 2.5)
	else:
		_finish(true)


func _finish(all_done: bool) -> void:
	if ended:
		return
	ended = true
	var rd: Dictionary = ROUNDS[round_key]
	var bonus := int(time_left) * 2 if all_done else 0
	score += bonus
	var key := "santa_" + round_key
	if all_done:
		var used := float(rd["time"]) - time_left
		var best := best_of(key)
		var nb := best <= 0.0 or used < best
		if nb:
			save_best(key, used)
		finished.emit("Merry Christmas!", "All %d presents delivered" % houses.size(),
			"Every house on the %s has its present, in %s (%d down the chimney, %d presents dropped). Time bonus %d. %s" % [str(rd["title"]).to_lower(), _clock(used), chimneys, drops, bonus, "New best time!" if nb else "Best time: %s" % _clock(best)], str(score))
	else:
		finished.emit("The sun's coming up!", "Out of time", "You delivered %d of %d presents (%d down the chimney). Fly lower and slower over the houses, or try Easy, where the sack drops them for you." % [delivered, houses.size(), chimneys], str(score))


static func _clock(s: float) -> String:
	var t := int(ceil(maxf(s, 0.0)))
	return "%d:%02d" % [t / 60, t % 60]


# ---------------------------------------------------------------- little effects
func _sparkle(at: Vector3) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.amount = 70
	p.lifetime = 1.6
	p.explosiveness = 0.9
	p.direction = Vector3.UP
	p.spread = 70.0
	p.initial_velocity_min = 4.0
	p.initial_velocity_max = 10.0
	p.gravity = Vector3(0, -4.0, 0)
	p.scale_amount_min = 0.25
	p.scale_amount_max = 0.5
	var sm := SphereMesh.new()
	sm.radius = 0.12
	sm.height = 0.24
	sm.radial_segments = 6
	sm.rings = 3
	p.mesh = sm
	p.material_override = GameMode.glow_mat(Color(1.0, 0.82, 0.35), 4.0)
	p.position = at
	add_child(p)
	p.emitting = true
	sparkles.append([p, 2.5])


func _sparkles_step(dt: float) -> void:
	var k := 0
	while k < sparkles.size():
		sparkles[k][1] = float(sparkles[k][1]) - dt
		if float(sparkles[k][1]) <= 0.0:
			(sparkles[k][0] as Node).queue_free()
			sparkles.remove_at(k)
		else:
			k += 1


func _spin_gifts(dt: float) -> void:
	for hs in houses:
		if hs["done"]:
			continue
		var g: Node3D = hs["gift"]
		g.rotation.y += dt * 0.8
		g.position.y = float(hs["h"]) + 9.0 + sin(t_total * 1.6 + float(hs["r"])) * 0.6


## The nearest house still waiting (index), or -1.
func nearest() -> int:
	var best := -1
	var bd := INF
	for i in houses.size():
		if houses[i]["done"]:
			continue
		var c: Vector2 = houses[i]["c"]
		var d := c.distance_squared_to(Vector2(pos.x, pos.z))
		if d < bd:
			bd = d
			best = i
	return best


func _dash_update() -> void:
	var n := nearest()
	var txt := "PRESENTS %d / %d    %s" % [delivered, houses.size(), _clock(time_left)]
	if n >= 0:
		var c: Vector2 = houses[n]["c"]
		txt += "\nNEXT HOUSE %s" % ShipMode.metres(Vector2(pos.x, pos.z).distance_to(c))
		var tgt := Vector3(c.x, float(houses[n]["top"]), c.y)
		var lp := sleigh.to_local(tgt)
		dash_arrow.visible = true
		if lp.length() > 0.1:
			dash_arrow.basis = Basis.looking_at(lp.normalized(), Vector3.UP if absf(lp.normalized().y) < 0.98 else Vector3.BACK)
	else:
		dash_arrow.visible = false
	dash_label.text = txt


# ---------------------------------------------------------------- cameras and the HUD
func follow_camera(p: Vector3) -> void:
	snow_mat.set_shader_parameter("centre", p)


func place_camera(cam: Camera3D, cam_mode: String, dt: float, orbit: Dictionary) -> void:
	var b := Basis(q)
	if not running:
		var oy: float = orbit["yaw"]
		var tgt0 := pos + b * Vector3(0, 0.6, -5.0)
		var cp := tgt0 + Vector3(sin(oy) * 17.0, 4.0, cos(oy) * 17.0)
		cam.global_transform = Transform3D(Basis.looking_at((tgt0 - cp).normalized(), Vector3.UP), cp)
		cam.fov = 60.0
		_after_camera(cam)
		return
	cam.fov = 70.0
	if cam_mode == "cockpit":
		var lk: Vector2 = orbit["look"]
		cam.near = 0.05
		cam.global_transform = Transform3D(b * Basis.from_euler(Vector3(lk.y - 0.12, lk.x, 0)), Transform3D(b, pos) * eye)
	elif cam_mode == "orbit":
		var oy2: float = orbit["yaw"]
		var op: float = orbit["pitch"]
		var od: float = orbit["dist"] * 1.4
		var c0 := pos + b * Vector3(0, 0.5, -5.0)
		var cp2 := c0 + Vector3(sin(oy2) * cos(op) * od, sin(op) * od, cos(oy2) * cos(op) * od)
		cam.global_transform = Transform3D(Basis.looking_at((c0 - cp2).normalized(), Vector3.UP), cp2)
	else:
		# chase: behind and above, so you see Santa, the sleigh and the whole team
		cam.near = 0.2
		if not cam_init:
			cam_q = q
			cam_init = true
		cam_q = cam_q.slerp(q, 1.0 - exp(-dt * 3.5))
		var cb := Basis(cam_q)
		var flat_up := cb.y.lerp(Vector3.UP, 0.6).normalized()
		var cp3 := pos + cb * Vector3(0, 3.6, 11.5)
		var tgt := pos + b * Vector3(0, 0.8, -9.0)
		cam.global_transform = Transform3D(Basis.looking_at((tgt - cp3).normalized(), flat_up), cp3)
	_after_camera(cam)


func _after_camera(cam: Camera3D) -> void:
	var g := terrain.height(cam.global_position.x, cam.global_position.z) + 0.8
	if cam.global_position.y < g:
		cam.global_position.y = g
	snow_mat.set_shader_parameter("centre", cam.global_position)


func hud(ui) -> void:
	ui.l_speed.text = str(int(spd * 3.6))
	ui.l_alt.text = str(int(maxf(agl, 0.0)))
	ui.l_hdg.text = "%d/%d" % [delivered, houses.size()]
	ui.l_vs.text = "TIME LEFT %s  ·  SCORE %d" % [_clock(time_left), score]
	ui.thr_bar.value = thr
	ui.tag_flaps.text = "ON THE SNOW" if on_ground else "FLYING"
	ui.tag_flaps.add_theme_color_override("font_color", Color("#a9acd0"))
	ui.tag_brake.text = "OVER A HOUSE: DROP!" if aim_hit >= 0 else "DROP: %s" % Keys.first("drop")
	ui.tag_brake.add_theme_color_override("font_color", Color("#4cd964") if aim_hit >= 0 else Color("#a9acd0"))
	ui.tag_assist.text = "EASY" if assist else "PRO"
	var n := nearest()
	if n >= 0:
		var c: Vector2 = houses[n]["c"]
		ui.l_gate.text = "Next house: %s" % ShipMode.metres(Vector2(pos.x, pos.z).distance_to(c))
		ui.l_gate_t.text = "%d to go  ·  %s left" % [houses.size() - delivered, _clock(time_left)]
		var hd := float(ShipMode.heading_of(Basis(q)))
		ui.arrow_angle = rad_to_deg(atan2(c.x - pos.x, -(c.y - pos.z))) - hd
	else:
		ui.l_gate.text = "All delivered!"
		ui.l_gate_t.text = ""
		ui.arrow_angle = 0.0
	ui.arrow.queue_redraw()
	var m := msg if msg_t > 0.0 else ""
	ui.set_message(m, m == "PULL UP" or m.begins_with("MIND") or m.begins_with("TURN"))


## Test options (after --, for screenshots): --santa_alt=60 starts in the air that high, flying towards the
## nearest house; --santa_seed=3 picks the same houses every time.
func test_options(a: Dictionary) -> void:
	if a.has("santa_alt"):
		var n := nearest()
		var dir := Vector3(-Basis(q).z)
		if n >= 0:
			var c: Vector2 = houses[n]["c"]
			var back := (Vector2(pos.x, pos.z) - c).normalized()
			pos = Vector3(c.x + back.x * 260.0, 0, c.y + back.y * 260.0)
			dir = Vector3(-back.x, 0, -back.y)
		pos.y = terrain.height(pos.x, pos.z) + float(a["santa_alt"])
		q = Quaternion(Basis.looking_at(dir, Vector3.UP))
		on_ground = false
		spd = 30.0
		vel = dir * spd
		prev_vel = vel
		thr_set = spd / VMAX
		cam_init = false
