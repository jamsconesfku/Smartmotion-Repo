extends Node
## SmartMotion Flight (native): game controller. Input, cameras, flight, gate run, VR (OpenXR) and the rig link.
## The games share it: Flight (Duxford, this file), Racing (race_mode.gd), Space (space_mode.gd, and since
## v1.16.0 ship_earth_mode.gd for the spaceship over Duxford), the roller coaster (coaster_mode.gd) and, since
## v1.28.0, Santa's sleigh delivering presents round the villages at night (santa_mode.gd).

const APP_VERSION := "1.28.0"
## v1.17.1: how far the camera draws: 600 km, past the real horizon even at 20 km up (it was 40 km, so the
## ground stopped at an edge that moved as you climbed)
const VIEW_FAR := 600000.0
const KT := 1.94384
const FT := 3.28084
const FPM := 196.85

var world: World
var ui: GameUI
var cam: Camera3D
var plane: AircraftModel
var planes := {}   # aircraft key -> AircraftModel, built once and kept (see _mount_plane)
var fm: FlightModel
var synth: Synth
var tel := Telemetry.new()
var mcomp := MotionComp.new()   # VR: cancels out the rig's movement (seat position from SmartMotion Motion)
var vr_base := Vector3.ZERO      # VR origin position set by recentring
var vr_pivot := Vector3(0, 0.6, 0)  # rig's centre of rotation in the headset's room space
var state := "loading"
var paused := false
var cam_mode := "chase"
var inp := {"pitch": 0.0, "roll": 0.0, "yaw": 0.0, "throttle": 0.0, "brake": 0.0, "flaps": 0.0, "trim": 0.0}
var throttle := 0.0
var flaps_idx := 0
var trim := 0.0
var kb := {"pitch": 0.0, "roll": 0.0, "yaw": 0.0}
var gate := {"next": 0, "t": 0.0, "done": false, "active": false}
var look := Vector2.ZERO
var orbit_yaw := 0.6
var orbit_pitch := 0.25
var orbit_dist := 16.0
var cam_q := Quaternion.IDENTITY
var cam_init := false
var run_time := 0.0
var instr_t := 0.0
var rmb := false
var args := {}
var shot_timer := -1.0
var frame_count := 0
var quality := "high"
var ultra := false

# VR
var vr_active := false
var on_stand := false     # v1.20.0: at the menus you stand beside the vehicle (in VR), not in its seat
var vr_stand: Node3D      # where you stand in VR while choosing what to do
var cap_ctrl := false     # Change keys: Ctrl went down, waiting to see if another key follows (Ctrl + key)
var xr_origin: XROrigin3D
var xr_cam: XRCamera3D
var xr_left: XRController3D
var xr_right: XRController3D
var vr_label: Label3D
var vr_frames := 0
var vr_edge := {}
var focus_hint_t := 0.0
var vr_menu: Node3D
var vr_menu_lines: Array = []
var vr_menu_title: Label3D
var vr_menu_idx := 0
var vr_warn := false
var hand_l: VRHand
var hand_r: VRHand
var hand_on := {"l": 0.0, "r": 0.0}     # 0 = following the controller, 1 = holding the throttle / stick
var vr_scale := 1.0                      # VR picture resolution (lowered automatically if the graphics card falls behind)
var gpu_acc := {"sum": 0.0, "n": 0, "t": 0.0, "calm": 0}

# games other than Flight (built the first time they're chosen)
var game := "flight"
var modes := {}
var mode: GameMode = null
var activating := false
var vr_panel: VRPanel
var space_thr := 0.5
var point_k := {"l": 0.0, "r": 0.0}     # VR hands: 1 = pointing a finger (at the spaceship's buttons)
var fader: MeshInstance3D               # fades the whole view (spaceship: going between Earth and space)
var fader_vr: MeshInstance3D
var mkb := {"steer": 0.0}
var learning := ""
# what each simulator set-up's controls are, for "Set up controls": [action, name, what to do]
const RIG_ACTIONS := {
	"stick": [["roll", "Stick left / right", "Push the stick fully to the RIGHT"], ["pitch", "Stick forward / back", "Pull the stick fully BACK towards you"],
		["throttle", "Throttle lever", "Push the throttle fully FORWARD"], ["rudder", "Rudder pedals or stick twist (optional)", "Push the RIGHT pedal (or twist the stick RIGHT)"],
		["fire", "Fire button (Space game)", "Press the fire button"],
		["pause_btn", "Pause button (optional)", "Press the button you want for PAUSE"],
		["restart_btn", "Restart button (optional)", "Press the button you want for RESTART"],
		["camera_btn", "Change view button (optional; in VR it recentres)", "Press the button you want for CHANGE VIEW"]],
	"wheel": [["steer", "Steering wheel", "Turn the wheel to the RIGHT (about a quarter turn)"], ["accel", "Accelerator pedal", "Press the accelerator all the way down"],
		["brake", "Brake pedal", "Press the brake all the way down"],
		["pause_btn", "Pause button (optional)", "Press the button you want for PAUSE"],
		["restart_btn", "Restart button (optional)", "Press the button you want for RESTART"],
		["camera_btn", "Change view button (optional; in VR it recentres)", "Press the button you want for CHANGE VIEW"]],
}
## v1.22.0: the optional buttons in both lists above (Pause, Restart, Change view): learned control -> action
const RIG_BUTTON_ACTION := {"pause_btn": "pause", "restart_btn": "restart", "camera_btn": "camera"}
const BIPOLAR := ["roll", "pitch", "rudder", "steer"]

# frame timing (diagnostics log): how smooth the game is running
var perf := {"n": 0, "sum": 0.0, "worst": 0.0, "late": 0, "last": 0, "t": 0.0, "fm": 0.0, "world": 0.0, "instr": 0.0, "fps": 0.0, "late_pc": 0.0, "gpu": 0.0}


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.lstrip("-").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else "1"
	Diag.start(not args.has("xr"))
	Diag.write("SmartMotion Flight native v%s started" % APP_VERSION)
	if _vr_on_directx() or _vr_ready_restart():
		return
	var saved_keys = Settings.get_value("binds")
	Keys.over = saved_keys if saved_keys is Dictionary else {}
	# v1.18.0: the game always opens on Flight (the Flight tab), unless the simulator's set-up has no Flight (a
	# steering wheel or the hands-free ride), or the game restarted itself in VR from the menu ("--go": it keeps
	# the chosen game then)
	if not args.has("go"):
		var allowed: Array = GameUI.RIG_GAMES.get(str(Settings.get_value("rig")), GameUI.RIG_GAMES["all"])
		Settings.data["game"] = "flight" if "flight" in allowed else allowed[0]
	for k in ["aircraft", "start", "mode", "tod", "wind", "game", "race", "space_start", "space_game", "santa_round"]:
		if args.has(k):
			Settings.data[k] = args[k]
	if args.has("assist"):
		Settings.data["assist"] = args["assist"] == "true" or args["assist"] == "1"
	if args.has("q"):
		Settings.data["quality"] = args["q"]
	if args.has("clouds"):
		Settings.data["clouds3d"] = args["clouds"] != "off" and args["clouds"] != "false"
	if args.has("view"):
		Settings.data["view"] = args["view"]
	for k in ["aa", "weather", "brightness"]:
		if args.has(k):
			Settings.data[k] = args[k]
	if args.has("grass"):
		Settings.data["grass"] = args["grass"] != "off" and args["grass"] != "false"
	# "ultra" is "high" plus extras (World.ultra, RealScenery.ultra): the rest of the code treats it as high
	ultra = str(Settings.get_value("quality")) == "ultra"
	quality = "high" if ultra else str(Settings.get_value("quality"))
	_apply_window()
	_apply_render()
	cam = Camera3D.new()
	cam.far = VIEW_FAR
	cam.near = 0.4
	cam.fov = 68.0
	add_child(cam)
	cam.current = true
	world = World.new()
	add_child(world)
	synth = Synth.new()
	add_child(synth)
	ui = GameUI.new()
	add_child(ui)
	await get_tree().process_frame
	if args.has("test_panel"):
		await _test_panel()
		return
	if args.has("ui_shot"):
		await _ui_shot(str(args["ui_shot"]))
		return
	ui.fly_pressed.connect(_on_fly)
	ui.resume_pressed.connect(func(): _pause(false))
	ui.restart_pressed.connect(start_game)
	ui.vr_action.connect(_on_vr_action)
	ui.learn_pressed.connect(_learn)
	ui.invert_toggled.connect(_set_invert)
	ui.binds_changed.connect(func():
		Settings.set_value("binds", Keys.over)
		_refresh_help())
	_refresh_controls_sheet()
	ui.menu_pressed.connect(to_menu)
	ui.setting_changed.connect(_on_setting)
	ui.diag_pressed.connect(_copy_diag)
	var gpu := RenderingServer.get_video_adapter_name()
	ui.set_gpu_text("Graphics: %s  ·  %s  ·  F11 for full screen. If that isn't your NVIDIA/AMD card, set Windows Graphics Settings to High performance for this app." % [gpu, RenderingServer.get_current_rendering_method()])
	Diag.snapshot()
	_start_flypt()   # before the world loads, so Mover connects straight away
	world.ultra = ultra
	world.view = str(Settings.get_value("view"))
	world.clouds_on = bool(Settings.get_value("clouds3d"))
	world.weather = str(Settings.get_value("weather"))
	world.grass_on = bool(Settings.get_value("grass"))
	world.set_brightness(str(Settings.get_value("brightness")))
	await world.build(ui.set_progress, quality, str(Settings.get_value("tod")))
	for g in ["race", "coaster"]:
		await _build_mode(g)   # part of the same world: built now so you can fly over them
		(modes[g] as GameMode).showcase()
		(modes[g] as GameMode).visible = true
	if Settings.get_value("tel"):
		tel.start(str(Settings.get_value("tel_host")), int(Settings.get_value("tel_port")))
	mcomp.start()
	ui.vr_btn.visible = XRServer.find_interface("OpenXR") != null
	to_menu()
	if not args.has("vr"):
		_vr_idle_set(true)   # VR ready in the background (v1.22.0): the headset waits until Ctrl+Tab
	if args.has("stand_test"):
		# test option: where VR puts you at the menus (on the ground beside the vehicle, facing it); prints and quits
		await get_tree().process_frame
		_place_stand()
		var sp := vr_stand.global_position
		var vp: Vector3 = (mode.vehicle if mode != null else plane).global_position
		var to_v := (Vector3(vp.x, sp.y, vp.z) - sp).normalized()
		var ok := sp.y - world.terrain.height(sp.x, sp.z) > 1.5 and sp.y - world.terrain.height(sp.x, sp.z) < 1.8 and (-vr_stand.global_basis.z).dot(to_v) > 0.99 and Vector2(vp.x - sp.x, vp.z - sp.z).length() < 15.0
		print("%s VR stand: %.1f m from the %s, eye %.2f m above the ground, facing it %.3f" % ["PASS" if ok else "FAIL", Vector2(vp.x - sp.x, vp.z - sp.z).length(), game, sp.y - world.terrain.height(sp.x, sp.z), (-vr_stand.global_basis.z).dot(to_v)])
		get_tree().quit(0 if ok else 1)
		return
	if args.has("auto") or (args.has("vr") and args.has("go")):
		# straight into the game (test option, or the game restarted itself in VR from the menu)
		await get_tree().create_timer(0.3).timeout
		await _on_fly(args.has("vr"))
	else:
		# first screen: how is the simulator set up today?
		if args.has("vr"):
			await get_tree().create_timer(0.3).timeout
			await _start_vr()
		ui.show_lobby()
		Diag.write("set-up screen shown")
		if vr_active:
			_panel_show(true)
	if args.has("telemetry"):
		var hp: PackedStringArray = str(args["telemetry"]).split(":")
		Settings.data["tel"] = true
		tel.start(hp[0], int(hp[1]))
	if args.has("sheet"):
		await get_tree().create_timer(0.5).timeout
		ui.open_sheet({"settings": ui.settings_sheet, "help": ui.help_sheet, "pause": ui.pause_sheet}[str(args["sheet"])])
	if args.has("tel_dump"):
		# test option --tel_dump=file.csv [--quit_after=secs] [--stunt]: records what FlyPT Mover would read, every frame
		tel.xp.dump = FileAccess.open(str(args["tel_dump"]), FileAccess.WRITE)
		tel.xp.dump.store_line("t,theta,phi,psi,P,Q,R,g_nrml,g_axil,g_side,ax,ay,az,gs,on_ground,paused")
	if args.has("quit_after"):
		get_tree().create_timer(float(args["quit_after"]), true, false, true).timeout.connect(func():
			if tel.xp.dump != null:
				tel.xp.dump.close()
			get_tree().quit())
	if args.has("key_test"):
		_key_test()
	if args.has("switch_test"):
		_switch_test()
	if args.has("orbit_dist"):
		orbit_dist = float(args["orbit_dist"])
	if args.has("orbit_yaw"):
		orbit_yaw = deg_to_rad(float(args["orbit_yaw"]))
	if args.has("orbit_pitch"):
		orbit_pitch = deg_to_rad(float(args["orbit_pitch"]))
	if args.has("cam"):
		cam_mode = args["cam"]
		_apply_view()
	if args.has("look"):   # test option: --look=yaw,pitch in degrees for the cockpit camera
		var lp: PackedStringArray = str(args["look"]).split(",")
		look = Vector2(deg_to_rad(float(lp[0])), deg_to_rad(float(lp[1])))
	if args.has("shot"):
		shot_timer = float(args.get("shot_after", "6"))
		Diag.write("screenshot in %.0f s" % shot_timer)


func _start_flypt() -> void:
	if Settings.get_value("flypt"):
		tel.xp.start(int(Settings.get_value("flypt_port")), "127.0.0.1", int(Settings.get_value("flypt_out")))
	else:
		tel.xp.stop()


func _apply_window() -> void:
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if Settings.get_value("fullscreen") else DisplayServer.WINDOW_MODE_WINDOWED)
	if not vr_active:
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if Settings.get_value("vsync") else DisplayServer.VSYNC_DISABLED)


## Anti-aliasing and render resolution (setting "aa"), and the per-preset picture options (v1.14.0).
## TAA: the old default (TAA plus MSAA). FSR 2: AMD's upscaler (works on any card) used either as
## anti-aliasing at full resolution (smoothest) or to draw at a lower resolution and sharpen it back up
## (faster: more frames for the same picture). SMAA: sharp edges without TAA's softness, but more shimmer.
## VR sets its own (MSAA, no TAA or FSR) in _start_vr.
func _apply_render() -> void:
	var vp := get_viewport()
	vp.use_debanding = true   # no stepped bands in the smooth sky
	vp.anisotropic_filtering_level = Viewport.ANISOTROPY_16X if quality == "high" else Viewport.ANISOTROPY_4X
	vp.mesh_lod_threshold = 0.6 if ultra else 1.0
	if vr_active:
		return
	var msaa: int = {"low": Viewport.MSAA_DISABLED, "medium": Viewport.MSAA_2X, "high": Viewport.MSAA_4X}.get(quality, Viewport.MSAA_2X)
	var aa := str(Settings.get_value("aa"))
	var fplus := RenderingServer.get_current_rendering_method() == "forward_plus"
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	if fplus and aa.begins_with("fsr"):
		vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2
		vp.scaling_3d_scale = {"fsr_native": 1.0, "fsr_quality": 0.67, "fsr_balanced": 0.59, "fsr_perf": 0.5}.get(aa, 1.0)
		vp.fsr_sharpness = 0.25 if aa == "fsr_native" else 0.4   # 0 = sharpest
		vp.use_taa = false
		vp.msaa_3d = Viewport.MSAA_DISABLED
	else:
		vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR
		vp.scaling_3d_scale = 1.0
		vp.use_taa = aa != "smaa"
		vp.msaa_3d = msaa
		if aa == "smaa":
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_SMAA


