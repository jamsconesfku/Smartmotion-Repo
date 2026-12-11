SmartMotion Flight  (Windows, version @VERSION@)
=================================================

Five games for the SmartMotion simulator in one program: Flight (around the real Duxford), Racing (an
open-wheel racing car on a 4 km circuit), Space (a spaceship: take off from Duxford, fly into space and
jump at hyperspeed between the planets, or fight drones), a Roller coaster beside Duxford, and Santa
(fly Santa's sleigh over the snowy villages at night and deliver the presents).
Runs on your PC's graphics card, no browser.

HOW TO START
  1. Unzip this folder anywhere (not inside the zip).
  2. Double-click  SmartMotionFlight.exe.
     Windows may say "Windows protected your PC" because the game isn't signed.
     Click "More info", then "Run anyway".
  3. The first screen asks how the simulator is set up today: Flight stick (Flight, Space and Santa),
     Steering wheel (Racing), Hands-free ride (Roller coaster) or Laptop or gamepad (every game).
     The menu then shows the games for that set-up ("Change setup" to pick again).
  4. With a joystick or wheel fitted, press "Set up controls" once: press Set beside each control and move it
     as asked (the game remembers it). If a direction comes out the wrong way round, Settings has
     Inverted options for pitch, roll, rudder and Racing steering, and each control has an Invert switch.
  5. Choose the options and press Fly / Race / Launch / Ride / Ho ho ho!
     (Racing, Space, the Coaster and Santa take a few seconds to build the first time you pick them.)

GRAPHICS SETTINGS (Settings on the menu)
  Graphics quality: Fast, Balanced, Best (the default) or Ultra. Ultra draws buildings and trees further,
  more trees, sharper shadows further out, reflections in water and windows, finer 3D clouds and more
  grass: use it if Best runs smoothly; on battery or in VR, Best is the safe choice.
  Smooth edges and resolution: FSR 2 Native (the standard since v1.23.0: smooth edges, sharp ground and grass),
  TAA (softer), SMAA (sharper, a little more shimmer), FSR 2 Quality or FSR 2 Fast (draw the picture smaller and sharpen it back up: more
  frames per second). If the game stutters on Ultra, try FSR 2 Quality before turning things off.
  View distance: Near (fastest), Normal or Far. 3D clouds: On or Off (Off is the quickest way to win back
  speed on the screen; VR never uses them). 3D grass near the ground: On or Off. Brightness: Darker,
  Normal, Brighter. V-Sync: On (no tearing) or Off. Show frames per second: a counter in the top corner
  (green: smooth, amber: OK, red: too slow).
  Quality and view distance change the next time you start the game; the rest change straight away.
  The menu also has Time of day (Morning, Midday, Golden hour, Sunset) and Weather (Clear, Few clouds,
  Scattered, Broken, Overcast).

BUILDINGS AND ROADS (v1.23.0)
  Every building round Duxford is built from its real outline as a real-looking building: houses with pitched
  or hipped roofs, overhanging eaves, chimneys and windows and doors that line up, terraces, L-shaped homes,
  barns and hangars, and flat-roofed shops and offices. The real roads (Ordnance Survey) are laid on the ground
  up to about 3 km away with their white lines, and gardens are lawns.

SHARPER FIELDS AND LEAFY TREES (v1.24.0)
  The fields round Duxford have crisp edges (the satellite photo is 10 m a dot, so they used to be smeared),
  and the tractor tracks run along each field the way it is really farmed, with crop rows when you are low.
  Trees close by (about 500 m on Best, 750 m on Ultra) are built from about 90 clusters of leaves, with branches and
  light through the leaves, instead of smooth green balls. Fast quality keeps the simpler trees.

USE YOUR GAMING GRAPHICS CARD
  The menu shows which graphics card the game is using ("Graphics: ..."). On a laptop with two
  graphics chips it should say NVIDIA or AMD, not Intel. If it doesn't:
  Windows Settings > System > Display > Graphics > Add the .exe > Options > High performance.

IF THE GAME WON'T START OR LOOKS WRONG
  Try "Play (compatibility mode).bat". It uses a simpler graphics mode that works on older graphics cards.

VR ON A META QUEST 3
  1. Install the Meta Quest Link app on the PC and connect the headset (USB cable or Air Link).
  2. In the Quest Link app: Settings > General > "Set Meta Quest Link as active OpenXR runtime".
  3. Put the headset on and start Quest Link (you'll see the Link home).
  4. Double-click "Play (VR - Meta Quest).bat" (best), or run SmartMotionFlight.exe and press
     "Play in VR (Meta Quest)" or Ctrl+Tab (the game restarts itself in VR mode, back at the menu).
  IN AND OUT OF VR WITH CTRL+TAB (as in Microsoft Flight Simulator): Ctrl+Tab on the keyboard switches
  between the headset and the screen at any time, straight away both ways (v1.22.0). When the PC has
  Virtual Desktop or Quest Link, the game starts with VR ready in the background (it restarts itself once
  as it opens, about a second), stays on the screen, and the headset shows a waiting room: pull a trigger
  there (or press Ctrl+Tab) to come into VR. While you are in VR the screen shows what the rider sees.
  If the headset wasn't connected when the game started, the first Ctrl+Tab restarts the game in VR mode.
  Settings > "VR: ready at start" turns this off. (Change the keys in Settings > "Change keys and buttons".)
  CHOOSE FIRST: in VR the menus come up with you standing on the airfield beside the aircraft (or the car,
  the coaster or the ship), not in its seat. Press Fly / Drive / Ride and you are put in the seat.
  THE MOUSE IN VR: move the laptop mouse and its pointer shows on the menu in the headset; click as normal.
  IF THE CONTROLLERS DO NOTHING: the game says so after a few seconds. Press "Copy diagnostics" on the menu
  and paste it to Claude (it lists the controller type the headset reports).
  5. Sit upright and press B on the right controller (or V on the keyboard) to recentre.
  VIRTUAL DESKTOP works too (v1.19.4): start Virtual Desktop on the headset and the PC as usual, then
  double-click "Play (VR - Meta Quest).bat". When Virtual Desktop is the PC's VR route, the game draws with
  DirectX 12 instead of Vulkan (Virtual Desktop is built on DirectX; on Vulkan the game crashed while loading).
  The first start on DirectX 12 can take a little longer while the graphics are prepared. Virtual Desktop
  often runs the headset at 120 Hz: if the pause menu's "Headset" says "too slow", pick 90 Hz or 72 Hz there
  (or in Virtual Desktop's settings on the headset).
  You can fly with the keyboard while wearing the headset: click the game window on the laptop once
  BEFORE putting the headset on, and don't click anywhere else afterwards.
  Your hands show as small balls where the controllers are (they shrink a little when you squeeze).
  Controls: right stick = pitch and roll, right trigger / grip = more / less power,
  left stick = power and rudder, left trigger = brakes, A = flaps, B = recentre, X = menu, Y = restart.
  Trim: hold the left grip and push the left stick forward / back (nose down / up).
  YOU STAY IN THE SEAT: you can lean and look round, but your head can't go through the canopy, the panel
  or the seat: at the edge of the seat's space the view stops with you. If you ever sit in the wrong place,
  sit upright and press B.
  THE MENU IN VR: the game's own menu floats in front of you in the headset (the main menu, pause menu and
  results). Point at it with either controller (an orange beam) and pull the trigger (index finger) to click: it clicks the moment the
  trigger goes down, with a short buzz in the controller; stick up/down
  scrolls. Or push the stick up/down to move between buttons and press A. X opens the menu while playing and
  carries on; Y restarts. You can switch between Flight, Racing and Space without taking the headset off.
  The pause menu also has "Recentre my view", the headset refresh rate and "Leave VR".
  Racing in VR: right trigger = accelerate, left trigger = brake, either stick = steer.
  Space in VR: HOLD THE RIGHT GRIP AND POINT WHERE YOU WANT TO FLY: the ship turns towards where your right
  hand points and banks into the turn by itself (let go of the grip to fly straight on). The right stick also
  does pitch and roll, left stick = speed and yaw, right trigger = fire, left trigger = boost. THE BUTTONS: lean forward and touch
  the lit buttons on the console below the screens with your hand (shown as a small ball; it glows orange over a button):
  HYPERSPEED, x10 SPEED, < PLANET, PLANET >, LAND, TO SPACE / TO EARTH, EASY / PRO and LIGHTS.
  Also A = x10, right stick click = hyperspeed, left stick click = next planet.
  HYPERSPEED goes to the planet you are looking at (turn your head to it and press it); if you aren't
  looking at one, it goes to the planet chosen with < PLANET / PLANET >.
  If the keyboard does nothing in VR, the game shows a message: click the game window on the laptop once.
  Smooth VR: the pause menu's "Headset" button shows the frame rate. It should say "smooth". If it says "too slow",
  pick 72 Hz there (or in the Quest Link app: Settings > Graphics preferences > Refresh rate 72 Hz), and
  set Graphics quality to Medium in Settings. Plug the laptop in to mains power: on battery the graphics card slows down.

RACING CONTROLS (v1.22.0)
  Settings > "Racing: steering": Normal or Inverted (the wheel or gamepad stick turns the other way).
  Settings > "Racing: pedals": Normal or Swap accelerator and brake.
  Set up controls (wheel or joystick): every control has its own Invert switch, and you can give buttons on
  the wheel or joystick to PAUSE, RESTART and CHANGE VIEW (in VR that button recentres): press Set beside
  the row and press the button. Press Pause again to carry on. P and Esc on the keyboard always pause too.

MORE MOVEMENT FROM THE AIRCRAFT (v1.22.0, FlyPT Mover)
  The aircraft now lean the seat into turns, climbs and dives and hold the lean (it fades back over about
  six seconds in a steady turn), tip it back when you pull g, and lean it with any sideslip. Your Mover
  profile and its limits are unchanged. Checked on the computer model of the rig: about 30% more movement
  in aerobatics (much more in gentle flying), the furthest actuator 114 mm of the 150 mm. Not yet on the rig.

THE SPITFIRE (v1.21.0)
  The second aircraft is a Supermarine Spitfire LF Mk IX in the colours of MH434, the Spitfire that flies
  from Duxford: Dark Green and Ocean Grey camouflage, Medium Sea Grey underneath, codes ZD-B. Real size and
  shape (elliptical wing, Merlin engine with six exhaust stubs a side, four-blade propeller), and its own
  cockpit: the RAF blind-flying panel (airspeed in mph, artificial horizon, rate of climb, altimeter,
  direction indicator, turn and slip), rpm and boost gauges, the reflector gunsight with its orange ring,
  the spade grip, the throttle on the left wall, the trim wheel, rudder pedals, the bulged hood and mirror.
  How it flies: fast (about 290 knots low down), light ailerons that get heavier with speed, lifts off at
  about 90 knots after 300 m, lands at about 80. It sits nose high on the ground, so you can't see over the
  nose: weave (rudder left and right) when taxiing. Like the real one, it wants to swing on the ground:
  in Easy mode the game catches the swing for you and A / D steer; in Pro it's your feet.

CONTROLS (keyboard)
  SEE THEM IN THE GAME: "Controls" on the menu shows a picture of the keyboard with every key that does
  something lit up and labelled, for Flight, Racing and the Spaceship, plus the gamepad and VR controllers.
  While playing, F1 shows or hides a short list of the controls at the side of the screen (or Settings >
  "Show the controls on screen while playing").
  CHANGE ANY KEY: Settings > "Change keys and buttons" (also on the Controls screen). Each control can have
  two keys and one gamepad or joystick button. Click a box and press the key or button you want; Esc leaves
  it, Backspace empties it, "Back to the standard keys" undoes everything. The keys below are the standard ones.
  FLIGHT
  W/S nose down/up, A/D bank to turn (arrow keys also work), Shift/Ctrl power (or keys 1-0), Q/E rudder, Space brakes,
  F flaps, V camera, P or Esc pause, R restart, T telemetry panel, M sound, F11 full screen.
  TRIM: hold ] (or Num 1) to trim nose up, [ (or Num 7) to trim nose down, \ (or Num 5) puts it back to the
  middle. Hold the key and it winds on steadily; the screen shows how much. In Easy mode trim sets a steady
  climb or descent so you can let go; in Pro it moves the elevator like the real trim wheel (the wheel beside
  the centre console turns). To trim from a joystick, give "Trim nose up / down" a button or the hat switch
  in "Change keys and buttons".
  Gamepad: right stick nose and bank, left stick power and rudder, left trigger brakes, LB/RB rudder,
  D-pad up/down trim nose down/up, A flaps, B camera, Start pause.
  VR controllers: hold the LEFT GRIP and push the left stick forward/back to trim nose down/up.
  Easy mode (the default) sets full power on the runway for you: hold S at take-off speed to lift off.
  ONE WORLD: the racing circuit (2.5 km west of the runway) and the roller coaster (just south-east of the
  runway) are in the Duxford world. Fly over them in Flight; they're parked there when you're not using them.
  IF THE GAME CRASHES: start it again and press "Copy diagnostics" on the menu, then paste it to Claude.
  It includes the log of the run that crashed.

  RACING
  W or Up = accelerate, S or Down (or Space) = brake (hold when stopped to reverse), A/D or Left/Right = steer,
  V camera (chase, cockpit, TV), R restart. Gamepad: left stick steer, right trigger accelerate, left trigger brake.
  Race: 3 laps against 7 computer cars from a standing start: when the five red lights go out, go.
  Time trial: drive on your own and set your fastest lap (it is saved). Easy mode adds traction control,
  anti-lock brakes and stability control; Pro has none.
  COASTER
  No controls: just ride. V changes the view (your seat, behind the train, orbit). R rides again.
  SANTA (Santa's sleigh, Christmas Eve)
  Menu: "Duxford round" (6 houses, 6 minutes) or "Big round" (12 houses, 12 minutes); Easy or Pro.
  It's a moonlit night with snow on the ground. You start on Duxford's runway in the sleigh, with eight
  reindeer and Rudolph in front. Shift/Ctrl how hard the reindeer run: at 50 km/h the sleigh flies
  (in Pro, pull back on the stick). W/S dive/climb, A/D bank to turn, Q/E turn. Up to 200 km/h.
  The houses waiting for a present have a golden light shining up from them and a present turning
  over the roof; the arrow on the screen and on the sleigh's dashboard points to the nearest one.
  The ring on the ground shows where a present would land: press SPACE (or B, the left mouse button,
  gamepad A or a trigger, VR trigger or A) when it turns green over the house. Right by the chimney scores
  extra. The house's Christmas lights come on when its present arrives. Deliver them all before the sun
  comes up; any time left is a bonus, and your best time is saved.
  Easy: the sleigh levels itself, keeps you off the ground and roofs, takes off by itself and drops the
  present for you as you fly over a waiting house. Pro: you do it all, and you can crash.
  V camera (behind the sleigh to see it all, Santa's seat, orbit). In VR you are Santa: hold the reins.
  SPACE (the spaceship)
  Menu: Start "On Earth (Duxford)" or "In space"; Game "Explore the planets" or "Drone battle".
  W/S nose down/up, A/D roll, Q/E yaw, Shift/Ctrl speed, Space or left mouse button fire, Tab boost.
  H hyperspeed, G x10 speed, N (or , and .) choose the planet, U TO SPACE / TO EARTH autopilot,
  L land / lift off, K lights, J Easy / Pro.
  Gamepad: right stick pitch and roll, left stick speed and yaw, right trigger fire, left trigger boost,
  Y hyperspeed, X next planet, A x10, Back autopilot.
  ON EARTH: you start on Duxford's runway. Push the power up (Shift) and the ship lifts straight up and
  hovers; more power and it flies. Power off = hover. Climb above 20 km and you're in space.
  IN SPACE: choose a planet (Earth, the Moon, Mercury, Venus, Mars, Jupiter, Saturn, Uranus, Neptune; a blue
  ring shows where it is) and press HYPERSPEED. Fly down into the Earth's air to come back to Duxford, or
  press TO EARTH and the autopilot flies you home and lands you.
  Easy mode levels the ship when you let go, keeps you off the ground and turns you to the planet for
  hyperspeed. Pro: no help, and the ground is hard.
  DRONE BATTLE (round the Saturn station): shoot down the waves of red drones. Your shield recharges a few
  seconds after a hit; the hull doesn't. Watch out for asteroids and the station. Easy helps you aim.

MOVE THE SIMULATOR WITH THE GAME (SmartMotion Motion, replaces FlyPT Mover)
  SmartMotionMotion.exe is in this folder. It reads the game's motion data (Flight, Racing and Space) and drives the
  Motion4Sim controller over its USB cable (or the network cable, if the controller has the Pro licence).
  One-off set-up:
    1. In the Motion4Sim Dashboard, enter the rig's measurements on the Rig tab (copy them from the
       MotionXP-PRIME_FLY rig in FlyPT Mover: same layout). Check them on the Dashboard's Test tab in
       Position mode, then close the Dashboard and FlyPT Mover (only one program can use the USB port).
    2. In SmartMotion Motion: Settings > Safety limits, set the limits to fit the rig's real travel.
    3. Nobody on the rig, Strength 20 %: Test movement > "Wave each axis in turn". Check each axis goes
       the way the screen says; tick "Flip" in Settings > Directions for any that don't.
  Every session:
    1. Start SmartMotionFlight.exe. Settings > Motion rig > On (127.0.0.1, port 4123).
    2. Start SmartMotionMotion.exe. Pick "USB cable", press Find, then Connect.
    3. Start rig (homing), then Online (the rig rises to the middle).
    4. Rider belted in, operator at the red stop button: Motion ON. The motion fades in.
       Pause or a crash in the game fades it out and the seat returns to the middle by itself.
    5. After the ride: Park. Rider off only when the rig has stopped.
  Space = emergency stop on screen. The hardware stop button on the controller always works.
  In VR the game cancels the rig's movement out of the headset view (it reads the seat position
  SmartMotion Motion sends back on port 4124), so the cockpit stays still around you.
  Your settings are saved in %APPDATA%\Godot\app_userdata\SmartMotion Motion.
  Other software can still read the game's data: it is JSON over UDP, 60 a second (press T to see the numbers).

USE FLYPT MOVER WITH THE GAME (its 3D picture, or to drive the rig)
  The game talks to FlyPT Mover the way X-Plane 11 does, so Mover's ready-made "X-Plane 11 (UDP)" source
  reads it. No plug-in or extra program needed. It works for Flight, Racing, Space and the Coaster.
    1. Start SmartMotionFlight.exe (Settings > FlyPT Mover is On already). The first time, Windows may ask
       whether to allow the game on networks: tick Private networks and click Allow (Mover needs it).
    2. In FlyPT Mover, use the "SOURCE :: XPLANE 11 (UDP)" source (leave its address as 127.0.0.1 and
       port 49000, X-Plane's normal settings) and switch it on.
       Start the game first, then tick Connect in Mover's X-Plane source window (Mover asks only once, when
       it connects). After that the game remembers Mover: restarting the game, or switching to VR, carries
       on without reconnecting. Only if Mover itself was closed or reconnected do you need Connect again.
    3. Fly. The 3D rig picture in Mover moves with the game. Press T in the game: the panel shows
       "FlyPT Mover connected" once Mover is asking for data.
  COCKPIT LIGHT: the Bulldog's warning-light row has a MOVER light (the Spitfire has one on the left of its panel):
    dark "OFF" = the link is off in Settings; amber "WAITING" = the game is ready but Mover hasn't asked
    for data; green "LINKED" = Mover is reading the game.
  If it stays amber: Mover may be listening for X-Plane's "DATA" rows instead of asking. Open the X-Plane
    source window (small square, top right of its tile), note the port it shows, and type that number in
    the game: Settings > FlyPT Mover > "DATA rows to port". If that port is 49000, first change
    "Answer on port" to 49010 so the game doesn't take 49000 itself. Then stop and start the source in Mover.
  READY-MADE MOVER PROFILE: "SmartMotion-Games.Mover" is in this folder. In FlyPT Mover: File > Open and
    pick it (keep your own profile file; this is a separate one). It is your MotionXP-PRIME_FLY profile
    (same rig measurements, same M4S output) with new settings so every game moves the rig smoothly and
    the actuators stay inside their 300 mm travel in normal use:
      - Your limits, ranges and rig gain (0.5) are exactly as in your own profile. Only the settings
        inside the AIR and GROUND poses are new.
      - Every movement goes through two or three smoothing filters and a soft limit, so a sudden change
        in the game (braking, a gear change, a kerb, the spaceship's autopilot) becomes a smooth lean of
        up to about 7 to 9 degrees.
      - AIR pose (flying, the spaceship, the coaster): leans with the turn, pitch and yaw rates, tilts a
        little with speeding up and slowing down, and rises and sinks with g.
        The coaster (from v1.19.3) sends Mover extra lean for its drops, climbs and banked turns, so it
        moves the rig about as much as the aircraft does.
      - GROUND pose (the racing car, an aircraft on the runway): tilts back when accelerating, forward
        when braking and sideways in corners, sized for the car's 1 to 3 g; bumps come through heave.
        The GROUND pose now listens only to the game's GROUND values (it was ticked for AIR as well, so it
        moved the rig in the air too, on top of the AIR pose).
    FIRST RUN: nobody on the rig, a hand on the stop button. Watch Mover's 3D picture: no actuator should
    turn red (with your limits it still can if pitch, roll and heave all peak together; say if it does).
    If the seat leans the wrong way in a corner or under braking, open the GROUND (or AIR) pose
    and put a minus sign in front of that "out gain" (Sway in roll, Surge in pitch, or the axis itself).
    Mover is free for non-commercial use only: fine for testing, not for paid rides (use SmartMotion Motion).
  WHICH MOVER POSE EACH GAME USES: Mover splits the X-Plane source into AIR and GROUND by whether the
    vehicle is on the ground. Flying, Space and the Coaster ride are "air" (the AIR pose). Racing, and an
    aircraft on the runway, are "ground" (the GROUND pose). The engine speed is sent as RPM.
  If a direction is the wrong way round in Mover, flip it in Mover's settings for that axis.
  Mover listens to the game; use FlyPT Mover OR SmartMotion Motion to drive the rig, not both at once.
  The game also sends X-Plane "DATA" rows to 127.0.0.1 port 49001, for Mover set-ups that expect those.
  If X-Plane itself is running on the same PC it holds port 49000; close it first.

MAP DATA AND TEXTURES (credits)
  Contains modified Copernicus Sentinel data 2023.
  Produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018
  provided under COPERNICUS by the European Union and ESA; all rights reserved.
  ESA WorldCover 2021 (c) ESA, CC BY 4.0.
  Buildings and runway (c) OpenStreetMap contributors, Overture Maps Foundation, ODbL
  Contains Environment Agency information (c) Environment Agency and/or database right 2026 (LIDAR ground
  heights and tree heights round the airfield), Open Government Licence v3.0
  Contains OS data (c) Crown copyright and database right 2026 (OS OpenMap Local roads, water and building
  outlines) and OS Open Built Up Areas (towns and villages), Open Government Licence v3.0
  (the game's buildings file is available under the ODbL on request).
  Ground, building and vehicle textures (carbon fibre, metals, rubber, leather, paint): ambientCG (CC0).

Your settings and best times are saved in your Windows user folder (%APPDATA%\Godot\app_userdata\SmartMotion Flight).
