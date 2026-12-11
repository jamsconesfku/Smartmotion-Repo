extends SceneTree
## Pictures of Santa's sleigh and the reindeer on their own (not a check; needs a screen, e.g. xvfb-run), quick
## even on a slow computer:
##   xvfb-run godot --path godot --rendering-driver vulkan --script res://tests/shot_sleigh.gd -- --out=/tmp/sleigh
## Options: --only=side,front,seat (which pictures), --size=1600x900. Daylight, so the shapes are easy to see.
var out := "/tmp/sleigh"
var only: Array = []
var cam: Camera3D
var size := Vector2i(1600, 900)


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out = a.substr(6)
		elif a.begins_with("--only="):
			only = Array(a.substr(7).split(","))
		elif a.begins_with("--size="):
			var p := a.substr(7).split("x")
			size = Vector2i(int(p[0]), int(p[1]))
	_run.call_deferred()


func _shot(name: String) -> void:
	if not only.is_empty() and not name in only:
		return
	for i in 4:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_viewport().get_texture().get_image().save_png("%s_%s.png" % [out, name])
	print("saved ", name)


func _look(from: Vector3, at: Vector3, fov := 40.0, near := 0.1) -> void:
	cam.global_transform = Transform3D(Basis.looking_at((at - from).normalized(), Vector3.UP), from)
	cam.fov = fov
	cam.near = near


func _run() -> void:
	root.get_viewport().size = size
	var env := Environment.new()
	var sky := Sky.new()
	var psm := ProceduralSkyMaterial.new()
	psm.sky_top_color = Color(0.32, 0.5, 0.78)
	psm.sky_horizon_color = Color(0.72, 0.8, 0.88)
	psm.ground_bottom_color = Color(0.5, 0.52, 0.55)
	psm.ground_horizon_color = Color(0.8, 0.82, 0.86)
	sky.sky_material = psm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	root.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(deg_to_rad(-42.0), deg_to_rad(-35.0), 0)
	sun.light_energy = 1.2
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 60.0
	root.add_child(sun)
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(400, 400)
	ground.mesh = pm
	ground.material_override = GameMode.mat(Color(0.85, 0.87, 0.9), 0.9)   # snow
	root.add_child(ground)
	cam = Camera3D.new()
	cam.far = 2000.0
	root.add_child(cam)
	var s := SantaSleigh.new()
	s.position = Vector3(0, 0.6, 0)
	root.add_child(s)
	s.set_night(false)
	s.animate(0.8, false, 0.0, 0.0, 0.3)
	_look(Vector3(-9, 3.5, 7), Vector3(0, 0.8, -1), 38.0)
	await _shot("santa")
	_look(Vector3(-24, 5, -7), Vector3(0, 0.6, -7), 45.0)
	await _shot("side")
	_look(Vector3(5, 6, 14), Vector3(0, 0.6, -6), 50.0)
	await _shot("chase")
	_look(Vector3(6, 2.5, -19), Vector3(0, 1.0, -11), 40.0)
	await _shot("front")
	s.set_first_person(true)
	_look(s.position + SantaSleigh.EYE, s.position + SantaSleigh.EYE + Vector3(0, -0.25, -1), 72.0, 0.05)
	await _shot("seat")
	var p := SantaSleigh.present_mesh(Color("#1f6fd1"), 0.6)
	p.position = Vector3(30, 0.3, 0)
	root.add_child(p)
	_look(Vector3(31.2, 1.2, 1.2), Vector3(30, 0.3, 0), 40.0)
	await _shot("present")
	quit()