# ------------------------------------------------------------ settings and menu
func _on_setting(key: String, value) -> void:
	Settings.set_value(key, value)
	match key:
		"aircraft":
			if state == "menu" and game == "flight":
				showcase()
		"rig":
			ui.set_rig(str(value))
			_refresh_controls_sheet()
			var allowed: Array = GameUI.RIG_GAMES.get(str(value), GameUI.RIG_GAMES["all"])
			Diag.write("Simulator set up for: %s" % str(value))
			if not str(Settings.get_value("game")) in allowed:
				ui.set_seg("game", allowed[0])
				await _on_setting("game", allowed[0])
			if vr_active:
				_panel_show(true)
		"game", "space_start":
			ui.set_game(str(Settings.get_value("game")))
			if state == "menu":
				await showcase()
				if vr_active:
					_panel_show(true)
		"tod":
			_look_key = ""
			if mode == null or mode.world_look().is_empty():
				world.set_time_of_day(str(value))
			if modes.has("race"):
				(modes["race"] as RaceMode).set_time_of_day(str(value))
		"fullscreen":
			_apply_window()
		"flypt", "flypt_port", "flypt_out":
			_start_flypt()
		"tel", "tel_host", "tel_port":
			if Settings.get_value("tel"):
				tel.start(str(Settings.get_value("tel_host")), int(Settings.get_value("tel_port")))
			else:
				tel.stop()
		"quality", "view":
			ui.toast("This changes next time you start the game", 3.0)
		"clouds3d":
			world.set_clouds(bool(value))
		"aa":
			_apply_render()
		"vsync":
			_apply_window()
		"weather":
			world.set_weather(str(value))
		"brightness":
			world.set_brightness(str(value))
		"grass":
			world.set_grass(bool(value))
		"show_fps":
			ui.show_fps(bool(value))
		"help_overlay":
			_refresh_help()
			if state == "fly" and not paused:
				_toast("Controls shown" if bool(value) else "Controls hidden (%s shows them)" % Keys.first("help"))


func _on_fly(vr: bool) -> void:
	Diag.write("CLICK: %s" % ("Fly in VR" if vr else "Fly"))
	if vr and not vr_active and not await _start_vr():
		Diag.write("VR did not start")
		return
	start_game()


func start_game() -> void:
	if on_stand:
		on_stand = false   # off the stand and into the seat
		vr_frames = 0      # recentres in the seat a few frames later
	if str(Settings.get_value("game")) == "flight":
		start_flight()
	else:
		await start_mode()
	_attach_rig()


func _on_vr_action(what: String) -> void:
	Diag.write("CLICK: VR %s" % what)
	match what:
		"recentre":
			_recentre_vr()
		"hz":
			var rates := _vr_rates()
			if rates.size() > 1:
				var cur := _vr_hz()
				var nxt: float = rates[0]
				for r in rates:
					if float(r) > cur + 1.0:
						nxt = float(r)
						break
				_on_setting("vr_hz", nxt)
				_apply_vr_hz()
			ui.set_vr(vr_active, _vr_hz_label())
		"exit":
			_stop_vr()
			to_menu()


func _copy_diag() -> void:
	Diag.write("CLICK: Copy diagnostics")
	Diag.snapshot()
	DisplayServer.clipboard_set(Diag.full_text())
	ui.set_vr_note("Diagnostics copied. Paste them into the chat (Ctrl+V). They are also saved in: " + Diag.log_path())


## v1.19.4: Virtual Desktop's own VR route (VirtualDesktopXR) is built on DirectX. With the game drawing through
## Vulkan it crashed while laying out the ground on Sam's RTX 4090 PC (18 Nov 2026), so when VR goes through
## Virtual Desktop the game draws with DirectX 12 instead. The VR .bat starts it that way; if the game was started
## in VR some other way, it restarts itself once on DirectX 12 here, before the world loads. "--d3d12_tried" stops
## a second restart (if DirectX 12 can't start, Godot falls back to Vulkan); "--keep_vulkan" turns this off.
func _vr_on_directx() -> bool:
	if OS.get_name() != "Windows" or not args.has("xr") or args.has("d3d12_tried") or args.has("keep_vulkan"):
		return false
	if RenderingServer.get_current_rendering_driver_name() != "vulkan":
		return false
	var xr := XRServer.find_interface("OpenXR")
	if xr == null or not xr.is_initialized():
		return false
	var runtime := str(xr.get_system_info().get("XRRuntimeName", ""))
	if not _is_virtual_desktop(runtime):
		return false
	var restart := ["--rendering-driver", "d3d12", "--xr-mode", "on", "--"]
	for u in OS.get_cmdline_user_args():
		restart.append(u)
	restart.append("--d3d12_tried")
	Diag.write("VR runs through %s (built on DirectX): restarting the game on DirectX 12 %s" % [runtime, str(restart)])
	# nothing is built yet: don't run a frame on it before the quit
	set_process(false)
	set_process_input(false)
	set_process_unhandled_input(false)
	xr.uninitialize()   # hand the headset back before the new copy asks for it
	var pid := OS.create_process(OS.get_executable_path(), restart)
	Diag.write("restarted on DirectX 12: new process id %d" % pid)
	get_tree().quit()
	return true


func _is_virtual_desktop(runtime: String) -> bool:
	return runtime.to_lower().replace(" ", "").contains("virtualdesktop")


func _xr_mode_flag() -> bool:
	# true when this run was started in VR mode (by the VR .bat file or by the game's own restart);
	# the marker stops the game from restarting itself more than once
	return args.has("xr")


## Switches the scene to a game: "flight" shows the Duxford world; "race" and "space" build their own world
## the first time (a few seconds) and hide Duxford while they run.
func _activate(g: String) -> void:
	while activating:
		await get_tree().process_frame   # already being built (e.g. chosen and started at once)
	if g != "flight" and not modes.has(g):
		await _build_mode(g)
	_set_fade(Color(0, 0, 0, 0))
	if g != game:
		Diag.write("switch: %s -> %s (vr %s)" % [game, g, str(vr_active)])   # if it ever crashes, the log shows where
	var old_own := mode != null and not mode.uses_world()                       # leaving the space world?
	var new_own := g != "flight" and not (modes[g] as GameMode).uses_world()   # going into it?
	game = g
	world.grass_allowed = g == "flight"   # the racing car and the coaster station would have grass through them
	if mode != null:
		mode.visible = false
		if mode.running:
			mode.showcase()   # park it (cars on the grid, the train in the station)
		mode.running = false
	var show_world := true
	var want_env: Environment = null
	if g == "flight":
		mode = null
		cam.far = VIEW_FAR
		synth.set_profile("plane")
	else:
		mode = modes[g]
		mode.visible = true
		show_world = mode.uses_world()
		want_env = null if mode.uses_world() else mode.env
		cam.far = mode.camera_far()
		synth.set_profile({"race": "race", "space": "space", "ship_earth": "space", "santa": "santa"}.get(g, "ride"))
		mode.set_vr(vr_active)
	if plane != null and g != "flight":
		plane.set_active(false)   # the aircraft is only on the runway in Flight (the spaceship starts there)
	_apply_world_look()
	if xr_cam != null:
		xr_cam.far = cam.far
	_attach_rig()
	if old_own != new_own:
		# v1.18.0 (crash going from Space to Flight): between the space world and Duxford, change one thing a
		# frame behind a moment of black (hide the old world, then swap the sky, then show the new world),
		# instead of all of it at once; each step is logged, so if it ever crashes the log shows which
		_cross_worlds(g, show_world, want_env)
	else:
		world.visible = show_world
		_set_env(want_env)
		_parked_visibility()


## The Duxford world's time of day and snow: the menu's choice, unless the game has its own (v1.28.0: Santa's
## sleigh flies on a snowy night). Only changed when it differs, as the sky's reflections are redrawn each time.
var _look_key := ""
func _apply_world_look() -> void:
	var look: Dictionary = mode.world_look() if mode != null else {}
	var tod := str(look.get("tod", Settings.get_value("tod")))
	var snow := float(look.get("snow", 0.0))
	var key := "%s|%.2f" % [tod, snow]
	if key == _look_key:
		return
	_look_key = key
	world.set_time_of_day(tod)
	world.set_snow(snow)


func _set_env(e: Environment) -> void:
	cam.environment = e
	if xr_cam != null:
		xr_cam.environment = e


## The circuit and the coaster are part of the Duxford world: they stay there (parked) in the other games.
func _parked_visibility() -> void:
	for k in modes:
		var om: GameMode = modes[k]
		if om != mode:
			om.visible = om.parked_in_world() and world.visible


func _cross_worlds(g: String, show_world: bool, want_env: Environment) -> void:
	_set_fade(Color(0, 0, 0, 1))
	world.visible = false
	_parked_visibility()
	Diag.write("switch: worlds 1/3 (old world hidden)")
	await get_tree().process_frame
	await get_tree().process_frame
	if game != g:
		return
	_set_env(want_env)
	Diag.write("switch: worlds 2/3 (sky changed)")
	await get_tree().process_frame
	await get_tree().process_frame
	if game != g:
		return
	world.visible = show_world
	_parked_visibility()
	Diag.write("switch: worlds 3/3 (%s shown)" % ("Duxford" if show_world else "space"))
	await get_tree().process_frame
	if game == g:
		_set_fade(Color(0, 0, 0, 0))


## Builds a game's world (once). Racing and the coaster are built while the game loads, so they are in the
## Duxford world from the start (you can fly over them).
func _build_mode(g: String) -> void:
	if modes.has(g) or activating:
		return
	activating = true
	Diag.write("Building the %s game" % g)
	var was_menu := ui.menu.visible
	ui.show_loading()
	ui.set_progress(0.4, {"race": "Building the racing circuit", "space": "Painting the planets and building the space station", "ship_earth": "Getting the spaceship ready", "coaster": "Building the roller coaster", "santa": "Harnessing the reindeer"}.get(g, "Building"))
	await get_tree().process_frame
	await get_tree().process_frame
	var t0 := Time.get_ticks_msec()
	var m: GameMode
	match g:
		"race":
			m = RaceMode.new()
		"space":
			m = SpaceMode.new()
		"ship_earth":
			m = ShipEarthMode.new()
		"santa":
			m = SantaMode.new()
		_:
			m = CoasterMode.new()
	m.visible = false
	add_child(m)
	await m.build(world, quality)
	Diag.write("%s built in %.1f s" % [g, (Time.get_ticks_msec() - t0) / 1000.0])
	m.finished.connect(end_flight)
	m.toast.connect(func(t: String, secs: float): _toast(t, secs))
	if m is SantaMode:
		(m as SantaMode).sfx.connect(synth.blip)
	if m is ShipMode:
		(m as ShipMode).sfx.connect(synth.blip)
		(m as ShipMode).transfer.connect(_on_transfer)
	modes[g] = m
	activating = false
	ui.loading.visible = false
	if was_menu or state == "menu":
		ui.show_menu()


## In VR the headset's origin rides in the vehicle (aircraft, car or ship).
func _attach_rig() -> void:
	if not vr_active or xr_origin == null:
		return
	var p: Node3D = mode.vehicle if mode != null else plane
	if on_stand:
		_place_stand()
		p = vr_stand
	if p == null:
		return
	if xr_origin.get_parent() != p:
		if xr_origin.get_parent() != null:
			xr_origin.get_parent().remove_child(xr_origin)
		p.add_child(xr_origin)
		vr_frames = 0   # recentres in the new seat a few frames later


func _eye() -> Vector3:
	if on_stand and vr_active:
		return Vector3.ZERO   # standing at the menus: the stand is at eye height
	if mode != null:
		return mode.eye
	return plane.eye if plane != null else Vector3.ZERO


## The game key for what the menu has chosen: Space starts in space ("space") or on Earth ("ship_earth").
func _mode_key() -> String:
	var g := str(Settings.get_value("game"))
	if g == "space" and str(Settings.get_value("space_start")) == "earth":
		return "ship_earth"
	return g


## The spaceship flew up out of the air, or down into it: carry on in the other world (v1.16.0).
func _on_transfer(to: String, c: Dictionary) -> void:
	if state != "fly" or not modes.has(to):
		return
	Diag.write("spaceship: %s -> %s" % [game, to])
	await _activate(to)
	mode.set_cockpit(cam_mode == "cockpit" or vr_active)
	(mode as ShipMode).arrive(c)
	cam_init = false
	ui.set_hud_kind(mode.hud_kind())


func start_mode() -> void:
	var g := _mode_key()
	if g == "space" or g == "ship_earth":
		# both halves of the spaceship game are ready before you start, so you can fly between them
		for k in ["space", "ship_earth"]:
			if not modes.has(k):
				await _build_mode(k)
	if mode == null or game != g:
		await _activate(g)
	if mode == null:
		return
	cam_mode = mode.camera_modes()[0]   # chase view (racing, space); the rider's view on the coaster
	if args.has("cam") and str(args["cam"]) in mode.camera_modes():
		cam_mode = str(args["cam"])   # test option (screenshots from the seat)
	cam_init = false
	space_thr = mode.start_throttle()
	mkb = {"steer": 0.0}
	mode.set_cockpit(cam_mode == "cockpit" or vr_active)
	if mode is SantaMode and args.has("santa_seed"):
		(mode as SantaMode).seed_override = int(args["santa_seed"])   # test option: the same houses every time
	mode.start()
	state = "fly"
	paused = false
	_vr_menu_show(false, "")
	_vr_text("")
	ui.show_hud()
	_refresh_help()
	ui.show_pause(false)
	ui.adi.visible = false
	ui.set_corner_boxes(true)
	ui.set_hud_kind(mode.hud_kind())
	ui.set_message("", false)
	Diag.write("started %s" % g)
	if mode is ShipMode:
		(mode as ShipMode).test_options(args)
	if mode is SantaMode:
		(mode as SantaMode).test_options(args)


func showcase() -> void:
	state = "menu"
	paused = false
	var g := _mode_key()
	if g != "flight":
		await _activate(g)
		if mode != null:
			mode.showcase()
			mode.set_cockpit(vr_active and not on_stand)
		_attach_rig()
		return
	_activate("flight")
	world.wind = Vector3.ZERO
	fm = FlightModel.new(str(Settings.get_value("aircraft")), world.terrain)
	var xz := world.terrain.from_runway(-Terrain.RW_LEN / 2.0 + 70.0, 0.0)
	fm.reset({"x": xz.x, "z": xz.y, "heading": Terrain.RW_HEADING_DEG})
	_mount_plane()
	cam_mode = "chase"
	_apply_view()
	world.set_gates(false, 0)
	_place_plane(0.0)
	_attach_rig()   # in VR: the stand beside the aircraft, now it is in place


func to_menu() -> void:
	on_stand = true
	ui.hide_sheets()
	ui.show_menu()
	ui.show_pause(false)
	ui.set_game(str(Settings.get_value("game")))
	await showcase()
	if vr_active:
		_panel_show(true)   # in VR the menu floats in front of you; you stay in the headset


## Puts the chosen aircraft on the runway. Each aircraft is built the first time it's chosen and then kept
## (parked and hidden when not in use), never freed: see AircraftModel.set_active (v1.14.1, crash fix).
func _mount_plane() -> void:
	var key := str(Settings.get_value("aircraft"))
	if not planes.has(key):
		var p := AircraftModel.new()
		p.build(key, world.logo if key == "trainer" else world.logo_dark)
		VehicleLook.apply(p, "aircraft")   # v1.17.0: panel seams and rivets, real metal, leather seats, clearer canopy
		add_child(p)
		planes[key] = p
	for k in planes:
		if k != key:
			(planes[k] as AircraftModel).set_active(false)
	plane = planes[key]
	plane.set_active(true)
	_attach_rig()


func _apply_view() -> void:
	var cp := cam_mode == "cockpit" or (vr_active and not on_stand)
	if mode != null:
		mode.set_cockpit(cp)
		return
	if plane != null:
		plane.set_cockpit_view(cp)
	if ui != null and ui.adi != null:
		ui.adi.visible = not cp
		ui.set_corner_boxes(not (cp and plane != null and plane.bulldog != null))


func _place_plane(dt: float) -> void:
	plane.ctl = {"pitch": inp["pitch"], "roll": inp["roll"], "yaw": inp["yaw"], "throttle": throttle, "flaps": flaps_idx / 2.0, "flaps_pos": fm.flaps, "trim": trim}
	plane.position = fm.pos
	plane.quaternion = fm.q
	plane.update_visuals(fm.surf, fm.engine, dt, fm.ias)


