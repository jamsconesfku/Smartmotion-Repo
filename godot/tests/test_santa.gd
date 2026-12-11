extends SceneTree
## Santa's sleigh checks (headless):  godot --headless --path godot --script res://tests/test_santa.gd
## Slides down the Duxford runway and takes off, flies at full speed, is kept off the ground in Easy, drops a
## present by itself over a waiting house in Easy, delivers one by hand in Pro, misses on purpose, crashes into
## the ground in Pro, delivers every house (the round ends "Merry Christmas!") and runs out of time.
## Without the map loaded it uses a small made-up village (SantaMode._test_village).
var fails := 0
var got := {}
var thr := 0.0


func check(name: String, ok: bool, info := "") -> void:
	print(("PASS " if ok else "FAIL ") + name + ("  " + info if info != "" else ""))
	if not ok:
		fails += 1


func _initialize() -> void:
	_run.call_deferred()


func inp(pitch := 0.0, drop := false, roll := 0.0) -> Dictionary:
	return {"pitch": pitch, "roll": roll, "yaw": 0.0, "throttle": thr, "fire": false, "boost": false, "drop": drop, "steer": 0.0, "brake": 0.0}


func run(m: SantaMode, secs: float, stick: float, done: Callable, drop := false) -> float:
	var dt := 1.0 / 60.0
	var t := 0.0
	while t < secs:
		if m.thr_set >= 0.0:
			thr = m.thr_set
			m.thr_set = -1.0
		m.step(dt, inp(stick, drop))
		t += dt
		if done.call():
			break
	return t


## Puts the sleigh flying level towards house i from `back` metres away, `up` metres above its roof.
func line_up(m: SantaMode, i: int, back: float, up: float, speed := 25.0) -> void:
	var hs: Dictionary = m.houses[i]
	var c: Vector2 = hs["c"]
	var from := c + Vector2(-1, 0) * back
	m.pos = Vector3(from.x, float(hs["top"]) + up, from.y)
	var dir := Vector3(1, 0, 0)
	m.q = Quaternion(Basis.looking_at(dir, Vector3.UP))
	m.on_ground = false
	m.spd = speed
	m.vel = dir * speed
	m.prev_vel = m.vel
	m.wv = Vector3.ZERO
	thr = speed / SantaMode.VMAX


