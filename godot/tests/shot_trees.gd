extends SceneTree
## Pictures of the trees on their own (v1.24.0; not a check; needs a screen, e.g. xvfb-run), quick on a slow computer:
##   godot --path godot --rendering-driver vulkan --script res://tests/shot_trees.gd -- --out=/tmp/trees
## Plants a small wood and a hedgerow of the leafy near trees (RealScenery._card_tree_mesh) on flat grass, with the
## lumpy middle-distance tree and the far blob beside them for comparison, and photographs them from the ground and
## from a low aircraft.
var out := "/tmp/trees"
var cam: Camera3D


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out = a.substr(6)
	_run.call_deferred()


func _shot(name: String, from: Vector3, look: Vector3, fov := 55.0) -> void:
	cam.global_transform = Transform3D(Basis.looking_at((look - from).normalized(), Vector3.UP), from)
	cam.fov = fov
	for i in 4:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_viewport().get_texture().get_image().save_png("%s_%s.png" % [out, name])
	print("saved ", name)


func _trees(mesh: Mesh, mat: Material, pts: Array, rng: RandomNumberGenerator) -> void:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = mesh
	mm.instance_count = pts.size()
	for k in pts.size():
		var h := 7.0 + rng.randf() * 10.0
		var w := h * (0.55 + rng.randf() * 0.25)
		mm.set_instance_transform(k, Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(w, h, w)), pts[k] - Vector3(0, 0.3, 0)))
		mm.set_instance_color(k, Color(0.16, 0.27, 0.10).lerp(Color(0.30, 0.40, 0.15), rng.randf()).lerp(Color(0.36, 0.34, 0.16), rng.randf() * 0.25).srgb_to_linear())
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	if mat != null:
		mmi.material_override = mat
	root.add_child(mmi)


func _run() -> void:
	root.get_viewport().size = Vector2i(1280, 720)
	root.get_viewport().msaa_3d = Viewport.MSAA_4X
	var env := Environment.new()
	var sky := Sky.new()
	var psm := ProceduralSkyMaterial.new()
	psm.sky_top_color = Color(0.32, 0.5, 0.78)
	psm.sky_horizon_color = Color(0.72, 0.8, 0.88)
	psm.ground_bottom_color = Color(0.2, 0.22, 0.18)
	psm.ground_horizon_color = Color(0.55, 0.6, 0.55)
	sky.sky_material = psm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ssao_enabled = true
	var we := WorldEnvironment.new()
	we.environment = env
	root.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(deg_to_rad(-38.0), deg_to_rad(-140.0), 0)
	sun.light_energy = 1.3
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 400.0
	root.add_child(sun)
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(2000, 2000)
	ground.mesh = pm
	var gm := StandardMaterial3D.new()
	gm.albedo_color = Color(0.2, 0.28, 0.1)
	gm.roughness = 0.95
	ground.material_override = gm
	root.add_child(ground)
	var sc := RealScenery.new()
	sc.tree_mat = ShaderMaterial.new()
	sc.tree_mat.shader = load("res://shaders/tree.gdshader")
	sc.leaf_mat = ShaderMaterial.new()
	sc.leaf_mat.shader = load("res://shaders/tree_leaf.gdshader")
	sc.leaf_mat.set_shader_parameter("leaves", load("res://assets/textures/leaves_col.png"))
	var leafy := sc._card_tree_mesh()
	var lumpy := sc._leafy_mesh(true)
	var blob := sc._leafy_mesh(false)
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	# a wood of leafy trees, a hedgerow of them, and rows of the other two levels behind
	var wood: Array = []
	for i in 60:
		wood.append(Vector3(rng.randf_range(-60, 60), 0, rng.randf_range(-140, -40)))
	for i in 14:
		wood.append(Vector3(-90 + i * 13.0 + rng.randf_range(-3, 3), 0, -10 + rng.randf_range(-1, 1)))
	_trees(leafy, null, wood, rng)
	var mid: Array = []
	var far: Array = []
	for i in 10:
		mid.append(Vector3(90 + i * 12.0, 0, -60))
		far.append(Vector3(90 + i * 12.0, 0, -100))
	_trees(lumpy, sc.tree_mat, mid, rng)
	_trees(blob, sc.tree_mat, far, rng)
	cam = Camera3D.new()
	cam.far = 5000.0
	root.add_child(cam)
	cam.current = true
	await _shot("ground", Vector3(0, 1.7, 30), Vector3(0, 6, -40), 60.0)
	await _shot("close", Vector3(-30, 3, 6), Vector3(-30, 7, -10), 60.0)
	await _shot("air", Vector3(-20, 60, 110), Vector3(30, 0, -60), 55.0)
	await _shot("compare", Vector3(110, 8, 10), Vector3(140, 6, -80), 50.0)
	sc.free()
	quit()