# ------------------------------------------------------------ flight set-up
func _start_pose() -> Dictionary:
	var spec: Dictionary = FlightModel.SPECS[str(Settings.get_value("aircraft"))]
	if Settings.get_value("mode") == "gates":
		var xz := world.terrain.from_runway(-500.0, 0.0)
		var g: Array = Terrain.GATES[0]
		var hd := fposmod(rad_to_deg(atan2(g[0] - xz.x, -(g[1] - xz.y))), 360.0)
		return {"x": xz.x, "z": xz.y, "heading": hd, "airborne": true, "agl": 140.0, "speed": spec["cruise"], "throttle": spec["cruiseThrottle"]}
	if args.has("at"):
		# test option --at=x,z,heading,height: start in the air there (screenshots of the world)
		var a: PackedStringArray = str(args["at"]).split(",")
		return {"x": float(a[0]), "z": float(a[1]), "heading": float(a[2]), "airborne": true, "agl": float(a[3]), "speed": spec["cruise"], "throttle": spec["cruiseThrottle"]}
	if Settings.get_value("start") == "air":
		var xz2 := world.terrain.from_runway(-1300.0, 0.0)
		return {"x": xz2.x, "z": xz2.y, "heading": Terrain.RW_HEADING_DEG, "airborne": true, "agl": 380.0, "speed": spec["cruise"], "throttle": spec["cruiseThrottle"]}
	var xz3 := world.terrain.from_runway(-Terrain.RW_LEN / 2.0 + 70.0, 0.0)
	return {"x": xz3.x, "z": xz3.y, "heading": Terrain.RW_HEADING_DEG}


func start_flight() -> void:
	_activate("flight")
	ui.set_hud_kind("flight")
	world.wind = Vector3(-3.5, 0, 2) if Settings.get_value("wind") == "breezy" else Vector3.ZERO
	world.set_time_of_day(str(Settings.get_value("tod")))
	fm = FlightModel.new(str(Settings.get_value("aircraft")), world.terrain)
	fm.wind = world.wind
	fm.assist = bool(Settings.get_value("assist"))
	var pose := _start_pose()
	fm.reset(pose)
	_mount_plane()
	if cam_mode != "cockpit":
		cam_mode = "chase"
	_apply_view()
	cam_init = false
	throttle = float(pose.get("throttle", 0.0))
	if fm.assist and fm.i["on_ground"]:
		throttle = 1.0   # Easy mode: full power is set for you, so the aircraft speeds up straight away
	flaps_idx = 0
	trim = 0.0
	kb = {"pitch": 0.0, "roll": 0.0, "yaw": 0.0}
	gate = {"next": 0, "t": 0.0, "done": false, "active": Settings.get_value("mode") == "gates"}
	world.set_gates(gate["active"], 0)
	ui.gate_box.visible = gate["active"]
	ui.tag_assist.text = "EASY" if fm.assist else "PRO"
	state = "fly"
	paused = false
	_vr_menu_show(false, "")
	ui.show_hud()
	_refresh_help()
	ui.show_pause(false)
	ui.adi.visible = cam_mode != "cockpit" and not vr_active
	ui.set_message("", false)
	if fm.i["on_ground"] and fm.assist:
		_toast("Full power is on. At %d knots hold %s to lift off. %s/%s nose, %s/%s turn, %s/%s power, %s/%s trim" % [int(fm.spec["vr"] * 1.12 * KT), Keys.first("pitch_up"),
			Keys.first("pitch_down"), Keys.first("pitch_up"), Keys.first("roll_left"), Keys.first("roll_right"), Keys.first("thr_up"), Keys.first("thr_down"), Keys.first("trim_down"), Keys.first("trim_up")], 6.0)
	elif fm.i["on_ground"]:
		_toast("Hold %s for full power, then hold %s at about %d knots" % [Keys.first("thr_up"), Keys.first("pitch_up"), int(fm.spec["vr"] * 1.12 * KT)], 5.0)
	elif gate["active"]:
		_toast("Fly through the orange gates as fast as you can", 4.0)


func end_flight(title: String, label: String, text: String, big: String) -> void:
	state = "ended"
	await get_tree().create_timer(0.9).timeout
	if state == "ended":
		ui.show_end(title, label, text, big)
		if vr_active:
			_vr_text("")
			_vr_menu_show(true, title)


# ------------------------------------------------------------ input
static func _dz(v: float) -> float:
	return 0.0 if absf(v) < 0.12 else (v - signf(v) * 0.12) / 0.88


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo:
		var code: int = e.physical_keycode
		var combo := Keys.event_code(e)   # with Ctrl held: "Ctrl + key" (v1.20.0, Ctrl+Tab goes into / out of VR)
		if code == KEY_ESCAPE:
			if ui.close_top_sheet():
				pass
			elif state == "fly":
				_pause(not paused)
			return
		# v1.19.0: every key can be changed (Settings > Change keys), so look up what this key does in this game
		var ctx := _key_game()
		var acts: Array = Keys.actions_for_key(combo, ctx)
		if acts.is_empty() and combo != code:
			acts = Keys.actions_for_key(code, ctx)   # nothing on Ctrl + this key: the key on its own (Ctrl is also "less power")
		for id in acts:
			_do_action(id)
		if acts.is_empty() and mode == null and code >= KEY_0 and code <= KEY_9:
			var d: int = code - KEY_0
			throttle = 1.0 if d == 0 else d / 10.0
	elif e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_RIGHT:
			rmb = e.pressed
		elif e.button_index == MOUSE_BUTTON_WHEEL_UP and e.pressed:
			orbit_dist = clampf(orbit_dist * 0.92, 8.0, 60.0)
		elif e.button_index == MOUSE_BUTTON_WHEEL_DOWN and e.pressed:
			orbit_dist = clampf(orbit_dist * 1.08, 8.0, 60.0)
	elif e is InputEventMouseMotion and (rmb or state == "menu"):
		if cam_mode == "cockpit" and state != "menu":
			look.x = clampf(look.x - e.relative.x * 0.004, -2.2, 2.2)
			look.y = clampf(look.y - e.relative.y * 0.004, -1.0, 1.0)
		else:
			orbit_yaw -= e.relative.x * 0.005
			orbit_pitch = clampf(orbit_pitch + e.relative.y * 0.004, -0.2, 1.3)


## The controls shown while playing (Settings, or the Help key): a list at the side of the screen, and in VR a
## small card fixed in the cockpit down to the left, where it doesn't cover the view ahead.
var vr_help: Label3D
func _refresh_help() -> void:
	var on := bool(Settings.get_value("help_overlay"))
	var ctx := _key_game()
	ui.set_overlay_game(ctx)
	ui.show_overlay(on)
	if vr_active and xr_origin != null:
		if vr_help == null or not is_instance_valid(vr_help):
			vr_help = Label3D.new()
			vr_help.font = load("res://assets/fonts/Barlow-SemiBold.ttf")
			vr_help.font_size = 34
			vr_help.pixel_size = 0.00045
			vr_help.outline_size = 10
			vr_help.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
			vr_help.no_depth_test = true
			vr_help.render_priority = 9
			vr_help.modulate = Color(1, 1, 1, 0.92)
		var veh: Node3D = mode.vehicle if mode != null else plane
		if veh != null and vr_help.get_parent() != veh:
			if vr_help.get_parent() != null:
				vr_help.get_parent().remove_child(vr_help)
			veh.add_child(vr_help)
		# fixed in the cockpit, low down to the left of where you look, turned to face you
		vr_help.position = _eye() + Vector3(-0.34, -0.22, -0.5)
		vr_help.rotation = Vector3(-0.3, 0.6, 0.0)
		var lines: Array = ["CONTROLS (VR)"]
		for e in GameUI.VR_HELP.get(ctx, []):
			lines.append("%s:  %s" % [e[0], e[1]])
		vr_help.text = "\n".join(lines)
		vr_help.visible = on and state == "fly"
	elif vr_help != null and is_instance_valid(vr_help):
		vr_help.visible = false


## Which game's keys are in use: "flight", "race", "space" (both spaceship games), "coaster" or "santa".
func _key_game() -> String:
	if mode == null:
		return "flight"
	if game == "race" or game == "coaster" or game == "santa":
		return game
	return "space"


## The press-once controls, from a key or a controller button. (The spaceship's own buttons are read in
## _read_mode_input.)
func _do_action(id: String) -> void:
	match id:
		"flaps":
			if mode == null and state == "fly":
				flaps_idx = (flaps_idx + 1) % 3
				_toast("Flaps " + ["up", "half", "full"][flaps_idx])
		"camera":
			_cycle_camera()
		"pause":
			if ui.close_top_sheet():
				pass
			elif state == "fly":
				_pause(not paused)
		"restart":
			if state == "fly" or state == "ended":
				start_game()
		"help":
			var on := not bool(Settings.get_value("help_overlay"))
			ui.set_seg("help_overlay", on)
			_on_setting("help_overlay", on)
		"data":
			ui.tel_panel.visible = not ui.tel_panel.visible
			if ui.tel_panel.visible:
				_toast("Data panel ON (top right)\nFlyPT Mover: " + tel.xp.status, 4.0)
			else:
				_toast("Data panel OFF (press %s to show it)" % Keys.first("data"), 2.0)
		"sound":
			Settings.set_value("sound", not Settings.get_value("sound"))
			ui.set_seg("sound", Settings.get_value("sound"))
			_toast("Sound on" if Settings.get_value("sound") else "Sound off")
		"vr_toggle":
			_toggle_vr()
		"fullscreen":
			Settings.set_value("fullscreen", not Settings.get_value("fullscreen"))
			ui.set_seg("fullscreen", Settings.get_value("fullscreen"))
			_apply_window()
		"thr_full":
			if mode == null:
				throttle = 1.0
		"thr_idle":
			if mode == null:
				throttle = 0.0
		"trim_reset":
			if mode == null and state == "fly":
				trim = 0.0
				_show_trim()


## Controller buttons for the press-once controls (keys arrive as events; buttons are checked every frame).
const BUTTON_ACTIONS := ["flaps", "camera", "pause", "restart", "help", "data", "sound", "fullscreen", "thr_full", "thr_idle", "trim_reset"]
func _poll_buttons() -> void:
	if ui.capturing():
		return
	var ctx := _key_game()
	var hm := _has_map()
	for id in BUTTON_ACTIONS:
		if _edge("b_" + id, Keys.uses(id, ctx) and Keys.button_down(id, hm)):
			_do_action(id)
	# buttons learned in Set up controls (v1.22.0)
	for lid in RIG_BUTTON_ACTION:
		var v := _mapped(lid)
		if _edge("m_" + lid, not is_nan(v) and v > 0.5):
			_do_action(RIG_BUTTON_ACTION[lid])


## Trim: shown as a short message while it changes (and in the headset), and on the HUD's TRIM tag.
var trim_msg_t := 0.0
func _show_trim() -> void:
	var pc := roundi(absf(trim) / 0.5 * 100.0)
	var t := "Trim: middle" if pc == 0 else "Trim: nose %s %d%%" % ["up" if trim > 0.0 else "down", pc]
	ui.toast(t, 1.6)
	if vr_active:
		_vr_text(t)
		trim_msg_t = 1.6


func _cycle_camera() -> void:
	if state != "fly" and state != "ended":
		return
	if vr_active:
		_recentre_vr()   # V or C recentres the view in VR, so a keyboard alone is enough
		return
	cam_mode = {"chase": "cockpit", "cockpit": "orbit", "orbit": "chase"}.get(cam_mode, "chase")
	_apply_view()
	cam_init = false
	_toast({"chase": "Chase view", "cockpit": "Cockpit view", "orbit": "Orbit view (right mouse + drag)"}[cam_mode])


func _pause(on: bool) -> void:
	if state != "fly":
		return
	paused = on
	ui.show_pause(on)
	if vr_active:
		_vr_text("")
		_vr_menu_show(on, "Paused")


func _approach(cur: float, tgt: float, rate: float, dt: float) -> float:
	return cur + clampf(tgt - cur, -rate * dt, rate * dt)


func _read_input(dt: float) -> void:
	var hm := _has_map()
	var tp := Keys.val("pitch_up", hm) - Keys.val("pitch_down", hm)
	var tr := Keys.val("roll_right", hm) - Keys.val("roll_left", hm)
	var ty := Keys.val("yaw_right", hm) - Keys.val("yaw_left", hm)
	kb["pitch"] = _approach(kb["pitch"], tp, 2.6 if tp != 0.0 else 4.0, dt)
	kb["roll"] = _approach(kb["roll"], tr, 3.0 if tr != 0.0 else 4.5, dt)
	kb["yaw"] = _approach(kb["yaw"], ty, 4.0 if ty != 0.0 else 6.0, dt)
	var pitch := 0.0
	var roll := 0.0
	var yaw := 0.0
	var thr_axis := 0.0
	var brake := 0.0
	var pads := Input.get_connected_joypads()
	if pads.size() > 0 and not _has_map():
		var id: int = pads[0]
		roll = _dz(Input.get_joy_axis(id, JOY_AXIS_RIGHT_X)) * _inv("invert_roll")
		pitch = _dz(Input.get_joy_axis(id, JOY_AXIS_RIGHT_Y))
		yaw = _dz(Input.get_joy_axis(id, JOY_AXIS_LEFT_X)) * _inv("invert_yaw")
		thr_axis = -_dz(Input.get_joy_axis(id, JOY_AXIS_LEFT_Y))
		brake = Input.get_joy_axis(id, JOY_AXIS_TRIGGER_LEFT)
		# the gamepad's buttons (flaps, camera, pause, rudder on the shoulders, trim on the D-pad) are in Keys
	var trim_in := Keys.val("trim_up", hm) - Keys.val("trim_down", hm)
	if vr_active:
		var v := _read_vr()
		roll += v["roll"]
		pitch += v["pitch"]
		yaw += v["yaw"]
		thr_axis += v["thr"]
		brake = maxf(brake, v["brake"])
		trim_in += v["trim"]
	# trim (v1.19.0): hold the key and it winds on steadily, like turning the trim wheel (full travel in about 4 s)
	if trim_in != 0.0:
		trim = clampf(trim + clampf(trim_in, -1.0, 1.0) * 0.13 * dt, -0.5, 0.5)
		_show_trim()
	if trim_msg_t > 0.0:
		trim_msg_t -= dt
		if trim_msg_t <= 0.0 and vr_active and not vr_warn:
			_vr_text("")
	if args.has("stunt"):
		# test option: a take-off, climbing turns, steep banks, pull-ups and push-overs, flown by a script
		var st := run_time
		pitch = 0.0
		roll = 0.0
		if st > 11.0 and st < 16.0:
			pitch = 0.6
		elif st >= 16.0:
			roll = 0.9 * sin((st - 16.0) * TAU / 9.0)
			pitch = 0.7 * sin((st - 16.0) * TAU / 5.5) + (0.35 if fm.i["alt_agl"] < 250.0 else 0.0)
			if fposmod(st, 20.0) < 1.2:
				roll = 1.0   # a sharp stick movement every 20 s
	var inv := -1.0 if Settings.get_value("invert") else 1.0
	inp["pitch"] = clampf(kb["pitch"] + pitch * inv, -1.0, 1.0)
	inp["roll"] = clampf(kb["roll"] + roll, -1.0, 1.0)
	inp["yaw"] = clampf(kb["yaw"] + yaw, -1.0, 1.0)
	thr_axis += Keys.val("thr_up", hm) - Keys.val("thr_down", hm)
	throttle = clampf(throttle + thr_axis * 0.9 * dt, 0.0, 1.0)   # 0 to full power in about a second
	# the simulator's own joystick, throttle and pedals (Set up controls)
	var mr := _mapped("roll")
	var mp := _mapped("pitch")
	var my := _mapped("rudder")
	var mt := _mapped("throttle")
	if not is_nan(mr):
		inp["roll"] = clampf(inp["roll"] + mr * _inv("invert_roll"), -1.0, 1.0)
	if not is_nan(mp):
		inp["pitch"] = clampf(inp["pitch"] + mp * inv, -1.0, 1.0)
	if not is_nan(my):
		inp["yaw"] = clampf(inp["yaw"] + my * _inv("invert_yaw"), -1.0, 1.0)
	if not is_nan(mt) and thr_axis == 0.0:
		throttle = mt
	inp["throttle"] = throttle
	inp["brake"] = maxf(Keys.val("brake", hm), brake)
	inp["flaps"] = flaps_idx / 2.0
	inp["trim"] = trim