func _run() -> void:
	var m := SantaMode.new()
	root.add_child(m)
	m.build(null, "low")
	m.finished.connect(func(t: String, _l: String, _x: String, _b: String): got["end"] = t)
	check("finds houses to deliver to", m.candidates.size() >= 6, "%d houses" % m.candidates.size())
	m.seed_override = 5
	m.start()
	check("a round of houses, each with a light beam", m.houses.size() == 6 and (m.houses[0]["beam"] as Node3D).visible, "%d houses" % m.houses.size())
	var spaced := true
	for i in m.houses.size():
		for j in range(i + 1, m.houses.size()):
			if (m.houses[i]["c"] as Vector2).distance_to(m.houses[j]["c"]) < 30.0:
				spaced = false
	check("no two houses on top of each other", spaced)
	var rw := m.terrain.to_runway(m.pos.x, m.pos.z)
	check("starts on the runway, on its runners", m.on_ground and absf(rw.y) < 5.0 and absf(m.pos.y - m.terrain.height(m.pos.x, m.pos.z) - SantaMode.FLOOR_H) < 0.05, "runway %.0f, %.0f" % [rw.x, rw.y])
	# ---- take off (Easy lifts off by itself once fast enough)
	thr = 0.0
	run(m, 1.0, 0.0, func(): return false)
	check("stays put with no power", m.on_ground and m.spd < 0.01)
	thr = 1.0
	var t_off := run(m, 30.0, 0.0, func(): return not m.on_ground)
	check("takes off at about 50 km/h", not m.on_ground and m.spd > SantaMode.LIFT_V, "after %.1f s at %d km/h" % [t_off, int(m.spd * 3.6)])
	run(m, 8.0, 0.25, func(): return false)
	check("climbs away", m.agl > 30.0 and m.spd > 20.0 and not m.crashed, "%.0f m up, %d km/h" % [m.agl, int(m.spd * 3.6)])
	m.q = Quaternion(Vector3.UP, Basis(m.q).get_euler().y)
	run(m, 20.0, 0.0, func(): return false)
	check("flies level at full power (about 200 km/h)", m.spd > 50.0 and m.spd < 60.0 and not m.crashed, "%d km/h" % int(m.spd * 3.6))
	# ---- turning: bank right and the sleigh turns right
	var h0 := ShipMode.heading_of(Basis(m.q))
	var t := 0.0
	while t < 2.0:
		m.step(1.0 / 60.0, inp(0.0, false, 0.6))
		t += 1.0 / 60.0
	var dh := wrapi(ShipMode.heading_of(Basis(m.q)) - h0, -180, 180)
	check("banking right turns right", dh > 10, "%d degrees" % dh)
	# ---- Easy keeps it off the ground: dive at full power
	m.pos.y = m.terrain.height(m.pos.x, m.pos.z) + 60.0
	m.q = Quaternion(Basis.looking_at(Vector3(0.5, -0.7, -0.5).normalized(), Vector3.UP))
	var low := INF
	t = 0.0
	while t < 12.0:
		m.step(1.0 / 60.0, inp(-1.0))
		low = minf(low, m.pos.y - m.terrain.height(m.pos.x, m.pos.z))
		t += 1.0 / 60.0
	check("Easy: diving at the ground doesn't crash (at worst it lands on the snow)", not m.crashed and low > SantaMode.FLOOR_H - 0.05, "lowest %.1f m" % low)
	# ---- Easy drops the present by itself over a waiting house
	line_up(m, 0, 160.0, 14.0)
	run(m, 14.0, 0.0, func(): return m.delivered >= 1)
	check("Easy: flying over a house delivers its present", m.delivered == 1 and m.houses[0]["done"] and (m.houses[0]["lights"] as Node3D).visible, "score %d, %d dropped" % [m.score, m.drops])
	# ---- Pro: nothing happens on its own; the drop button when the ring is green delivers
	m.assist = false
	line_up(m, 1, 160.0, 18.0)
	var d0 := m.drops
	run(m, 10.0, 0.0, func(): return false)
	check("Pro: no present drops by itself", m.drops == d0 and m.delivered == 1)
	line_up(m, 1, 160.0, 18.0)
	var t_aim := run(m, 10.0, 0.0, func(): return m.aim_hit == 1)
	check("Pro: the aim ring turns green over the house", m.aim_hit == 1, "after %.1f s" % t_aim)
	run(m, 0.25, 0.0, func(): return false)   # a moment later, as a person would
	m.drop()
	run(m, 6.0, 0.0, func(): return m.delivered >= 2)
	check("Pro: dropping then delivers it", m.delivered == 2, "score %d (chimneys %d)" % [m.score, m.chimneys])
	# a present dropped far from any house is missed
	var hs2: Dictionary = m.houses[2]
	line_up(m, 2, 900.0, 40.0)
	m.drop()
	run(m, 6.0, 0.0, func(): return false)
	check("a present dropped in a field is missed", m.delivered == 2 and not hs2["done"])
	# ---- Pro: flying into the ground is a crash
	m.q = Quaternion(Basis.looking_at(Vector3(0.3, -0.8, -0.5).normalized(), Vector3.UP))
	run(m, 20.0, 0.0, func(): return got.has("end"))
	check("Pro: flying into the ground crashes", m.crashed and got.get("end", "") == "Crashed", str(got.get("end", "")))
	# ---- a full round, delivered by hand
	got.clear()
	m.assist = true
	m.start()
	m.assist = true
	for i in m.houses.size():
		line_up(m, i, 140.0, 12.0)
		run(m, 12.0, 0.0, func(): return m.houses[i]["done"] or got.has("end"))
	check("every house delivered ends the round", m.delivered == m.houses.size() and got.get("end", "") == "Merry Christmas!", "%d of %d, score %d" % [m.delivered, m.houses.size(), m.score])
	# after the end the sleigh flies on without crashing (Pro too), and nothing ends twice
	got.clear()
	m.assist = false
	thr = 0.0
	run(m, 20.0, -0.4, func(): return got.has("end"))
	check("after the round the sleigh doesn't crash or end again", not got.has("end") and not m.crashed)
	# ---- running out of time
	got.clear()
	m.start()
	m.time_left = 1.0
	run(m, 2.0, 0.0, func(): return got.has("end"))
	check("running out of time ends the round", got.get("end", "") == "The sun's coming up!", str(got.get("end", "")))
	# ---- the telemetry frame for the rig
	var f: Dictionary = m.tel_frame
	check("sends a motion frame", f.get("aircraft", "") == "santa" and f.has("g_felt") and f.has("att"))
	print("santa checks: %d failed" % fails)
	quit(1 if fails > 0 else 0)