func _edge(id: String, down: bool) -> bool:
	var was: bool = vr_edge.get(id, false)
	vr_edge[id] = down
	return down and not was


# ------------------------------------------------------------ VR (OpenXR: Meta Quest via Link / Air Link)
func _start_vr() -> bool:
	var xr := XRServer.find_interface("OpenXR")
	ui.set_vr_note("")
	Diag.write("_start_vr: interface found=%s initialized=%s started-in-xr-mode=%s" % [str(xr != null), str(xr != null and xr.is_initialized()), str(_xr_mode_flag())])
	if xr == null:
		ui.set_vr_note("This copy of the game has no VR support.")
		return false
	if not xr.is_initialized():
		if not _xr_mode_flag():
			# VR has to be switched on when the game starts, so restart the game in VR mode
			await _restart_in_vr()
			return false
		var tried := xr.initialize()
		Diag.write("OpenXR manual initialize() returned: %s" % str(tried))
		Diag.snapshot()
		if not tried:
			Diag.write("OpenXR FAILED to start. Engine log tail follows.")
			Diag.write(Diag.engine_log_tail(60))
			ui.set_vr_note("The game restarted in VR mode but couldn't reach the headset. Press 'Copy diagnostics' below and paste the result to Claude. Also check: (1) Meta Quest Link app open on this laptop, (2) the headset shows the white Link room, (3) Link app > Settings > General > 'Set Meta Quest Link as active OpenXR runtime' is ON.")
			return false
		Diag.write("OpenXR started on the second try")
	_vr_idle_set(false)
	# v1.22.1: the headset has its own view (vr_view, a SubViewport of the same world); the main window is never
	# switched to the headset. Switching it back left the screen black on Sam's PC after leaving VR. The screen
	# now shows what the rider sees, drawn at half size so it costs little.
	_vr_view_on(true)
	var mv := get_viewport()
	mv.use_taa = false
	mv.msaa_3d = Viewport.MSAA_DISABLED
	mv.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	mv.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR
	mv.scaling_3d_scale = 0.5
	# v1.6.3 also turned on foveated rendering, depth submission and a 72 Hz request here: VR then stuck on
	# Quest Link's loading hourglass on Sam's PC, so those are out. The refresh rate is only changed from the VR menu.
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)   # the headset sets the pace, not the laptop screen
	Diag.write("VR refresh rates offered: %s; current %.0f Hz" % [str(_vr_rates()), _vr_hz()])
	vr_active = true
	vr_frames = 0
	world.env.ssao_enabled = false
	world.env.ssil_enabled = false
	world.set_vr_mode(true)
	xr_origin = XROrigin3D.new()
	vr_base = Vector3.ZERO
	xr_cam = XRCamera3D.new()
	xr_cam.near = 0.05
	xr_cam.far = VIEW_FAR
	xr_origin.add_child(xr_cam)
	xr_left = XRController3D.new()
	xr_left.tracker = "left_hand"
	xr_right = XRController3D.new()
	xr_right.tracker = "right_hand"
	for c in [xr_left, xr_right]:
		xr_origin.add_child(c)
	# gloved hands instead of the controllers (placed every frame in _update_hands)
	hand_l = VRHand.new(true)
	hand_r = VRHand.new(false)
	xr_origin.add_child(hand_l)
	xr_origin.add_child(hand_r)
	hand_on = {"l": 0.0, "r": 0.0}
	vr_scale = 1.0
	vr_view.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR
	vr_view.scaling_3d_scale = 1.0
	RenderingServer.viewport_set_measure_render_time(vr_view.get_viewport_rid(), true)
	vr_label = Label3D.new()
	vr_label.font = load("res://assets/fonts/Barlow-SemiBold.ttf")
	vr_label.font_size = 40
	vr_label.pixel_size = 0.0007
	vr_label.position = Vector3(0, -0.12, -0.7)
	vr_label.modulate = Color.WHITE
	vr_label.outline_size = 10
	vr_label.no_depth_test = true
	vr_label.render_priority = 10
	xr_cam.add_child(vr_label)
	vr_panel = VRPanel.new()
	xr_origin.add_child(vr_panel)
	vr_panel.setup(ui, self, xr_origin)
	xr_origin.current = true
	ui.set_vr(true, _vr_hz_label())
	xr_cam.environment = cam.environment
	xr_cam.far = cam.far
	vr_view_cam.environment = cam.environment
	vr_view_cam.attributes = cam.attributes
	vr_view_cam.far = cam.far
	vr_view_cam.near = 0.05
	_attach_rig()
	if mode != null:
		mode.set_vr(true)
	xr_cam.current = true
	_apply_view()
	DisplayServer.window_move_to_foreground()
	Diag.write("VR started; window focused for the keyboard: %s" % str(DisplayServer.window_is_focused()))
	_watch_xr(xr)
	_ctl_log_left = 4        # v1.22.1: the controllers into the log every 15 s for the first minute in VR
	if _xr_focused:
		get_tree().create_timer(4.0).timeout.connect(_vr_controller_check)
	_xr_check_gen += 1
	var gen := _xr_check_gen
	# v1.21.1: the controllers only work once the headset gives the game focus (Virtual Desktop does that
	# 20 to 30 s after the game starts), so they are checked a few seconds after that, not on a fixed timer
	get_tree().create_timer(45.0).timeout.connect(func(): if gen == _xr_check_gen and not _xr_focused: _vr_no_focus())
	ui.toast("VR started. Sit upright, then press B (or %s) to recentre the view." % Keys.first("camera"), 5.0)
	return true


## Ctrl+Tab (v1.20.0, as in Microsoft Flight Simulator): into VR or back to the screen. Started in VR mode, both
## ways are instant. Started on the screen, going into VR restarts the game in VR mode once (OpenXR can only be
## switched on when the game starts), back at the menu; after that Ctrl+Tab goes both ways at once.
func _toggle_vr() -> void:
	var xr0 := XRServer.find_interface("OpenXR")
	if not vr_active and (xr0 == null or not xr0.is_initialized()) and OS.get_name() == "Windows" and Diag.active_runtime() != "":
		# VR wasn't ready at start (the headset wasn't connected then, or "VR ready at start" is off): restart in VR
		_toast("Starting VR: the game restarts in VR mode…", 4.0)
		await _restart_in_vr()
		return
	if vr_active:
		_toast("Back on the screen. %s goes back into VR." % Keys.first("vr_toggle"), 4.0)
		_stop_vr()
		_apply_view()
		if state == "menu":
			ui.show_menu()
		return
	var xr := XRServer.find_interface("OpenXR")
	if xr == null:
		_toast("This copy of the game has no VR support.", 4.0)
		return
	if not xr.is_initialized():
		_toast("Starting VR: the game restarts in VR mode…", 4.0)
	if await _start_vr():
		if state == "menu" or state == "ended" or paused:
			_panel_show(true)


## Restarts the game in VR mode, back at the menu (v1.20.0: no "--go", so you choose what to do first).
func _restart_in_vr() -> void:
	ui.set_vr_note("Restarting the game in VR mode…")
	var restart := ["--xr-mode", "on", "--", "--vr", "--xr"]
	if _is_virtual_desktop(Diag.active_runtime()):
		restart = ["--rendering-driver", "d3d12", "--xr-mode", "on", "--", "--vr", "--xr", "--d3d12_tried"]
	var pid := OS.create_process(OS.get_executable_path(), restart)
	Diag.write("Restarting in VR mode: new process id %d" % pid)
	await get_tree().create_timer(0.5).timeout
	get_tree().quit()


## v1.22.0, "VR ready at start" (Settings, on unless turned off): Ctrl+Tab can only go into VR at once if OpenXR was
## switched on when the game started (the graphics are set up with it). So when the PC has a VR runtime (Virtual
## Desktop or Quest Link) and the game was started normally, it restarts itself straight away, before the world
## loads (about a second), with OpenXR on and on DirectX 12 for Virtual Desktop, and carries on on the screen.
## If the headset isn't connected, Godot starts without VR and Ctrl+Tab restarts into VR later, as before.
func _vr_ready_restart() -> bool:
	if OS.get_name() != "Windows" or args.has("xr") or args.has("no_vr_ready") or DisplayServer.get_name() == "headless":
		return false
	if not bool(Settings.get_value("vr_ready")) or RenderingServer.get_current_rendering_method() == "gl_compatibility":
		return false
	for test in ["auto", "shot", "shots", "ui_shot", "key_test", "test_panel", "stand_test", "tel_dump", "switch_test"]:
		if args.has(test):
			return false
	var runtime := Diag.active_runtime()
	if runtime == "":
		return false
	var restart: Array = []
	var engine_args := OS.get_cmdline_args()
	for a in engine_args:
		restart.append(a)
	restart.append_array(["--xr-mode", "on"])
	var vd := _is_virtual_desktop(runtime)
	if vd and not "--rendering-driver" in engine_args:
		restart.append_array(["--rendering-driver", "d3d12"])
	restart.append("--")
	for u in OS.get_cmdline_user_args():
		restart.append(u)
	restart.append("--xr")
	if vd:
		restart.append("--d3d12_tried")
	Diag.write("VR ready at start: restarting with OpenXR on (%s) %s" % [runtime, str(restart)])
	set_process(false)
	set_process_input(false)
	set_process_unhandled_input(false)
	var pid := OS.create_process(OS.get_executable_path(), restart)
	Diag.write("restarted: new process id %d" % pid)
	get_tree().quit()
	return true


## While VR is ready but you're on the screen, the headset shows a quiet dark room with a note (v1.22.0). Godot
## needs a viewport drawing to the headset while OpenXR runs (otherwise it logs a warning every frame), and the
## headset should say what to do. One small scene of its own, drawn in stereo: costs next to nothing.
## The headset's view while in VR (v1.22.1): a SubViewport that shares the game's world and draws only to the headset.
var vr_view: SubViewport
var vr_view_origin: XROrigin3D
var vr_view_cam: XRCamera3D
func _vr_view_on(on: bool) -> void:
	if vr_view == null:
		vr_view = SubViewport.new()
		vr_view.name = "vr_view"
		vr_view.own_world_3d = false     # the same world as the screen
		vr_view.size = Vector2i(64, 64)  # the headset sets the real size
		vr_view.use_taa = false          # TAA smears when you turn your head; MSAA keeps VR sharp
		vr_view.msaa_3d = Viewport.MSAA_2X   # 4x on two eyes at headset resolution cost too much (judder)
		vr_view.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
		vr_view.anisotropic_filtering_level = Viewport.ANISOTROPY_16X   # v1.23.0: crisp ground at a slant (was the 4x default)
		vr_view.use_debanding = true
		vr_view_origin = XROrigin3D.new()
		vr_view_origin.current = false
		vr_view.add_child(vr_view_origin)
		vr_view_cam = XRCamera3D.new()
		vr_view_origin.add_child(vr_view_cam)
		add_child(vr_view)
		vr_view_cam.current = true
	vr_view.use_xr = on
	vr_view.render_target_update_mode = SubViewport.UPDATE_ALWAYS if on else SubViewport.UPDATE_DISABLED


var vr_idle: SubViewport
var vr_idle_origin: XROrigin3D
var vr_idle_hands: Array = []
var vr_idle_armed := false
func _vr_idle_set(on: bool) -> void:
	var xr := XRServer.find_interface("OpenXR")
	on = on and xr != null and xr.is_initialized() and not vr_active
	if on and vr_idle == null:
		vr_idle = SubViewport.new()
		vr_idle.name = "vr_idle"
		vr_idle.own_world_3d = true
		vr_idle.size = Vector2i(64, 64)
		var e := Environment.new()
		e.background_mode = Environment.BG_COLOR
		e.background_color = Color("#02022f")
		e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		e.ambient_light_color = Color(0.6, 0.6, 0.7)
		var we := WorldEnvironment.new()
		we.environment = e
		vr_idle.add_child(we)
		vr_idle_origin = XROrigin3D.new()
		vr_idle.add_child(vr_idle_origin)
		var c := XRCamera3D.new()
		vr_idle_origin.add_child(c)
		var lb := Label3D.new()
		lb.text = "SmartMotion\n\nThe game is on the screen.\nPull a trigger, or press Ctrl+Tab, to come into VR."
		lb.font = load("res://assets/fonts/Barlow-SemiBold.ttf")
		lb.font_size = 64
		lb.pixel_size = 0.0012
		lb.position = Vector3(0, -0.05, -1.6)
		lb.modulate = Color("#f2f2f5")
		lb.outline_size = 0
		lb.shaded = false
		c.add_child(lb)                   # v1.22.1: moves with your head (it was fixed at floor level)
		for tn in ["left_hand", "right_hand"]:
			var hc := XRController3D.new()
			hc.tracker = tn
			vr_idle_origin.add_child(hc)
			vr_idle_hands.append(hc)
		add_child(vr_idle)
		Diag.write("VR ready: the headset waits (Ctrl+Tab goes into VR)")
	vr_idle_armed = false   # a trigger must be let go first (it may still be held from clicking "Leave VR")
	if vr_idle != null:
		vr_idle.use_xr = on
		vr_idle.render_target_update_mode = SubViewport.UPDATE_ALWAYS if on else SubViewport.UPDATE_DISABLED
		if on and vr_idle_origin != null:
			vr_idle_origin.current = true


## In the headset's waiting room: pull a trigger (or press A / X) to come into VR (v1.22.1).
func _vr_idle_tick() -> void:
	if vr_idle == null or not vr_idle.use_xr or vr_active:
		return
	var any := false
	for hc in vr_idle_hands:
		var c := hc as XRController3D
		if c.get_float("trigger") > 0.6 or c.is_button_pressed("ax_button"):
			any = true
	if not any:
		vr_idle_armed = true
	elif vr_idle_armed:
		vr_idle_armed = false
		Diag.write("VR: trigger pulled in the waiting room: into VR")
		_toggle_vr()


## OpenXR's session events and the controllers' types, into the log (v1.20.0: the Quest controllers didn't work
## through Virtual Desktop; this shows which controller type the headset reports and whether the game has focus).
var _xr_watched := false
var _xr_focused := false
var _xr_check_gen := 0
func _watch_xr(xr: XRInterface) -> void:
	if _xr_watched or xr == null:
		return
	_xr_watched = true
	for sig in ["session_begun", "session_visible", "session_stopping", "session_loss_pending", "instance_exiting"]:
		if xr.has_signal(sig):
			xr.connect(sig, func():
				Diag.write("OpenXR: %s" % sig)
				if sig == "session_visible" or sig == "session_stopping":
					_xr_focused = false)
	if xr.has_signal("session_focussed"):
		xr.connect("session_focussed", func():
			Diag.write("OpenXR: session_focussed (the game has the controllers now)")
			_xr_focused = true
			get_tree().create_timer(4.0).timeout.connect(_vr_controller_check))
	XRServer.tracker_added.connect(func(nm: StringName, type: int): Diag.write("XR tracker added: %s (type %d)" % [nm, type]))
	for tn in ["left_hand", "right_hand"]:
		var tr := XRServer.get_tracker(tn) as XRPositionalTracker
		if tr != null and tr.has_signal("profile_changed"):
			tr.profile_changed.connect(func(profile: String): Diag.write("XR %s controller type: %s" % [tn, profile]))


func _vr_no_focus() -> void:
	if not vr_active:
		return
	Diag.write("OpenXR: no focus 45 s after VR started: the headset hasn't handed the controllers to the game")
	_toast("The headset hasn't given the game the controllers yet. In Virtual Desktop, look at the game (not the desktop view). The keyboard and mouse still work.", 8.0)


var _ctl_log_left := 0
func _vr_controller_check(quiet := false) -> void:
	if not vr_active:
		return
	var parts: Array = []
	var any := false
	for c in [xr_left, xr_right]:
		if c == null:
			continue
		var tr := XRServer.get_tracker(c.tracker) as XRPositionalTracker
		any = any or c.get_is_active()
		parts.append("%s active=%s tracking=%s type=%s trigger=%.2f grip=%.2f stick=%s A/X=%s B/Y=%s" % [c.tracker, str(c.get_is_active()), str(c.get_has_tracking_data()), tr.profile if tr != null else "(no tracker)",
			c.get_float("trigger"), c.get_float("grip"), str(c.get_vector2("primary")), str(c.is_button_pressed("ax_button")), str(c.is_button_pressed("by_button"))])
	Diag.write("VR controllers (focus %s): %s" % [str(_xr_focused), "; ".join(parts)])
	if _ctl_log_left > 0:
		_ctl_log_left -= 1
		get_tree().create_timer(15.0).timeout.connect(func(): _vr_controller_check(true))
	if quiet:
		return
	if not any:
		_toast("The game can't see the controllers. Take the headset off, press Copy diagnostics on the menu and paste it to Claude. The keyboard and mouse still work.", 10.0)


## Where you stand in VR while choosing what to do (v1.20.0): on the ground a few metres in front of and to the
## left of the vehicle on show, at standing eye height, facing it. Your seat comes when you press Fly / Drive / Ride.
func _place_stand() -> void:
	if vr_stand == null:
		vr_stand = Node3D.new()
		vr_stand.name = "vr_stand"
		add_child(vr_stand)
	var v: Node3D = mode.vehicle if mode != null and mode.vehicle != null else plane
	if v == null:
		return
	var tgt := v.global_position
	var fwd := -v.global_basis.z
	fwd.y = 0.0
	fwd = fwd.normalized() if fwd.length() > 0.1 else Vector3.FORWARD
	var left := Vector3.UP.cross(fwd).normalized()
	var spot := tgt + fwd * 7.0 + left * 7.5
	var on_earth := game != "space"
	spot.y = (world.terrain.height(spot.x, spot.z) + 1.65) if on_earth else tgt.y + 1.0
	var look_at := Vector3(tgt.x, spot.y, tgt.z) - spot
	vr_stand.global_transform = Transform3D(Basis.looking_at(look_at.normalized(), Vector3.UP), spot)


func _stop_vr() -> void:
	if not vr_active:
		return
	vr_active = false
	_vr_view_on(false)
	# v1.20.0: OpenXR stays running (the headset shows nothing), so Ctrl+Tab puts you straight back in VR.
	# It can't be started again in the same run once it is stopped (the graphics are set up with it).
	Diag.write("left VR (OpenXR kept running for Ctrl+Tab)")
	if vr_panel != null:
		vr_panel.teardown()
		vr_panel = null
	ui.set_vr(false)
	if mode != null:
		mode.set_vr(false)
		mode.set_cockpit(cam_mode == "cockpit")
	if xr_origin != null:
		xr_origin.queue_free()
		xr_origin = null
	hand_l = null
	hand_r = null
	vr_menu = null
	vr_menu_lines = []
	_apply_window()
	_apply_render()
	world.env.ssao_enabled = quality != "low"
	world.env.ssil_enabled = quality == "high"
	world.set_vr_mode(false)
	cam.current = true
	_vr_idle_set(true)   # the headset waits; Ctrl+Tab comes back


func _read_vr() -> Dictionary:
	var out := {"roll": 0.0, "pitch": 0.0, "yaw": 0.0, "thr": 0.0, "brake": 0.0, "trim": 0.0}
	if xr_right == null or not xr_right.get_is_active():
		return out
	var r := xr_right.get_vector2("primary")
	out["roll"] = _dz(r.x)
	out["pitch"] = -_dz(r.y)
	out["thr"] = xr_right.get_float("trigger") - xr_right.get_float("grip")   # right trigger more power, right grip less
	if _edge("vA", xr_right.is_button_pressed("ax_button")):
		flaps_idx = (flaps_idx + 1) % 3
		_toast("Flaps " + ["up", "half", "full"][flaps_idx])
	if _edge("vB", xr_right.is_button_pressed("by_button")):
		_recentre_vr()
	if xr_left != null and xr_left.get_is_active():
		var l := xr_left.get_vector2("primary")
		out["yaw"] = _dz(l.x)
		if xr_left.get_float("grip") > 0.55:
			out["trim"] = -_dz(l.y)   # v1.19.0: hold the left grip and the left stick trims (forward: nose down)
		else:
			out["thr"] += _dz(l.y)
		out["brake"] = xr_left.get_float("trigger")
		if _edge("vX", xr_left.is_button_pressed("ax_button")):
			_pause(not paused)
		if _edge("vY", xr_left.is_button_pressed("by_button")):
			start_flight()
	return out


## Puts you in the seat by itself a moment after VR starts or you change vehicle. v1.19.0: it waits until the
## headset is really being tracked (it reports exactly 0,0,0 until then, which used to seat you in the wrong
## place when tracking came up late).
func _auto_recentre() -> void:
	if vr_frames < 0:
		return
	vr_frames += 1
	if vr_frames >= 12 and (xr_cam.position != Vector3.ZERO or vr_frames > 600):
		vr_frames = -1
		_recentre_vr()


## How far your head may move from the seat's eye point before the view is held back (metres, seat axes:
## x right, y up, z back). The Bulldog's limits keep your head inside the canopy and out of the instructor.
const SEAT_BOX := {"x0": -0.20, "x1": 0.20, "y0": -0.22, "y1": 0.14, "z0": -0.28, "z1": 0.16}
const SEAT_BOX_BULLDOG := {"x0": -0.13, "x1": 0.22, "y0": -0.22, "y1": 0.12, "z0": -0.30, "z1": 0.14}
## v1.21.0: the Spitfire's cockpit is narrow and the hood close over your head
const SEAT_BOX_SPITFIRE := {"x0": -0.17, "x1": 0.17, "y0": -0.22, "y1": 0.09, "z0": -0.26, "z1": 0.18}

## v1.19.0: you can never leave the seat. You can still lean and look round naturally, but once your head
## reaches the edge of the seat's space the view stops there (the cockpit comes with you), so you can't put
## your head through the canopy, the panel or the seat back, or end up outside after the headset loses
## tracking for a moment. Returns true if it had to hold the view back.
func _keep_in_seat() -> bool:
	if xr_cam == null or vr_frames >= 0 or xr_cam.position == Vector3.ZERO or on_stand:
		return false   # not seated yet (the automatic recentre comes first), or standing at the menus
	var box: Dictionary = SEAT_BOX_BULLDOG if mode == null and plane != null and plane.bulldog != null else SEAT_BOX
	if mode == null and plane != null and plane.bulldog is Spitfire:
		box = SEAT_BOX_SPITFIRE
	var head := (Transform3D(Basis(), vr_base) * mcomp.correction(vr_pivot)) * xr_cam.position
	var d := head - _eye()
	var c := Vector3(clampf(d.x, box["x0"], box["x1"]), clampf(d.y, box["y0"], box["y1"]), clampf(d.z, box["z0"], box["z1"]))
	if c.is_equal_approx(d):
		return false
	vr_base += c - d
	return true


func _recentre_vr() -> void:
	if xr_origin == null or (plane == null and mode == null):
		return
	vr_frames = -1
	# work in the seat's middle position, so recentring while the rig is tilted still lines up
	var head := mcomp.correction(vr_pivot) * xr_cam.position
	vr_pivot = head + Vector3(0, -MotionComp.PIVOT_BELOW_EYE, 0)
	vr_base = _eye() - head
	xr_origin.transform = Transform3D(Basis(), vr_base) * mcomp.correction(vr_pivot)
	_toast("View recentred")


# ------------------------------------------------------------ VR menu (the real menus on a panel in the headset)
func _vr_hz_label() -> String:
	var t := "Headset:  %d Hz" % roundi(_vr_hz())
	if _vr_rates().size() < 2:
		t = "Headset:  %d Hz (set in the Quest Link app)" % roundi(_vr_hz())
	if perf["fps"] > 1.0:
		var ok: bool = perf["fps"] > _vr_hz() * 0.95 and perf["late_pc"] < 2.0
		t += "  ·  %d fps %s" % [roundi(perf["fps"]), "smooth" if ok else "(too slow: try 72 Hz)"]
	return t


func _vr_menu_show(on: bool, _title: String) -> void:
	_panel_show(on)


func _panel_show(on: bool) -> void:
	if not vr_active or vr_panel == null or xr_cam == null:
		return
	if on:
		ui.set_vr(true, _vr_hz_label())
	vr_panel.show_panel(on, xr_cam.transform)
	for k in ["mx", "my"]:
		vr_edge[k] = true   # a button must be released and pressed again


## While the panel is up: point and click, plus X to carry on and Y to restart.
func _vr_panel_tick(dt: float) -> void:
	if not vr_active or vr_panel == null or not vr_panel.shown:
		return
	vr_panel.update({"l": xr_left, "r": xr_right}, dt)
	if xr_left != null and xr_left.get_is_active():
		if _edge("mx", xr_left.is_button_pressed("ax_button")):
			if state == "fly" and paused:
				_pause(false)
			elif state == "ended":
				start_game()
		if _edge("my", xr_left.is_button_pressed("by_button")) and state != "menu":
			start_game()


func _input(e: InputEvent) -> void:
	# Change keys: a box is waiting for a key (here, not in the menu's own code, so it also works in VR where
	# the menus are drawn on the headset panel and don't see the keyboard themselves)
	if ui != null and ui.capturing() and e is InputEventKey:
		# Ctrl on its own is a key too ("less power"): it is taken when it is let go without another key
		if e.physical_keycode == KEY_CTRL:
			if e.pressed and not e.echo:
				cap_ctrl = true
			elif not e.pressed and cap_ctrl:
				cap_ctrl = false
				ui.capture_key(KEY_CTRL)
		elif e.pressed and not e.echo:
			cap_ctrl = false
			ui.capture_key(Keys.event_code(e))
		get_viewport().set_input_as_handled()
		return
	# while VR is on the menus live on the headset panel: the laptop's mouse and arrow keys still work them
	if vr_active and vr_panel != null and vr_panel.shown:
		if e is InputEventMouse and vr_panel.desktop_mouse(e, get_viewport().get_visible_rect().size):
			get_viewport().set_input_as_handled()
		elif e is InputEventKey and e.pressed and not e.echo:
			var act: String = {KEY_UP: "ui_up", KEY_DOWN: "ui_down", KEY_ENTER: "ui_accept", KEY_KP_ENTER: "ui_accept"}.get(e.physical_keycode, "")
			if act != "":
				vr_panel._push_action(act)
				get_viewport().set_input_as_handled()


func _vr_text(t: String) -> void:
	if vr_label != null:
		vr_label.text = t


# ------------------------------------------------------------ frame
func _toast(t: String, secs := 2.2) -> void:
	ui.toast(t, secs)
	if vr_active:
		_vr_text(t)
		get_tree().create_timer(secs).timeout.connect(func(): if not paused and state == "fly": _vr_text(""))


func _process(delta: float) -> void:
	tel.service()
	_vr_idle_tick()
	if args.has("switch_test") and Engine.get_process_frames() % 10 == 0:
		Diag.write("frame %d, %.0f ms, state %s, game %s, mode %s | process %.0f ms, physics %.0f ms, draw calls %d, objects %d, nodes %d, prims %d" % [Engine.get_process_frames(), delta * 1000.0, state, game, str(mode),
			Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0, Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0,
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), Performance.get_monitor(Performance.OBJECT_COUNT),
			Performance.get_monitor(Performance.OBJECT_NODE_COUNT), Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)])
	if tel.xp.event != "":
		_toast(tel.xp.event, 5.0)
		tel.xp.event = ""
	if world == null or world.terrain == null:
		return
	if mode != null:
		frame_count += 1
		_perf_frame()
		_process_mode(minf(delta, 0.05), delta)
		_shot_tick(delta)
		return
	if fm == null or plane == null:
		return
	frame_count += 1
	_perf_frame()
	var dt := minf(delta, 0.05)
	run_time += dt
	_vr_panel_tick(dt)
	_controls_tick()
	if state == "fly" or state == "ended":
		_poll_buttons()
		if not paused:
			if state == "fly":
				_read_input(dt)
			else:
				inp["throttle"] = 0.0
				inp["brake"] = 1.0
			var prev := fm.pos
			var t0 := Time.get_ticks_usec()
			fm.step(dt, inp)
			perf["fm"] += Time.get_ticks_usec() - t0
			for ev in fm.consume_events():
				_handle_event(ev)
			if gate["active"] and not gate["done"] and state == "fly":
				gate["t"] += dt
				_check_gate(prev)
			tel.push(fm, inp, run_time, false)
	_place_plane(0.0 if paused else dt)
	world.focus = Vector2(fm.pos.x, fm.pos.z)
	world.focus_agl = float(fm.i["alt_agl"])
	_update_camera(dt)
	if vr_active and xr_origin != null:
		# The headset places your head from XRServer.world_origin. Godot copies it from the XROrigin3D *before*
		# this script moves the aircraft, so it was always one frame behind: at 55 m/s that is ~0.75 m, and the
		# cockpit wobbled around your head whenever speed or attitude changed. Set it now, after the move.
		mcomp.poll()
		_keep_in_seat()
		xr_origin.transform = Transform3D(Basis(), vr_base) * mcomp.correction(vr_pivot)
		XRServer.world_origin = xr_origin.global_transform
		if vr_view_origin != null:
			vr_view_origin.global_transform = xr_origin.global_transform
		_update_hands(dt)
		_vr_auto_resolution(delta)
	elif args.has("hands") and plane.bulldog != null:
		# test option: show the VR hands on the stick and throttle in the screen view (for screenshots)
		if hand_r == null or not is_instance_valid(hand_r):
			hand_r = VRHand.new(false)
			hand_l = VRHand.new(true)
			plane.add_child(hand_r)
			plane.add_child(hand_l)
		hand_r.place(plane.bulldog.stick_grip())
		hand_l.place(plane.bulldog.throttle_grip())
		hand_r.set_curl(1.0)
		hand_l.set_curl(1.0)
	var t1 := Time.get_ticks_usec()
	world.update_world(dt, cam.global_position if not vr_active else xr_cam.global_position)
	perf["world"] += Time.get_ticks_usec() - t1
	if vr_active and state == "fly":
		focus_hint_t -= dt
		if focus_hint_t <= 0.0 and not DisplayServer.window_is_focused():
			focus_hint_t = 12.0
			_toast("Keyboard not connected: click the game window on the laptop once", 4.0)
	if state == "fly":
		_update_hud()
		instr_t += dt
		if instr_t > (0.015 if plane.bulldog != null else 0.05):   # the Bulldog's 3D panel updates every frame (smooth needles in VR)
			instr_t = 0.0
			var t2 := Time.get_ticks_usec()
			_update_instruments()
			perf["instr"] += Time.get_ticks_usec() - t2
	if state == "menu":
		pass
	synth.set_state(fm.engine, fm.ias, fm.stall_warn and not bool(fm.i["on_ground"]), state == "fly" and not paused and bool(Settings.get_value("sound")))
	ui.tel_label.text = "Rig link: %s\nFlyPT Mover: %s\npitch %.1f°  roll %.1f°  yaw rate %.1f°/s\nsurge %.2fg  sway %.2fg  heave %.2fg\nIAS %d kt  VS %d" % [tel.status, tel.xp.status, fm.i["pitch"], fm.i["roll"], -fm.w.y / FlightModel.D2R, -fm.spec_force.z / FlightModel.G, fm.spec_force.x / FlightModel.G, fm.spec_force.y / FlightModel.G, fm.i["ias"] * KT, fm.i["vs"] * FPM]
	ui.set_status.text = "Status: " + tel.status + "\nFlyPT Mover: " + tel.xp.status
	if frame_count % 120 == 30 and (args.has("stats") or shot_timer >= 0.0):
		Diag.write("frame stats: %d triangles, %d draw calls, %d objects, %.1f fps" % [
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME), Engine.get_frames_per_second()])
	_shot_tick(delta)


var shot_still := -1
var shot_index := 0     ## which --view_at view the next picture uses
var shot_game_time := false   # later pictures (--shots) count game seconds, which run slow on a slow computer
func _shot_tick(delta: float) -> void:
	if shot_still > 0:
		shot_still -= 1   # time stopped: a few still frames so the smoothing (TAA) settles before the picture
		if shot_still == 0:
			_save_shot()
		return
	if shot_timer >= 0.0:
		shot_timer -= minf(delta, 0.05) if shot_game_time else delta
		if shot_timer < 0.0:
			Engine.time_scale = 0.0
			shot_still = int(args.get("shot_frames", "30"))   # frames for TAA to settle (test option --shot_frames)


func _save_shot() -> void:
	var img := get_viewport().get_texture().get_image()
	img.save_png(str(args["shot"]))
	print("saved screenshot ", args["shot"])
	shot_index += 1
	# test option --shots=b.png@4,c.png@9: more pictures later in the same run (seconds after the one before)
	if args.has("shots") and str(args["shots"]) != "":
		var rest: Array = Array(str(args["shots"]).split(","))
		var nxt: PackedStringArray = str(rest.pop_front()).split("@")
		args["shot"] = nxt[0]
		args["shots"] = ",".join(rest)
		Engine.time_scale = 1.0
		shot_still = -1
		shot_timer = float(nxt[1]) if nxt.size() > 1 else 3.0
		shot_game_time = true
		if args.has("shot_look") and str(args["shot_look"]) != "":   # --shot_look=70:-10,0:-45: where the cockpit camera looks for each later picture (yaw:pitch, degrees)
			var looks: Array = Array(str(args["shot_look"]).split(","))
			var yp: PackedStringArray = str(looks.pop_front()).split(":")
			look = Vector2(deg_to_rad(float(yp[0])), deg_to_rad(float(yp[1])))
			args["shot_look"] = ",".join(looks)
		if args.has("shot_cam"):   # --shot_cam=chase,cockpit: the camera for each later picture
			var cams: Array = Array(str(args["shot_cam"]).split(","))
			cam_mode = str(cams.pop_front())
			args["shot_cam"] = ",".join(cams)
			_apply_view()
			cam_init = false
		return
	get_tree().quit()


## Frame timing for the diagnostics log: every 5 s (2 s with --stats) while flying, the average and slowest
## frame and how many frames missed the deadline (in VR the headset's refresh, e.g. 11.1 ms at 90 Hz).
func _perf_frame() -> void:
	var now := Time.get_ticks_usec()
	if perf["last"] > 0:
		var ms: float = (now - int(perf["last"])) / 1000.0
		perf["n"] += 1
		perf["sum"] += ms
		perf["worst"] = maxf(perf["worst"], ms)
		if ms > _frame_budget_ms() * 1.5:
			perf["late"] += 1
		perf["t"] += ms / 1000.0
	perf["last"] = now
	if perf["t"] >= (2.0 if args.has("stats") else 5.0):
		var n: float = maxf(perf["n"], 1.0)
		perf["fps"] = 1000.0 / (perf["sum"] / n)
		perf["late_pc"] = 100.0 * perf["late"] / n
		if state == "fly" and (vr_active or args.has("stats")):
			Diag.write("timing%s: %.0f fps, avg %.1f ms, slowest %.1f ms, %d of %d frames late (over %.1f ms) | graphics card %.1f ms, resolution %d%% | flight %.2f ms, world %.2f ms, panel %.2f ms, panel draw %.2f ms x%d" % [
				" (VR %d Hz)" % roundi(_vr_hz()) if vr_active else "", 1000.0 / (perf["sum"] / n), perf["sum"] / n, perf["worst"],
				perf["late"], perf["n"], _frame_budget_ms() * 1.5, perf["gpu"], roundi(vr_scale * 100.0), perf["fm"] / n / 1000.0, perf["world"] / n / 1000.0, perf["instr"] / n / 1000.0, BulldogPanel.draw_us / n / 1000.0, BulldogPanel.draw_n])
			BulldogPanel.draw_us = 0
			BulldogPanel.draw_n = 0
		if vr_panel != null and vr_panel.shown:
			ui.set_vr(true, _vr_hz_label())   # keep the smoothness readout up to date
		for k in ["n", "sum", "worst", "late", "t", "fm", "world", "instr"]:
			perf[k] = 0 if k in ["n", "late"] else 0.0


## Your hands in VR (v1.18.0: small balls, see vr_hand.gd) follow the controllers. Near the stick (right) or
## throttle (left) they count as holding it (k), which stops them pressing the spaceship's buttons by accident.
func _update_hands(dt: float) -> void:
	var bd: Bulldog = plane.bulldog if plane != null and mode == null else null
	for side in ["l", "r"]:
		var h: VRHand = hand_l if side == "l" else hand_r
		var c: XRController3D = xr_left if side == "l" else xr_right
		if h == null:
			continue
		var tracked := c != null and c.get_is_active() and c.get_has_tracking_data()
		h.visible = tracked
		if not tracked:
			continue
		var free := c.global_transform
		var grip := Transform3D()
		var reach := 0.0
		if mode != null:
			var gr: Array = mode.grip(side)
			grip = gr[0]
			reach = gr[1]
		elif bd != null:
			grip = bd.stick_grip() if side == "r" else bd.throttle_grip()
			reach = 0.2 if side == "r" else 0.13
		var near := reach > 0.0 and free.origin.distance_to(grip.origin) < reach
		hand_on[side] = move_toward(float(hand_on[side]), 1.0 if near else 0.0, dt * 6.0)
		var k: float = hand_on[side]
		h.place(free)   # v1.18.0: a ball at your real hand (it no longer snaps onto the stick or throttle)
		var press := maxf(c.get_float("grip"), c.get_float("trigger"))
		# v1.16.0: the spaceship's buttons: over the console the hand points a finger, and the fingertip presses
		var touch := 0
		if mode != null and k < 0.3 and state == "fly" and not paused:
			touch = mode.touch(side, h.fingertip())
			if touch == 2:
				c.trigger_haptic_pulse("haptic", 0.0, 0.8, 0.07, 0.0)
		point_k[side] = move_toward(float(point_k[side]), 1.0 if touch > 0 else 0.0, dt * 8.0)
		h.set_curl(lerpf(0.3 + 0.7 * press, 1.0, k))
		h.set_point(float(point_k[side]) * (1.0 - k))


## Keeps VR smooth on any graphics card: if a frame takes the graphics card more than 85% of the time the
## headset allows, the 3D picture is drawn at a slightly lower resolution (down to 70%); when there is
## plenty of time again it goes back up. Checked twice a second.
func _vr_auto_resolution(delta: float) -> void:
	if vr_view == null:
		return
	var rid := vr_view.get_viewport_rid()
	var gpu := RenderingServer.viewport_get_measured_render_time_gpu(rid)
	if gpu <= 0.0:
		return
	gpu_acc["sum"] += gpu
	gpu_acc["n"] += 1
	gpu_acc["t"] += delta
	if gpu_acc["t"] < 0.5:
		return
	var avg: float = gpu_acc["sum"] / maxf(gpu_acc["n"], 1.0)
	perf["gpu"] = avg
	var budget := 1000.0 / _vr_hz()
	var was := vr_scale
	if avg > budget * 0.85 and vr_scale > 0.7:
		vr_scale = maxf(0.7, vr_scale - 0.05)
		gpu_acc["calm"] = 0
	elif avg < budget * 0.65 and vr_scale < 1.0:
		gpu_acc["calm"] += 1
		if gpu_acc["calm"] >= 4:
			vr_scale = minf(1.0, vr_scale + 0.05)
			gpu_acc["calm"] = 0
	else:
		gpu_acc["calm"] = 0
	if vr_scale != was:
		vr_view.scaling_3d_scale = vr_scale
		Diag.write("VR resolution %d%% (graphics card %.1f ms of %.1f ms)" % [roundi(vr_scale * 100.0), avg, budget])
	gpu_acc["sum"] = 0.0
	gpu_acc["n"] = 0
	gpu_acc["t"] = 0.0


func _vr_rates() -> Array:
	var xr := XRServer.find_interface("OpenXR")
	if xr == null or not xr.is_initialized() or not xr.has_method("get_available_display_refresh_rates"):
		return []
	var out: Array = []
	for r in xr.get_available_display_refresh_rates():
		out.append(float(r))
	out.sort()
	return out


## Asks the headset for the refresh rate picked in the VR menu (only when picked there; otherwise the rate
## set in the Quest Link app is used). The game must finish each frame within 1/rate of a second, or you feel a judder.
func _apply_vr_hz() -> void:
	var rates := _vr_rates()
	var want := float(Settings.get_value("vr_hz"))
	var xr := XRServer.find_interface("OpenXR")
	Diag.write("VR refresh rates offered: %s; current %.0f Hz; wanted %.0f Hz" % [str(rates), _vr_hz(), want])
	for r in rates:
		if absf(float(r) - want) < 1.0:
			xr.set("display_refresh_rate", float(r))
			Diag.write("VR refresh rate set to %.0f Hz" % float(r))
			return


func _vr_hz() -> float:
	var xr := XRServer.find_interface("OpenXR")
	if xr != null and xr.is_initialized() and xr.has_method("get_display_refresh_rate"):
		var hz: float = xr.get_display_refresh_rate()
		if hz > 1.0:
			return hz
	return 90.0


func _frame_budget_ms() -> float:
	return 1000.0 / (_vr_hz() if vr_active else 60.0)


func _handle_event(ev: Dictionary) -> void:
	if ev["type"] == "touchdown":
		var fpm := int(float(ev["sink"]) * FPM)
		var r := "Smooth" if fpm < 120 else ("Good" if fpm < 300 else ("Firm" if fpm < 500 else "Hard"))
		_toast("Touchdown: %d ft/min (%s)" % [fpm, r], 3.5)
	elif ev["type"] == "crash":
		end_flight("Crashed", "Flight over", "%s. Take another go: be gentle with the controls, and keep your speed up on approach." % ev["reason"], "")


func _check_gate(prev: Vector3) -> void:
	var g: Dictionary = world.gates[gate["next"]]
	var nx: float = g["nx"]
	var nz: float = g["nz"]
	var d0: float = (prev.x - g["x"]) * nx + (prev.z - g["z"]) * nz
	var d1: float = (fm.pos.x - g["x"]) * nx + (fm.pos.z - g["z"]) * nz
	if d0 < 0.0 and d1 >= 0.0:
		var t: float = d0 / (d0 - d1)
		var p := prev.lerp(fm.pos, t)
		if Vector3(p.x - g["x"], p.y - g["y"], p.z - g["z"]).length() < float(g["r"]) * 0.96:
			gate["next"] += 1
			if gate["next"] >= world.gates.size():
				gate["done"] = true
				var best := Settings.best_time(str(Settings.get_value("aircraft")))
				var nb: bool = best <= 0.0 or gate["t"] < best
				if nb:
					Settings.set_best_time(str(Settings.get_value("aircraft")), gate["t"])
				world.set_gates(true, gate["next"])
				end_flight("Course complete", "Gate run", "New best time for this aircraft!" if nb else "Best: " + _fmt_time(best), _fmt_time(gate["t"]))
			else:
				world.set_gates(true, gate["next"])
				_toast("Gate %d  %s" % [gate["next"], _fmt_time(gate["t"])], 1.5)
		else:
			_toast("Missed the gate: turn back and fly through the ring", 2.5)


func _fmt_time(s: float) -> String:
	return "%d:%04.1f" % [int(s / 60.0), fmod(s, 60.0)]


func _update_hud() -> void:
	var i := fm.i
	ui.l_speed.text = str(int(round(float(i["ias"]) * KT)))
	ui.l_hdg.text = "%03d°" % (int(round(float(i["heading"]))) % 360)
	ui.l_alt.text = str(int(round(float(i["alt_msl"]) * FT)))
	ui.l_vs.text = "%d FT/MIN" % (int(round(float(i["vs"]) * FPM / 10.0)) * 10)
	ui.thr_bar.value = throttle
	var tpc := roundi(absf(trim) / 0.5 * 100.0)
	ui.tag_flaps.text = "FLAPS %d%%" % int(round(float(i["flaps"]) * 100.0)) + ("" if tpc == 0 else "  TRIM %s %d%%" % ["UP" if trim > 0.0 else "DOWN", tpc])
	ui.tag_brake.add_theme_color_override("font_color", Color("#ff4c00") if inp["brake"] > 0.1 else GameUI.MUTED)
	ui.adi.set_data({"pitch": i["pitch"], "roll": i["roll"], "ias": 0.0, "vmax": 200.0, "alt": 0.0, "vs": 0.0, "heading": 0.0, "throttle": 0.0, "rpm": 0.0, "rpm_max": 1.0, "flaps": 0.0, "stall": false})
	if gate["active"]:
		var g: Dictionary = world.gates[mini(gate["next"], world.gates.size() - 1)]
		ui.l_gate.text = "Finished" if gate["done"] else "Gate %d/%d" % [gate["next"] + 1, world.gates.size()]
		var dist := Vector2(g["x"] - fm.pos.x, g["z"] - fm.pos.z).length()
		ui.l_gate_t.text = _fmt_time(gate["t"]) + ("" if gate["done"] else "  ·  %d m" % int(dist))
		ui.arrow_angle = rad_to_deg(atan2(g["x"] - fm.pos.x, -(g["z"] - fm.pos.z))) - float(i["heading"])
		ui.arrow.queue_redraw()
	var m := ""
	var warn := false
	if fm.crashed:
		m = ""
	elif i["stall_warn"] and not i["on_ground"]:
		m = "STALL"
		warn = true
	elif not i["on_ground"] and i["alt_agl"] < 70.0 and i["vs"] < -7.0:
		m = "PULL UP"
		warn = true
	elif i["on_ground"] and i["ias"] > fm.spec["vr"] * 1.08 and i["ias"] < fm.spec["vr"] * 1.5 and fm.engine > 0.8:
		m = "ROTATE"
	ui.set_message(m, warn)
	if vr_active and not paused:
		if m != "":
			_vr_text(m)
			vr_warn = true
		elif vr_warn:
			_vr_text("")   # clear STALL / PULL UP once it's over
			vr_warn = false


func _update_instruments() -> void:
	var i := fm.i
	plane.set_instruments({
		"ias": float(i["ias"]) * KT, "vmax": 400.0 if fm.spec["key"] == "fighter" else 200.0, "alt": float(i["alt_msl"]) * FT, "vs": float(i["vs"]) * FPM,
		"heading": i["heading"], "pitch": i["pitch"], "roll": i["roll"], "throttle": throttle, "rpm": i["rpm"], "rpm_max": fm.spec["rpmMax"], "flaps": i["flaps"], "stall": i["stall"],
		"g": i["g"], "slip": i["slip"], "turn": -fm.w.y / FlightModel.D2R, "mover": tel.xp.light(),
	})
	if plane.yoke != null and plane.bulldog == null:
		plane.yoke.rotation.z = -float(inp["roll"]) * 0.5
		plane.yoke.rotation.x = float(inp["pitch"]) * 0.18


# ------------------------------------------------------------ camera
func _update_camera(dt: float) -> void:
	var P := plane.position
	var Q := plane.quaternion
	var spec: Dictionary = fm.spec
	if vr_active:
		_auto_recentre()
		return
	cam.current = true
	cam.near = 0.1 if cam_mode == "cockpit" else 0.6
	if args.has("view_at") and state == "fly":
		# test option --view_at=x,h,z,yaw,pitch[,fov] (v1.23.0): a fixed camera anywhere, h metres above the ground,
		# yaw clockwise from north and pitch in degrees; several views (one per later picture) separated by ";"
		var views: PackedStringArray = str(args["view_at"]).split(";")
		var vi := clampi(shot_index, 0, views.size() - 1)
		var a: PackedStringArray = views[vi].split(",")
		var vx := float(a[0])
		var vz := float(a[2])
		var vp := Vector3(vx, world.terrain.height(vx, vz) + float(a[1]), vz)
		cam.global_transform = Transform3D(Basis.from_euler(Vector3(deg_to_rad(float(a[4])), -deg_to_rad(float(a[3])), 0.0), EULER_ORDER_YXZ), vp)
		cam.fov = float(a[5]) if a.size() > 5 else 60.0
		cam.near = 0.2
		return
	if state == "menu":
		orbit_yaw += dt * 0.12
		var d := 19.0 if spec["key"] == "fighter" else 16.0
		var pos := Vector3(P.x + sin(orbit_yaw) * d, P.y + 4.5, P.z + cos(orbit_yaw) * d)
		var right := Vector3(cos(orbit_yaw), 0, -sin(orbit_yaw))
		var tgt := P + Vector3(0, 1.2, 0) - right * 4.5
		cam.global_transform = Transform3D(Basis.looking_at((tgt - pos).normalized(), Vector3.UP), pos)
		return
	if cam_mode == "cockpit":
		var e: Vector3 = Q * spec["eye"]
		var base_pitch := -0.2 if plane.bulldog != null else 0.0   # Bulldog: look slightly down so the panel shows on a monitor
		var look_b := Basis.from_euler(Vector3(look.y + base_pitch, look.x, 0))
		cam.global_transform = Transform3D(Basis(Q) * look_b, P + e)
	elif cam_mode == "orbit":
		var dd := orbit_dist * (1.2 if spec["key"] == "fighter" else 1.0)
		var pos2 := Vector3(P.x + sin(orbit_yaw) * cos(orbit_pitch) * dd, P.y + sin(orbit_pitch) * dd, P.z + cos(orbit_yaw) * cos(orbit_pitch) * dd)
		cam.global_transform = Transform3D(Basis.looking_at((P - pos2).normalized(), Vector3.UP), pos2)
	else:
		if not cam_init:
			cam_q = Q
			cam_init = true
		cam_q = cam_q.slerp(Q, 1.0 - exp(-dt * 3.5))
		var back := Vector3(0, 3.2 if spec["key"] == "fighter" else 2.7, 14.0 if spec["key"] == "fighter" else 11.5)
		var pos3 := P + cam_q * back
		var up := Vector3.UP.lerp(cam_q * Vector3.UP, 0.3).normalized()
		var tgt2 := P + Q * Vector3(0, 0.9, -7.0)
		cam.global_transform = Transform3D(Basis.looking_at((tgt2 - pos3).normalized(), up), pos3)
	var gy := world.terrain.height(cam.global_position.x, cam.global_position.z) + 0.6
	if cam.global_position.y < gy:
		cam.global_position.y = gy


# ------------------------------------------------------------ Racing and Space
func _process_mode(dt: float, delta: float) -> void:
	run_time += dt
	_vr_panel_tick(dt)
	if state == "menu":
		mode.idle(dt)
		orbit_yaw += dt * 0.15
	_controls_tick()
	if state == "fly" or state == "ended":
		_poll_buttons()
	if mode is ShipMode:
		var vc: Node3D = xr_cam if vr_active and xr_cam != null else cam
		(mode as ShipMode).look_dir = -vc.global_transform.basis.z   # what you look at, for HYPERSPEED (v1.18.0)
	if (state == "fly" or state == "ended") and not paused:
		var mi := _read_mode_input(dt) if state == "fly" else {"steer": 0.0, "throttle": 0.0, "brake": 0.6, "pitch": 0.0, "roll": 0.0, "yaw": 0.0, "fire": false, "boost": false}
		var t0 := Time.get_ticks_usec()
		mode.step(dt, mi)
		perf["fm"] += Time.get_ticks_usec() - t0
		if mode.thr_set >= 0.0:
			space_thr = mode.thr_set   # the game set the throttle (autopilot, landing)
			mode.thr_set = -1.0
		tel.push_frame(mode.tel_frame, run_time)
	if state == "fly":
		mode.hud(ui)
		if vr_active and not paused:
			var m: String = ui.msg_label.text if ui.msg_label.visible else ""
			if m != "":
				_vr_text(m)
				vr_warn = true
			elif vr_warn:
				_vr_text("")
				vr_warn = false
	if vr_active and xr_origin != null:
		_auto_recentre()
		mcomp.poll()
		_keep_in_seat()
		xr_origin.transform = Transform3D(Basis(), vr_base) * mcomp.correction(vr_pivot)
		XRServer.world_origin = xr_origin.global_transform   # same frame as the vehicle moved (no lag)
		vr_view_origin.global_transform = xr_origin.global_transform
		_update_hands(dt)
		_vr_auto_resolution(delta)
		mode.follow_camera(xr_cam.global_position)
	else:
		cam.current = true
		mode.place_camera(cam, cam_mode, dt, {"yaw": orbit_yaw, "pitch": orbit_pitch, "dist": orbit_dist, "look": look})
	if mode.uses_world():
		var cp := xr_cam.global_position if vr_active and xr_cam != null else cam.global_position
		world.focus = Vector2(cp.x, cp.z)
		world.focus_agl = 500.0   # no building crash checks
		world.update_world(dt, cp)
	_set_fade(mode.fade_color() if state != "menu" else Color(0, 0, 0, 0))
	var snd: Array = mode.sound()
	synth.set_state(float(snd[0]), float(snd[2]), false, state == "fly" and not paused and bool(Settings.get_value("sound")))
	var f: Dictionary = mode.tel_frame
	if not f.is_empty():
		ui.tel_label.text = "Rig link: %s\nFlyPT Mover: %s\npitch %.1f°  roll %.1f°  yaw rate %.1f°/s\nsurge %.2fg  sway %.2fg  heave %.2fg" % [tel.status, tel.xp.status, f["att"]["pitch_deg"], f["att"]["roll_deg"], f["rate"]["yaw_dps"], f["g_felt"]["surge"], f["g_felt"]["sway"], f["g_felt"]["heave"]]
	ui.set_status.text = "Status: " + tel.status + "\nFlyPT Mover: " + tel.xp.status


## Controls for Racing and Space, from the keyboard, a gamepad and the VR controllers.
func _read_mode_input(dt: float) -> Dictionary:
	var out := {"steer": 0.0, "throttle": 0.0, "brake": 0.0, "pitch": 0.0, "roll": 0.0, "yaw": 0.0, "fire": false, "boost": false}
	var pads := Input.get_connected_joypads()
	var pad := -1 if pads.is_empty() or _has_map() else int(pads[0])
	var vl := xr_left if vr_active and xr_left != null and xr_left.get_is_active() else null
	var vrr := xr_right if vr_active and xr_right != null and xr_right.get_is_active() else null
	if vrr != null:
		if _edge("vB", vrr.is_button_pressed("by_button")):
			_recentre_vr()
	if vl != null:
		if _edge("vX", vl.is_button_pressed("ax_button")):
			_pause(true)
		if _edge("vY", vl.is_button_pressed("by_button")):
			start_game()
	var hm := _has_map()
	if args.has("autopilot") and mode is RaceMode:
		return (mode as RaceMode).autopilot()   # test option: the car drives itself
	if game == "race":
		var ks := Keys.val("steer_right", hm) - Keys.val("steer_left", hm)
		mkb["steer"] = _approach(mkb["steer"], ks, 3.2 if ks != 0.0 else 5.0, dt)
		var steer: float = mkb["steer"]
		var thr := Keys.val("accel", hm)
		var brk := Keys.val("race_brake", hm)
		if pad >= 0:
			steer += _dz(Input.get_joy_axis(pad, JOY_AXIS_LEFT_X)) * _inv("invert_steer")
			thr = maxf(thr, Input.get_joy_axis(pad, JOY_AXIS_TRIGGER_RIGHT))
			brk = maxf(brk, Input.get_joy_axis(pad, JOY_AXIS_TRIGGER_LEFT))
		if vrr != null:
			thr = maxf(thr, vrr.get_float("trigger"))
			steer += _dz(vrr.get_vector2("primary").x)
		if vl != null:
			brk = maxf(brk, vl.get_float("trigger"))
			steer += _dz(vl.get_vector2("primary").x)
		var ms := _mapped("steer")
		var ma := _mapped("accel")
		var mb := _mapped("brake")
		if not is_nan(ms):
			steer += ms * _inv("invert_steer")
		if bool(Settings.get_value("pedals_swap")):
			var tmp := ma
			ma = mb
			mb = tmp
		if not is_nan(ma):
			thr = maxf(thr, ma)
		if not is_nan(mb):
			brk = maxf(brk, mb)
		out["steer"] = clampf(steer, -1.0, 1.0)
		out["throttle"] = clampf(thr, 0.0, 1.0)
		out["brake"] = clampf(brk, 0.0, 1.0)
		return out
	# the spaceship's buttons (v1.16.0): keyboard, gamepad and VR controller buttons do the same as the console
	var press: Array = []
	var santa := game == "santa"
	if not santa:
		for id in ["hyper", "x10", "next", "prev", "land", "auto", "lights", "sp_assist"]:
			if _edge("a_" + id, Keys.down(id, hm)):
				press.append("assist" if id == "sp_assist" else id)
	if vrr != null and not santa:
		if _edge("vA", vrr.is_button_pressed("ax_button")):
			press.append("x10")
		if _edge("vRS", vrr.is_button_pressed("primary_click")):
			press.append("hyper")
	if vl != null and not santa and _edge("vLS", vl.is_button_pressed("primary_click")):
		press.append("next")
	if args.has("stunt") and _edge("stunt_auto", run_time > 3.0):
		press.append("auto")   # test option: the spaceship's autopilot flies it up to space
	out["press"] = press
	# space: like the aircraft (W/S nose, A/D roll, Q/E yaw), plus guns and boost
	var tp := Keys.val("pitch_up", hm) - Keys.val("pitch_down", hm)
	var tr := Keys.val("roll_right", hm) - Keys.val("roll_left", hm)
	var ty := Keys.val("yaw_right", hm) - Keys.val("yaw_left", hm)
	kb["pitch"] = _approach(kb["pitch"], tp, 3.0 if tp != 0.0 else 5.0, dt)
	kb["roll"] = _approach(kb["roll"], tr, 3.5 if tr != 0.0 else 5.0, dt)
	kb["yaw"] = _approach(kb["yaw"], ty, 4.0 if ty != 0.0 else 6.0, dt)
	var pitch: float = 0.0
	var roll: float = 0.0
	var yaw: float = 0.0
	var thr_axis := Keys.val("thr_up", hm) - Keys.val("thr_down", hm)
	# Santa's sleigh (v1.28.0): the fire controls drop a present (Space, the A button, a trigger, the left mouse button)
	var fire := Keys.down("drop" if santa else "fire", hm) or Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
	var boost := Keys.down("boost", hm)
	if pad >= 0:
		roll += _dz(Input.get_joy_axis(pad, JOY_AXIS_RIGHT_X)) * _inv("invert_roll")
		pitch += _dz(Input.get_joy_axis(pad, JOY_AXIS_RIGHT_Y))
		yaw += _dz(Input.get_joy_axis(pad, JOY_AXIS_LEFT_X)) * _inv("invert_yaw")
		thr_axis += -_dz(Input.get_joy_axis(pad, JOY_AXIS_LEFT_Y))
		fire = fire or Input.get_joy_axis(pad, JOY_AXIS_TRIGGER_RIGHT) > 0.4
		boost = boost or Input.get_joy_axis(pad, JOY_AXIS_TRIGGER_LEFT) > 0.4
	if vrr != null:
		var r2 := vrr.get_vector2("primary")
		roll += _dz(r2.x)
		pitch += -_dz(r2.y)
		fire = fire or vrr.get_float("trigger") > 0.5
		var aim := _ship_aim(vrr)
		pitch += aim.x
		yaw += aim.y
		roll += aim.z
	if vl != null:
		var l2 := vl.get_vector2("primary")
		yaw += _dz(l2.x)
		thr_axis += _dz(l2.y)
		boost = boost or vl.get_float("trigger") > 0.5
	var inv := -1.0 if Settings.get_value("invert") else 1.0
	space_thr = clampf(space_thr + thr_axis * 0.8 * dt, 0.0, 1.0)
	for e in [["roll", "r"], ["pitch", "p"], ["rudder", "y"]]:
		var mv := _mapped(e[0])
		if not is_nan(mv):
			if e[1] == "r":
				roll += mv * _inv("invert_roll")
			elif e[1] == "p":
				pitch += mv
			else:
				yaw += mv * _inv("invert_yaw")
	var mth := _mapped("throttle")
	if not is_nan(mth) and thr_axis == 0.0:
		space_thr = mth
	var mf := _mapped("fire")
	if not is_nan(mf) and mf > 0.5:
		fire = true
	if mode != null and mode.thr_set >= 0.0:
		space_thr = mode.thr_set
	out["pitch"] = clampf(kb["pitch"] + pitch * inv, -1.0, 1.0)
	out["roll"] = clampf(kb["roll"] + roll, -1.0, 1.0)
	out["yaw"] = clampf(kb["yaw"] + yaw, -1.0, 1.0)
	out["throttle"] = space_thr
	out["fire"] = fire or args.has("autopilot")
	out["boost"] = boost
	if santa:
		out["drop"] = fire or (vrr != null and vrr.is_button_pressed("ax_button")) or (vl != null and vl.get_float("trigger") > 0.5) \
			or (pad >= 0 and Input.get_joy_axis(pad, JOY_AXIS_TRIGGER_LEFT) > 0.4)
		out["boost"] = false
		out["fire"] = false
	return out


## Spaceship in VR (v1.17.0): hold the right grip and point the controller where you want to fly. The ship turns
## towards it and banks into the turn by itself, so one hand does all the aiming (the trigger still fires, the left
## stick is the power). The direction you point when you squeeze is "straight ahead"; move the hand from there
## (up/down: nose up/down, left/right: turn). Full turn rate at 22 degrees; nothing within 3 degrees of the middle.
## Returns (pitch, yaw, roll) inputs, -1..1.
var aim_ref := Vector3.ZERO
func _ship_aim(c: XRController3D) -> Vector3:
	var held := c.get_float("grip") > 0.55
	if not held or mode == null or mode.vehicle == null:
		aim_ref = Vector3.ZERO
		return Vector3.ZERO
	var vb := mode.vehicle.global_transform.basis.orthonormalized()
	var d := vb.inverse() * (-c.global_transform.basis.z).normalized()   # where the hand points, in the ship's frame
	if aim_ref == Vector3.ZERO:
		aim_ref = d
		if not aim_hint_shown:
			aim_hint_shown = true
			_toast("Pointing to fly: move your right hand where you want to go. Let go of the grip to fly straight on", 5.0)
		return Vector3.ZERO
	var dz := deg_to_rad(3.0)
	var full := deg_to_rad(22.0)
	var up_now := asin(clampf(d.y, -1.0, 1.0)) - asin(clampf(aim_ref.y, -1.0, 1.0))
	var right_now := wrapf(atan2(d.x, -d.z) - atan2(aim_ref.x, -aim_ref.z), -PI, PI)
	var shape := func(a: float) -> float: return signf(a) * clampf((absf(a) - dz) / (full - dz), 0.0, 1.0)
	var p_in: float = shape.call(up_now)
	var turn: float = shape.call(right_now)
	# bank into the turn: up to 60 degrees at full turn, rolled there smoothly
	var bank := atan2(-vb.x.y, vb.y.y)
	var r_in := clampf((turn * deg_to_rad(60.0) - bank) / 0.6, -1.0, 1.0)
	return Vector3(p_in + absf(turn) * 0.25, turn * 0.55, r_in)
var aim_hint_shown := false


## Fades the whole view to a colour (alpha 0 = clear): a small sphere round the camera (and the headset).
func _set_fade(c: Color) -> void:
	if c.a <= 0.003:
		if fader != null:
			fader.visible = false
		if fader_vr != null and is_instance_valid(fader_vr):
			fader_vr.visible = false
		return
	if fader == null:
		fader = _fade_sphere()
		cam.add_child(fader)
	if vr_active and xr_cam != null and (fader_vr == null or not is_instance_valid(fader_vr)):
		fader_vr = _fade_sphere()
		xr_cam.add_child(fader_vr)
	for f in [fader, fader_vr]:
		if f != null and is_instance_valid(f):
			(f as MeshInstance3D).visible = true
			((f as MeshInstance3D).material_override as StandardMaterial3D).albedo_color = c


func _fade_sphere() -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.3
	sm.height = 0.6
	sm.radial_segments = 16
	sm.rings = 8
	mi.mesh = sm
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.no_depth_test = true
	m.render_priority = 120
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 10.0
	return mi


## Test option --switch_test: goes between the games and back several times (the way a person would, through
## the menu), so a crash when switching shows up in the log.
func _switch_test() -> void:
	var order := ["race", "flight", "race", "flight", "coaster", "flight", "space", "race", "flight", "santa", "space", "santa", "flight"]
	if str(args["switch_test"]) != "" and str(args["switch_test"]) != "true":
		order = Array(str(args["switch_test"]).split(","))
	for g in order:
		await get_tree().create_timer(6.0).timeout
		Diag.write("switch test: to the menu, then %s" % g)
		to_menu()
		await get_tree().create_timer(1.0).timeout
		Settings.data["game"] = g
		await showcase()
		await get_tree().create_timer(1.0).timeout
		await start_game()
		Diag.write("switch test: %s running" % g)
	Diag.write("switch test: done")
	get_tree().quit()


## Test option --ui_shot=/path/prefix: saves pictures of the loading screen and the main menu (no world) and quits.
func _ui_shot(prefix: String) -> void:
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
	DisplayServer.window_set_size(Vector2i(1600, 900))
	cam.environment = Environment.new()
	cam.environment.background_mode = Environment.BG_COLOR
	cam.environment.background_color = Color("#86a9cf")
	ui.set_progress(0.62, "Planting the woods")
	for i in 4:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(prefix + "-loading.png")
	ui.show_menu()
	ui.set_gpu_text("Graphics: NVIDIA GeForce RTX 4060 Laptop GPU  ·  forward_plus  ·  F11 for full screen.")
	for i in 4:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(prefix + "-menu.png")
	ui.show_lobby()
	for i in 4:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(prefix + "-lobby.png")
	ui.lobby.visible = false
	# v1.19.0: the Controls picture for each game, Change keys, and the list shown while playing
	for g in ["flight", "race", "space"]:
		ui.help_game = g
		ui.open_sheet(ui.help_sheet)
		for i in 4:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(prefix + "-controls-" + g + ".png")
	ui.open_sheet(ui.keys_sheet)
	ui._cap_start("trim_up", 0)
	for i in 4:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(prefix + "-keys.png")
	ui._cap_end()
	ui.show_hud()
	ui.set_overlay_game("flight")
	ui.show_overlay(true)
	ui.toast("Trim: nose up 24%", 9.0)
	for i in 4:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(prefix + "-overlay.png")
	print("ui shots saved: ", prefix)
	get_tree().quit()


## Test option --key_test (with --auto, runs headless): presses real keys while flying and checks trim, a
## changed key, the Change keys screen, the on-screen help and pause. Prints PASS/FAIL lines and quits.
func _key_test() -> void:
	var fails := 0
	var chk := func(ok: bool, what: String) -> int:
		print(("PASS " if ok else "FAIL ") + what)
		return 0 if ok else 1
	var key := func(code: Key, down: bool) -> void:
		var ev := InputEventKey.new()
		ev.physical_keycode = code
		ev.keycode = code
		ev.pressed = down
		Input.parse_input_event(ev)
	var frames := func(n: int) -> void:
		for i in n:
			await get_tree().process_frame
	Keys.reset_all()
	Settings.data["help_overlay"] = false
	await frames.call(20)
	fails += chk.call(state == "fly" and mode == null, "flying (state %s)" % state)
	key.call(KEY_BRACKETRIGHT, true)
	await frames.call(30)
	key.call(KEY_BRACKETRIGHT, false)
	await frames.call(2)
	var up := trim
	fails += chk.call(up > 0.01, "holding ] trims nose up (%.3f)" % up)
	fails += chk.call(ui.toast_label.visible and ui.toast_label.text.begins_with("Trim: nose up"), "the screen shows it: " + ui.toast_label.text)
	await frames.call(10)
	fails += chk.call(is_equal_approx(trim, up), "trim stays where it was left")
	key.call(KEY_BRACKETLEFT, true)
	await frames.call(60)
	key.call(KEY_BRACKETLEFT, false)
	await frames.call(2)
	fails += chk.call(trim < 0.0, "holding [ trims nose down (%.3f)" % trim)
	key.call(KEY_BACKSLASH, true)
	await frames.call(2)
	key.call(KEY_BACKSLASH, false)
	await frames.call(2)
	fails += chk.call(trim == 0.0, "\\ puts the trim back to the middle")
	# Change keys: click the "Flaps" box, press G; then G works the flaps and F doesn't
	ui.open_sheet(ui.keys_sheet)
	ui._cap_start("flaps", 0)
	key.call(KEY_G, true)
	await frames.call(2)
	key.call(KEY_G, false)
	await frames.call(2)
	ui.close_sheet(ui.keys_sheet)
	fails += chk.call(Keys.keys_of("flaps")[0] == KEY_G and not ui.capturing(), "Change keys: flaps set to G")
	fails += chk.call(flaps_idx == 0, "the key pressed to set it didn't also work the flaps")
	fails += chk.call(Settings.get_value("binds") == Keys.over and Keys.changed(), "the change is saved")
	key.call(KEY_G, true)
	await frames.call(2)
	key.call(KEY_G, false)
	await frames.call(2)
	fails += chk.call(flaps_idx == 1, "G now works the flaps")
	key.call(KEY_F, true)
	await frames.call(2)
	key.call(KEY_F, false)
	await frames.call(2)
	fails += chk.call(flaps_idx == 1, "F no longer does")
	# the controls list
	key.call(KEY_F1, true)
	await frames.call(2)
	key.call(KEY_F1, false)
	await frames.call(2)
	fails += chk.call(ui.overlay.visible and bool(Settings.get_value("help_overlay")), "F1 shows the controls list")
	var has_g := false
	for l in ui.overlay_lines("flight"):
		if l[1] == "Flaps" and l[0] == ["G"]:
			has_g = true
	fails += chk.call(has_g, "the list shows the changed key")
	key.call(KEY_F1, true)
	await frames.call(2)
	key.call(KEY_F1, false)
	await frames.call(2)
	fails += chk.call(not ui.overlay.visible, "F1 hides it again")
	# pause and Esc
	key.call(KEY_P, true)
	await frames.call(2)
	key.call(KEY_P, false)
	await frames.call(2)
	fails += chk.call(paused, "P pauses")
	key.call(KEY_ESCAPE, true)
	await frames.call(2)
	key.call(KEY_ESCAPE, false)
	await frames.call(2)
	fails += chk.call(not paused, "Esc carries on")
	Keys.reset_all()
	Settings.data["help_overlay"] = false
	Settings.set_value("binds", {})
	print("FAILED: %d" % fails if fails > 0 else "ALL PASSED")
	get_tree().quit(1 if fails > 0 else 0)


## Test option --test_panel (runs headless, before anything else): the VR menu panel passes clicks and
## stick/A presses to the real menus. Prints PASS/FAIL lines and quits.
func _test_panel() -> void:
	var got := {}
	ui.setting_changed.connect(func(k: String, v): got[k] = v)
	ui.fly_pressed.connect(func(vr: bool): got["fly"] = vr)
	var origin := XROrigin3D.new()
	add_child(origin)
	var p := VRPanel.new()
	origin.add_child(p)
	p.setup(ui, self, origin)
	ui.loading.visible = false
	ui.show_menu()
	await get_tree().process_frame
	await get_tree().process_frame
	p.show_panel(true, Transform3D())
	var want := "space" if str(Settings.get_value("game")) != "space" else "race"
	var btn: Button = null
	for e in ui.seg_buttons["game"]:
		if e[0] == want:
			btn = e[1]
	var c := btn.get_global_rect().get_center()
	p._click(c, null)   # what a trigger pull does
	await get_tree().process_frame
	print(("PASS" if got.get("game") == want else "FAIL") + " pointer click on the %s button (got %s)" % [want, str(got.get("game"))])
	var cut := []
	for b in ui.menu.find_children("*", "Button", true, false):
		if (b as Button).is_visible_in_tree() and (b as Button).get_global_rect().end.y > VRPanel.PX.y:
			cut.append((b as Button).text)
	print(("PASS" if cut.is_empty() else "FAIL") + " every menu button fits on the VR panel " + str(cut))
	for name in ["Settings", "Controls"]:
		var mb: Button = null
		for b in ui.menu.find_children("*", "Button", true, false):
			if (b as Button).text == name:
				mb = b
		ui.hide_sheets()
		await get_tree().process_frame
		var mc := mb.get_global_rect().get_center()
		var hov := ""
		p._click(mc, null)
		await get_tree().process_frame
		var sheet: Control = ui.settings_sheet if name == "Settings" else ui.help_sheet
		print(("PASS" if sheet.visible else "FAIL") + " pointer click on %s at %s opens it" % [name, str(mc)])
	ui.hide_sheets()
	await get_tree().process_frame
	p._focus_first()
	await get_tree().process_frame
	p._push_action("ui_accept")
	await get_tree().process_frame
	print(("PASS" if got.has("fly") else "FAIL") + " A presses the highlighted button (%s)" % str(got))
	ui.show_lobby()
	await get_tree().process_frame
	await get_tree().process_frame
	var card: Button = ui.seg_buttons["rig"][2][1]
	var cc := card.get_global_rect().get_center()
	p._click(cc, null)   # what a trigger pull does
	await get_tree().process_frame
	print(("PASS" if got.get("rig") == "ride" and not ui.lobby.visible else "FAIL") + " set-up screen: pointing at 'Hands-free ride' picks it (got %s)" % str(got.get("rig")))
	ui.set_rig("wheel")
	var shown := []
	for e in ui.seg_buttons["game"]:
		if (e[1] as Button).visible:
			shown.append(e[0])
	print(("PASS" if shown == ["race"] else "FAIL") + " steering wheel set-up shows only Racing (%s)" % str(shown))
	p.teardown()
	await get_tree().process_frame
	print(("PASS" if ui.get_parent() == self else "FAIL") + " menus back on the laptop screen after VR")
	get_tree().quit()


# ------------------------------------------------------------ the simulator's own controls (joystick, wheel, pedals)
## -1 when a joystick/wheel/gamepad direction is set to Inverted in Settings (not the keyboard or VR controllers).
func _inv(key: String) -> float:
	return -1.0 if Settings.get_value(key) else 1.0


func _rig_map() -> Dictionary:
	var m = Settings.get_value("rig_map")
	return m if m is Dictionary else {}


func _has_map() -> bool:
	return not _rig_map().is_empty()


func _map_device(e: Dictionary) -> int:
	var pads := Input.get_connected_joypads()
	for id in pads:
		if Input.get_joy_name(id) == str(e.get("name", "")):
			return id
	return int(e.get("dev", -1)) if int(e.get("dev", -1)) in pads else -1


## A control learned in "Set up controls", 0..1 (pedals, throttle) or -1..1 (stick, wheel); NAN if not set up.
func _mapped(action: String) -> float:
	var map := _rig_map()
	if not map.has(action):
		return NAN
	var e: Dictionary = map[action]
	var dev := _map_device(e)
	if dev < 0:
		return NAN
	if e.has("button"):
		return 1.0 if Input.is_joy_button_pressed(dev, int(e["button"])) else 0.0
	var raw := Input.get_joy_axis(dev, int(e["axis"]))
	var span: float = float(e["full"]) - float(e["rest"])
	if absf(span) < 0.05:
		return NAN
	var x: float = (raw - float(e["rest"])) / span
	var flip := bool(e.get("invert", false))   # v1.22.0: the Invert switch beside each control in Set up controls
	if action in BIPOLAR:
		return 0.0 if absf(x) < 0.04 else clampf(-x if flip else x, -1.0, 1.0)
	return clampf(1.0 - x if flip else x, 0.0, 1.0)


func _refresh_controls_sheet() -> void:
	ui.set_control_actions(RIG_ACTIONS.get(str(Settings.get_value("rig")), []))
	var map := _rig_map()
	for a in RIG_ACTIONS.get(str(Settings.get_value("rig")), []):
		var e: Dictionary = map.get(a[0], {})
		ui.set_control_invert(a[0], bool(e.get("invert", false)))


## The Invert switch beside a control in Set up controls (v1.22.0).
func _set_invert(action: String, on: bool) -> void:
	var map := _rig_map().duplicate(true)
	if not map.has(action):
		ui.ctl_info.text = "Set the control first, then choose Invert if it works the wrong way round."
		ui.set_control_invert(action, false)
		return
	var e: Dictionary = map[action]
	e["invert"] = on
	map[action] = e
	Settings.set_value("rig_map", map)
	Diag.write("Control %s inverted: %s" % [action, str(on)])
	ui.ctl_info.text = "%s: %s." % [action, "inverted (works the other way round)" if on else "normal"]


func _controls_tick() -> void:
	if ui.controls_sheet == null or not ui.controls_sheet.visible:
		return
	var map := _rig_map()
	for a in RIG_ACTIONS.get(str(Settings.get_value("rig")), []):
		var act: String = a[0]
		var v := _mapped(act)
		var st := "not set (keyboard / gamepad)"
		if learning == act:
			st = "move it now…"
		elif map.has(act):
			var e: Dictionary = map[act]
			st = ("button %d" % int(e["button"])) if e.has("button") else ("axis %d" % int(e["axis"]))
			if is_nan(v):
				st += " (not plugged in)"
		ui.set_control_row(act, st, 0.0 if is_nan(v) else v)


## "Set" in Set up controls: watches every axis and button of every plugged-in controller and keeps the one
## that moves most (8 seconds to do it).
func _learn(action: String) -> void:
	if action == "clear":
		Settings.set_value("rig_map", {})
		ui.ctl_info.text = "All controls cleared: the keyboard and gamepads work as normal."
		return
	if learning != "":
		return
	var info: Array = []
	for a in RIG_ACTIONS.get(str(Settings.get_value("rig")), []):
		if a[0] == action:
			info = a
	var pads := Input.get_connected_joypads()
	if pads.is_empty():
		ui.ctl_info.text = "No joystick, wheel or gamepad found. Plug it in (USB), wait a few seconds, then press Set again."
		return
	learning = action
	ui.ctl_info.text = "%s: %s, then let go." % [info[1], info[2]]
	var base := {}
	var btn0 := {}
	for id in pads:
		for ax in JOY_AXIS_SDL_MAX:
			base[Vector2i(id, ax)] = Input.get_joy_axis(id, ax)
		for b in 32:
			btn0[Vector2i(id, b)] = Input.is_joy_button_pressed(id, b)
	var best_k := Vector2i(-1, -1)
	var best_d := 0.0
	var best_v := 0.0
	var t := 0.0
	var found := {}
	while t < 8.0:
		await get_tree().process_frame
		t += get_process_delta_time()
		if action == "fire" or action.ends_with("_btn"):
			for k in btn0.keys():
				if Input.is_joy_button_pressed(k.x, k.y) and not btn0[k]:
					found = {"name": Input.get_joy_name(k.x), "dev": k.x, "button": k.y}
			if not found.is_empty():
				break
			continue
		for k in base.keys():
			var val := Input.get_joy_axis(k.x, k.y)
			var d := absf(val - float(base[k]))
			if d > best_d:
				best_d = d
				best_k = k
				best_v = val
		if best_d > 0.5 and t > 1.0:
			# keep watching for a moment to catch the full movement
			var t2 := 0.0
			while t2 < 0.6:
				await get_tree().process_frame
				t2 += get_process_delta_time()
				var val2 := Input.get_joy_axis(best_k.x, best_k.y)
				if absf(val2 - float(base[best_k])) > absf(best_v - float(base[best_k])):
					best_v = val2
			found = {"name": Input.get_joy_name(best_k.x), "dev": best_k.x, "axis": best_k.y, "rest": base[best_k], "full": best_v}
			break
	learning = ""
	if found.is_empty():
		ui.ctl_info.text = "Nothing moved. Check it's plugged in and press Set again."
		return
	var map := _rig_map().duplicate()
	map[action] = found
	Settings.set_value("rig_map", map)
	Diag.write("Control set: %s = %s" % [action, str(found)])
	ui.ctl_info.text = "%s set (%s). Next control, or Done." % [info[1], str(found["name"])]
