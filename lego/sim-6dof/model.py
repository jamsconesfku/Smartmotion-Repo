"""SmartMotion 6-DOF motion simulator, LEGO Technic model (about 1:9).

Copied from Sam's CAD model "SIM DEMO 2026" (Shapr3D, 9 Nov 2026; docs/source/lego/).
Built with scripts/lego/kit.py; turned into a Studio file by scripts/build_lego.py.

Kit frame: x right, y back (the rider faces -y), z up, LDU (1 stud = 20).
"""
import math
import numpy as np
from scipy.optimize import least_squares

from lego.kit import Model, rz, rx, ry, axes, look, I3, STUD, PLATE, BRICK, BEAMS

META = {
    "title": "SmartMotion 6-DOF motion simulator",
    "category": "SmartMotion rigs",
    "section": "sim",
    "summary": "A Technic model of our own motion rig: the three-armed steel base, the centre box, six actuator legs "
               "on swivel joints and the aluminium platform with its three cowled towers, front hoop, seat and controls.",
    "purpose": "A display model of the real simulator for the stand at events and the office, and a first "
               "test of designing LEGO sets for BrickLink Studio.",
    "scale": "About 1:9 (1 stud = 72 mm on the real rig)",
    "source": "docs/source/lego/SIM_DEMO_2026.step (DOC-10)",
    "steps": [
        "Read Sam's CAD model (SIM DEMO 2026): 6 actuators, base pivots 1,010 mm from the centre, platform pivots "
        "704 mm out, legs 1,068 mm pivot to pivot, base ducts 120 mm square, platform floor 842 mm up.",
        "Picked 1:9 so a 15-hole Technic beam is the right length for a leg (280 LDU pivot to pivot, 1,008 mm on "
        "the real rig), then rounded every other size to whole studs.",
        "The rig is three-way symmetric (everything repeats every 120°) but LEGO is a square grid. The base is "
        "built as three identical corner modules turned 120° apart, joined by long side members and a centre hub. "
        "The joins are placed where the two grids meet to within 0.15 mm.",
        "Each leg is built from ordinary Technic parts: a 15L beam as the ram, two beams beside it as the actuator "
        "tube and a black 3L beam as the servo motor. A swivel block at each end (a vertical axle plus a pin) works "
        "like the real rod-end bearings, so the legs can sit at any angle. v1 used LEGO's motor-driven linear "
        "actuator, which Studio did not recognise; v2 uses only common parts.",
        "Worked out where the platform sits from the six leg lengths (the same maths the real rig's controller uses), "
        "so every leg meets its pivot exactly.",
        "Platform: a triangle of three identical floor sides joined by one stud at each corner (a triangle of hinged "
        "sides can't move, so it comes out exactly 60°). Each side carries the tower walls at its ends and a Technic "
        "plate that sticks out to hold one actuator, like the real aluminium mounts.",
        "Added the floor deck (plates and tiles), the storage box from the CAD, a bucket seat, the stick on the front "
        "column, a throttle, pedals and the front hoop on 53° bent liftarms. Colours follow the SmartMotion brand: "
        "navy cowls, orange trim.",
    ],
    "learning": [
        "LEGO studs sit on a square grid, so 120° symmetry needs a trick: a point 15 studs along one grid lands "
        "within 0.01 stud of a grid point after turning 120° (because 15 × 0.866 = 12.99). Joins go at those points.",
        "A Technic pin joint can sit at any angle; two pins in a row lock the angle. Use one pin where parts meet "
        "at an odd angle.",
"Stick to common parts with a plain LDraw number. Special assemblies (like the linear actuator, which LDraw stores "
        "as a shortcut file) may not open in Studio. A fixed-length leg is fine for a display model.",
        "In Studio, each sub-model becomes its own little booklet section in the instructions. Building three "
        "identical corners or six identical legs once and placing them three or six times keeps the book short.",
    ],
    "assumptions": [
        "Colours are a guess: the CAD model has no paint colours. Change them in Studio or ask for a new version.",
        "Not yet opened in Studio here: the file was checked against the official LDraw parts library and for "
        "overlapping parts, but Studio's own stability check should be run before making instructions.",
        "The seat, stick, throttle and pedals are not in the CAD model; they are added from the rig specification.",
        "The legs are a fixed length, so the model stands at the rig's resting height and does not tilt.",
    ],
}

PARAMS = {
    "base_colour": {"value": "dark_bluish_grey", "unit": "", "label": "Base frame colour"},
    "platform_colour": {"value": "light_bluish_grey", "unit": "", "label": "Platform frame colour"},
    "cowl_colour": {"value": "dark_blue", "unit": "", "label": "Cowling colour"},
    "trim_colour": {"value": "orange", "unit": "", "label": "Trim colour (centre box)"},
}

# ---------------------------------------------------------------------------
# geometry helpers (kit frame, LDU)
S = STUD


def R(deg):
    return rz(deg)


def flat_beam(m, n, color, p0, d, z, pid=None):
    """Flat Technic beam (holes vertical) whose first hole is at p0 (x, y) running along unit vector d."""
    d = np.array([d[0], d[1], 0.0]); d /= np.linalg.norm(d)
    start = np.array([p0[0], p0[1], z], float)
    m.beam(n, color, start, d, "z", pid=pid)


def vpin(m, xy, z, color=0, pid="2780"):
    """Vertical pin centred at height z (2L black friction pin by default)."""
    m.pin(pid, color, (xy[0], xy[1], z), axis="z")


def hpin(m, at, axis, color=0, pid="2780"):
    m.pin(pid, color, at, axis=axis)


# Layers of flat beams in the base: hole centre heights
L0, L1, L2, L3 = 10, 30, 50, 70


def build(p):
    cb, cp, cc, ct = p["base_colour"], p["platform_colour"], p["cowl_colour"], p["trim_colour"]
    main = Model("smartmotion-6dof", META["title"])

    # =====================================================================
    # BASE
    # ---------------------------------------------------------------------
    # T-module ("T duct" in the CAD): short side along x at y = -15 studs, spoke along y to the hub.
    # Three variants differ only in which layer the hub tongue uses.
    def t_module(variant):
        """Base corner ("T duct" in the CAD): short side along x at y = -15 studs, spoke along y to the
        centre hub, a tongue that crosses the hub on its own layer (layer 2, 3 or 4 by variant) and carries
        one long wall of the centre box on the far side, plus the short wall above the spoke."""
        m = Model(f"base-corner-{variant + 1}", f"Base corner module {variant + 1} of 3")
        y_s = -15 * S
        flat_beam(m, 7, cb, (-3 * S, y_s), (1, 0), L0)
        flat_beam(m, 3, cb, (-4 * S, y_s), (1, 0), L1)
        flat_beam(m, 3, cb, (2 * S, y_s), (1, 0), L1)
        # T-beam 60484: its origin is the end of the stem; the crossbar is 2 holes along. Crossbar on the
        # short side, stem towards the hub
        m.add("60484", cb, (0, y_s + 2 * S, L1), axes("y", (0, -1, 0), "z", "z"))
        for x in (-3, -2, -1, 0, 1, 2, 3):
            vpin(m, (x * S, y_s), (L0 + L1) / 2)
        m.step("Short side of the base corner")
        flat_beam(m, 11, cb, (0, -14 * S), (0, 1), L0)
        flat_beam(m, 11, cb, (0, -12 * S), (0, 1), L1)
        for y in (-14, -13, -11, -9, -7, -5):
            vpin(m, (0, y * S), (L0 + L1) / 2)
        m.step("Spoke")
        # tongue across the hub on layer 2 + variant
        lt = 2 + variant
        zl = lambda n: 10 + 20 * n
        for n in range(2, lt):
            flat_beam(m, 3, cb, (0, -4 * S), (0, 1), zl(n))
        flat_beam(m, 9, cb, (0, -4 * S), (0, 1), zl(lt))
        if lt == 2:
            for y in (-4, -3):
                vpin(m, (0, y * S), 30 + 10)
        elif lt == 3:
            for y in (-4, -3, -2):
                m.pin("6558", 1, (0, y * S, 50), axis="z")
        else:
            for y, zc in ((-4, 50), (-2, 50), (-3, 70)):
                m.pin("6558", 1, (0, y * S, zc), axis="z")
        m.step("Tongue to the centre hub")
        # far end: stack up to layer 5, T-beam on layer 6, 7L crossbar on layer 5, box wall panel hanging below
        for n in range(lt + 1, 6):
            flat_beam(m, 3, cb, (0, 2 * S), (0, 1), zl(n))
        for n in range(lt, 5):
            for y in ((2, 4) if (n - lt) % 2 == 0 else (3,)):
                vpin(m, (0, y * S), zl(n) + 10)
        m.add("60484", cb, (0, 3 * S, zl(6)), axes("y", (0, 1, 0), "z", "z"))    # stem at y 3, 4; crossbar at y 5
        for y in (3, 4):
            vpin(m, (0, y * S), zl(5) + 10)
        flat_beam(m, 7, cb, (-3 * S, 5 * S), (1, 0), zl(5))
        for x in (-1, 1):
            vpin(m, (x * S, 5 * S), zl(5) + 10)
        m.add("71709", cb, (10, 5 * S, 100 - 30), axes("x", (1, 0, 0), "y", (0, 0, 1)))
        for x in (0, 1):
            vpin(m, (x * S, 5 * S), 100)
        m.step("Long wall of the centre box")
        # short wall above the spoke: plate with a pin underneath, then bricks
        m.add("2476a", cb, (0, -6 * S, 48), I3)
        m.add("3069b", cb, (0, -6.5 * S, 56), I3)
        for c in range(3):
            m.add("3010", cb, (0, -5.5 * S, 48 + 24 * (c + 1)), I3)
        m.add("3710", cb, (0, -5.5 * S, 128), I3)
        m.add("2431", ct, (0, -5.5 * S, 136), I3)
        m.step("Short wall of the centre box")
        return m

    corners = [t_module(v) for v in range(3)]
    for k in range(3):
        main.place(corners[k], (0, 0, 0), R(120 * k))
    main.step("The three base corners")

    # hub: vertical axle through the three tongues at the centre
    hub = Model("base-hub", "Base centre hub")
    hub.pin("4519", 71, (0, 0, 70), axis="z")
    main.place(hub)

    # long side member between corner k (+x end) and corner k+1 (-x end)
    A0 = np.array([4 * S, -15 * S])
    B0 = (R(120) @ np.array([-4 * S, -15 * S, 0]))[:2]
    dvec = B0 - A0
    member_len = np.linalg.norm(dvec)
    ux = dvec / member_len
    closure = member_len - 22 * S

    def long_member():
        m = Model("base-long-side", "Base long side")
        # local frame: starts at origin, runs along +x
        d = (1, 0)
        flat_beam(m, 9, cb, (0, 0), d, L0)
        flat_beam(m, 5, cb, (9 * S, 0), d, L0)
        flat_beam(m, 9, cb, (14 * S, 0), d, L0)
        for i in (1, 8, 15):
            flat_beam(m, 7, cb, (i * S, 0), d, L1)
        for i in (1, 3, 5, 7, 8, 9, 11, 13, 14, 15, 17, 19, 21):
            vpin(m, (i * S, 0), (L0 + L1) / 2)
        m.step("Long side, two layers pinned together")
        # actuator mounts at holes 2 and 20: raise blocks on a third layer
        for i in (2, 20):
            flat_beam(m, 3, cb, ((i - 1) * S, 0), d, L2)
            for j in (i - 1, i + 1):
                m.pin("6558", 1, (j * S, 0, L1), axis="z")   # 3L pin through L0-L2
        m.step("Actuator mounts")
        return m

    lm = long_member()
    ang = math.degrees(math.atan2(ux[1], ux[0]))
    for k in range(3):
        Rk = R(120 * k)
        pos = Rk @ np.array([A0[0], A0[1], 0.0])
        main.place(lm, pos, Rk @ rz(ang))
        # joints at both ends (2L pins: corner top layer + member bottom layer)
        vpin(main, pos[:2], (L0 + L1) / 2)
        end = Rk @ np.array([B0[0], B0[1], 0.0])
        vpin(main, end[:2], (L0 + L1) / 2)
    main.step("Long sides join the corners")

    # base pivots: member holes 2 and 20, axle top block centre at z = L3
    base_pivots = []   # (point of the yaw axle at block-centre height, member index, hole)
    for k in range(3):
        Rk = R(120 * k)
        for i in (2, 20):
            local = np.array([A0[0], A0[1], 0.0]) + np.array([ux[0], ux[1], 0]) * i * S
            w = Rk @ local
            base_pivots.append(np.array([w[0], w[1], L3]))

    # =====================================================================
    # PLATFORM (built in its own frame, then placed at the solved pose)
    plat, plat_pivots = platform(cp, cc, ct)

    # ---------------------------------------------------------------------
    # LEG KINEMATICS
    # Pair the pivots: base pivots on long side k (holes 2, 20) go to towers.
    # Long side k runs from corner k to corner k+1; its hole-2 end is near corner k.
    # On the real rig each pair on one long side goes to the tower above the middle of that side.
    L_eff = LEG                       # swivel axle to swivel axle (the leg is pinned 20 LDU beside both)

    pairs = []
    for k in range(3):
        b1, b2 = base_pivots[2 * k], base_pivots[2 * k + 1]
        pairs.append((b1, plat_pivots[k][1]))     # hole 2 sits on the right-hand end: right pivot
        pairs.append((b2, plat_pivots[k][0]))

    def pose_to_world(x, pt):
        rot = rz(x[5]) @ ry(x[4]) @ rx(x[3])
        return rot @ pt + x[:3]

    def resid(x):
        return [np.linalg.norm(pose_to_world(x, t) - b) - L_eff for b, t in pairs]

    sol = least_squares(resid, [0, 0, 200, 0, 0, 0])
    x = sol.x
    rotP = rz(x[5]) @ ry(x[4]) @ rx(x[3])
    main.place(plat, x[:3], rotP)
    main.step("Platform")

    legm = leg_models()
    for b, t in pairs:
        tw = pose_to_world(x, t)
        place_leg(main, legm, b, tw)
    main.step("Six actuators")

    build.info = {
        "closure_ldu": round(float(closure), 3),
        "pose": [round(float(v), 3) for v in x],   # x, y, z (LDU), roll, pitch, yaw (degrees)
        "leg_error_ldu": round(float(np.max(np.abs(sol.fun))), 4),
    }
    return main


# ---------------------------------------------------------------------------
def fill(m, cells, color, z_top, sizes, along="x"):
    """Cover a set of (i, j) stud cells with rectangles from `sizes` [(w, l, pid)], longest first.
    w runs across, l along `along`. Positions are in the frame the cells are given in (20 LDU per cell)."""
    left = set(cells)
    order = sorted(left, key=lambda c: (c[1], c[0]) if along == "x" else (c[0], c[1]))
    for c in order:
        if c not in left:
            continue
        for w, l, pid in sizes:
            for (a, b) in ((l, w),) if along == "x" else ((w, l),):     # strips run one way only
                # 2-wide strips start on an even row/column, so strips line up and the next layer bonds them
                if w == 2 and (c[1] if along == "x" else c[0]) % 2:
                    continue
                block = [(c[0] + di, c[1] + dj) for di in range(a) for dj in range(b)]
                if all(q in left for q in block):
                    cx, cy = c[0] + (a - 1) / 2, c[1] + (b - 1) / 2
                    m.add(pid, color, (cx * S, cy * S, z_top), I3 if a >= b else rz(90))
                    left -= set(block)
                    break
            else:
                continue
            break
    return left


PLATES = [(2, 16, "4282"), (2, 14, "91988"), (2, 12, "2445"), (2, 10, "3832"), (2, 8, "3034"), (2, 6, "3795"), (2, 4, "3020"), (2, 3, "3021"), (2, 2, "3022"),
          (1, 8, "3460"), (1, 6, "3666"), (1, 4, "3710"), (1, 3, "3623"), (1, 2, "3023b"), (1, 1, "3024")]
TILES = [(2, 4, "87079"), (2, 3, "26603"), (2, 2, "3068b"), (1, 8, "4162"), (1, 6, "6636"), (1, 4, "2431"),
         (1, 3, "63864"), (1, 2, "3069b"), (1, 1, "3070b")]


# ---------------------------------------------------------------------------
# PLATFORM
# Platform frame: origin at the centre of the floor triangle, z = 0 at the underside of the floor members.
# Floor triangle: three identical members, 19 studs between corner pivots, hinged at the corners by one stud
# each (a triangle of hinged sides cannot move, so the angles come out exactly 60 degrees).
SIDE = 19                         # studs between corner pivots
R_C = SIDE * S / math.sqrt(3)     # corner radius (LDU)
Z_MEM = 32                        # top of the floor members (Technic brick 24 + plate 8)
Z_DECK = Z_MEM + 16               # top of the floor tiles
Z_MOUNT = Z_MEM + 3 * BRICK       # underside of the actuator mount plates


def corner(k):
    """Corner k of the floor triangle: 0 back, 1 front-left, 2 front-right."""
    a = math.radians(90 + 120 * k)
    return np.array([R_C * math.cos(a), R_C * math.sin(a), 0.0])


def edge_frame(k):
    """(origin, rotation) of member k, which runs from corner k to corner k+1.
    Local x runs along the member, local y points into the triangle, z up."""
    c0, c1 = corner(k), corner((k + 1) % 3)
    e = (c1 - c0) / np.linalg.norm(c1 - c0)
    n = np.cross([0, 0, 1.0], e)
    return c0, np.column_stack([e, n, [0, 0, 1.0]])


def bricks_along(m, color, x0, x1, z_top, y=0.0, technic=False, pid_map=None):
    """Fill studs x0..x1 (inclusive) of a 1-wide row with the longest bricks that fit."""
    sizes = [(10, "2730"), (8, "3702"), (6, "3894"), (4, "3701"), (2, "3700")] if technic else \
            [(8, "3008"), (6, "3009"), (4, "3010"), (3, "3622"), (2, "3004"), (1, "3005")]
    x = x0
    while x <= x1:
        for n, pid in sizes:
            if x + n - 1 <= x1:
                break
        else:
            n, pid = 1, "3005"
        m.add(pid, color, ((x + (n - 1) / 2) * S, y, z_top), I3)
        x += n


def plates_along(m, color, x0, x1, z_top, y=0.0, tiles=False):
    sizes = [(8, "4162"), (6, "6636"), (4, "2431"), (3, "63864"), (2, "3069b"), (1, "3070b")] if tiles else \
            [(8, "3460"), (6, "3666"), (4, "3710"), (3, "3623"), (2, "3023b"), (1, "3024")]
    x = x0
    while x <= x1:
        for n, pid in sizes:
            if x + n - 1 <= x1:
                break
        m.add(pid, color, ((x + (n - 1) / 2) * S, y, z_top), I3)
        x += n


TOWER_STEPS = {2: 5, 3: 5, 4: 5, 5: 5, 6: 4}      # wall height in bricks by stud (counted from the corner)
COURSE_TOP = [Z_MEM + 24, Z_MEM + 48, Z_MEM + 72, Z_MEM + 104, Z_MEM + 128]   # plate layer between course 3 and 4


def platform_member(cp, cc, ct, front=False):
    """One floor member with the two half-towers that stand on its ends.
    Local frame: x along the member (studs 0..19 between the corner pivots), y into the triangle, z up."""
    m = Model("platform-side-front" if front else "platform-side",
              "Platform front side" if front else "Platform side (one of two)")
    steps = dict(TOWER_STEPS)
    # floor member: Technic bricks under studs 2..19, top layer studs 0..17 (plates where the towers stand,
    # tiles where the floor deck rests)
    bricks_along(m, cp, 2, 11, BRICK, technic=True)
    bricks_along(m, cp, 12, 19, BRICK, technic=True)
    if front:
        plates_along(m, cp, 0, 17, Z_MEM)
    else:
        plates_along(m, cp, 0, 6, Z_MEM)
        plates_along(m, cp, 7, 12, Z_MEM, tiles=True)
        plates_along(m, cp, 13, 17, Z_MEM)
    m.step("Floor member")

    def round_post(x, z0):
        z = z0
        for i in range(5):
            if i == 3:
                z += PLATE
                m.add("6141", cc, (x * S, 0, z), I3)
            z += BRICK
            m.add("3062b", cc, (x * S, 0, z), I3)
        m.add("98138", cp, (x * S, 0, z + PLATE), I3)        # aluminium-grey cap, level with the tower tops

    round_post(0, Z_MEM)        # corner post (on the stud the next member pivots on)
    round_post(1, Z_MEM)

    def wall(xs, mount_x, hoop=False):
        dist = {x: min(x, 19 - x) for x in xs}
        for course in range(5):
            row = [x for x in xs if steps[dist[x]] > course]
            if row:
                technic = hoop and course == 4
                bricks_along(m, cc, min(row), max(row), COURSE_TOP[course], technic=technic)
            if course == 2:
                # actuator mount: Technic plate 2x4 across the wall, sticking out 3 studs, a smooth 2x3 tile on top
                # and a 2x2 plate with a pin underneath; the actuator's swivel block turns on that pin
                m.add("3709b", cp, ((mount_x + 0.5) * S, -1.5 * S, COURSE_TOP[2] + PLATE), rz(90))
                m.add("26603", cp, ((mount_x + 0.5) * S, -2 * S, COURSE_TOP[2] + 2 * PLATE), rz(90))
                m.add("2476a", cp, ((mount_x + 0.5) * S, -2.5 * S, COURSE_TOP[2]), I3)
                rest = [x for x in xs if steps[dist[x]] > 3 and x not in (mount_x, mount_x + 1)]
                if rest:
                    plates_along(m, cc, min(rest), max(rest), COURSE_TOP[2] + PLATE)
        full = [x for x in xs if steps[dist[x]] == 5]
        plates_along(m, cp, min(full), max(full), COURSE_TOP[4] + PLATE, tiles=True)   # smooth aluminium-grey top
        for x in xs:
            if steps[dist[x]] == 4:                    # slope down towards the middle of the side
                m.add("54200", cc, (x * S, 0, COURSE_TOP[3]), rz(90) if x < 10 else rz(-90))

    wall([2, 3, 4, 5, 6], 2, hoop=front)
    wall([13, 14, 15, 16, 17], 16, hoop=front)
    m.step("Tower walls and actuator mounts")
    if front:
        hoop_side(m, cp, ct)
    return m


def hoop_side(m, cp, ct):
    """Front hoop ("J" beams in the CAD): bent 53° liftarms on the front tower tops, a top bar between them."""
    zh = COURSE_TOP[4] - 10                      # hole height of the Technic bricks on top of the front walls
    yo = -1 * S                                  # on the outside face of the walls
    for side in (0, 1):
        sx = 1 if side == 0 else -1              # rises towards the middle
        x0 = 1.5 * S if side == 0 else 17.5 * S  # axle-hole end of the bent liftarm
        # 32348: straight arm along local +x (holes 0, 20, 40, bend at 60), bent arm rises at 53.13 degrees
        Rl = axes("y", (sx, 0, 0), "z", (0, sx, 0))      # holes along y, bent arm up
        m.add("32348", cp, (x0, yo, zh), Rl)
        for i in (1, 2):
            m.pin("2780", 0, (x0 + sx * i * S, yo / 2, zh), axis="y")
        bend = np.array([x0 + sx * 3 * S, yo, zh])
        dirv = np.array([sx * 0.6, 0, 0.8])
        # straight 5L extension on the next layer out, overlapping bent-arm holes 1..3
        p1 = bend + dirv * S
        m.beam(5, cp, p1 + np.array([0, -S, 0]), dirv, "y")
        for i in (1, 2):                       # hole 3 of the bent arm is an axle hole: no pin there
            m.pin("2780", 0, bend + dirv * i * S + np.array([0, -S / 2, 0]), axis="y")
    # top bar between the two extension tops (bent-arm hole 5)
    top_l = np.array([1.5 * S + 3 * S + 0.6 * 5 * S, yo, zh + 0.8 * 5 * S])
    m.beam(5, cp, top_l, (1, 0, 0), "y")
    for x in (top_l[0], top_l[0] + 4 * S):
        m.pin("2780", 0, (x, yo - S / 2, top_l[2]), axis="y")
    m.step("Front hoop")


def platform(cp, cc, ct):
    m = Model("platform", "Motion platform")
    side = platform_member(cp, cc, ct)
    front = platform_member(cp, cc, ct, front=True)
    for k in range(3):
        o, Rk = edge_frame(k)
        m.place(front if k == 1 else side, o, Rk)
    m.step("Floor triangle and towers")
    deck_and_fittings(m, cp, cc, ct)
    # pivots: under the mount plates, 2.5 studs along the member from the corner, 2.5 studs outside it
    pivots = []
    for k in range(3):
        # corner k has member k (starting there) and member k-1 (ending there)
        o, Rk = edge_frame(k)
        p_start = o + Rk @ np.array([2.5 * S, -2.5 * S, Z_MOUNT - 18])
        o2, R2 = edge_frame((k - 1) % 3)
        p_end = o2 + R2 @ np.array([16.5 * S, -2.5 * S, Z_MOUNT - 18])
        pivots.append((p_start, p_end))
    # base long side k is at angle 330 + 120k; tower at corner j is at angle 90 + 120 j -> j = (k + 2) % 3
    pivots = [pivots[(k + 2) % 3] for k in range(3)]
    return m, pivots


BRICKS = [(2, 6, "2456"), (2, 4, "3001"), (2, 3, "3002"), (2, 2, "3003"), (1, 6, "3009"), (1, 4, "3010"),
          (1, 3, "3622"), (1, 2, "3004"), (1, 1, "3005")]


def _square(cx, cy, ang, half=10.0):
    c, s_ = math.cos(ang), math.sin(ang)
    return [np.array([cx + c * dx - s_ * dy, cy + s_ * dx + c * dy]) for dx, dy in
            ((-half, -half), (half, -half), (half, half), (-half, half))]


def _overlap2d(p, q):
    for poly in (p, q):
        for i in range(4):
            e = poly[(i + 1) % 4] - poly[i]
            n = np.array([-e[1], e[0]])
            a = [n @ v for v in p]; b = [n @ v for v in q]
            if max(a) <= min(b) + 1e-6 or max(b) <= min(a) + 1e-6:
                return False
    return True


def deck_and_fittings(plat, cp, cc, ct):
    """Floor deck on the front member's grid, with the seat, storage box and controls.
    Cells (i, j) are studs of the front member: i along it from the front-left corner, j inwards."""
    o1, _ = edge_frame(1)
    d = Model("platform-deck", "Floor, seat and controls")
    # wall and post footprints of all three members (platform frame), to keep the deck clear of them
    blocked = []
    for k in range(3):
        o, Rk = edge_frame(k)
        ang = math.atan2(Rk[1, 0], Rk[0, 0])
        for x in [0, 1] + list(range(2, 7)) + list(range(13, 18)):
            c = o + Rk @ np.array([x * S, 0, 0])
            blocked.append(_square(c[0], c[1], ang, 9.5))
    lines = []
    for k in (0, 2):
        o, Rk = edge_frame(k)
        lines.append((o[:2], Rk[:2, 1]))          # point on the centreline, inward normal
    cells = set()
    for i in range(-2, 22):
        for j in range(0, 18):
            cx, cy = o1[0] + i * S, o1[1] + j * S
            sq = _square(cx, cy, 0.0, 9.5)
            if any(min((v - pt) @ n for v in sq) < -9 for pt, n in lines):
                continue
            if any(_overlap2d(sq, b) for b in blocked):
                continue
            cells.add((i, j))
    tongue = {(i, j) for i in range(8, 12) for j in range(-5, 0)}
    cells |= tongue
    seat = {(i, j) for i in range(7, 13) for j in range(3, 10)}
    box = {(i, j) for i in range(8, 12) for j in range(10, 12)}
    column = {(9, -2), (10, -2), (9, -1), (10, -1)}
    pedals = {(8, -4), (8, -3), (11, -4), (11, -3)}
    throttle = {(5, 4), (5, 5)}
    used = seat | box | column | pedals | throttle
    assert used <= cells, sorted(used - cells)
    # drop lone studs on the jagged edges: a cell with no neighbour in its row can't be locked in by the tiles
    while True:
        lone = {c for c in cells - used if c[1] > 0
                and ((c[0] - 1, c[1]) not in cells or (c[0] - 1, c[1]) in used)
                and ((c[0] + 1, c[1]) not in cells or (c[0] + 1, c[1]) in used)}
        if not lone:
            break
        cells -= lone
    # lay the floor; any patch that isn't locked to the front member (checked stud by stud) is left out
    from lego import check as _check
    front = platform_member(cp, cc, ct, front=True)
    for _ in range(6):
        d.items = []
        left = fill(d, cells, cp, Z_MEM + PLATE, PLATES, along="y")
        assert not left, left
        d.step("Floor plates")
        fill(d, cells - used, 72, Z_DECK, TILES, along="x")
        fill(d, used, 72, Z_DECK, PLATES, along="x")      # crossing plates under the fittings lock the floor together
        d.step("Floor tiles")
        test = Model("deck-test")
        test.place(front, (0, 0, 0), I3)
        test.place(d, (0, 0, 0), I3)
        rep = _check.connections(test)
        loose = set()
        for x, y, _ in rep["loose_positions"]:
            for dx in (-0.5, 0, 0.5):
                for dy in (-0.5, 0, 0.5):
                    c_ = (round(x / S + dx), round(y / S + dy))
                    if c_ in cells and c_ not in used and abs(x / S - c_[0]) <= 0.6 and abs(y / S - c_[1]) <= 0.6:
                        loose.add(c_)
        if not loose:
            break
        cells -= loose
    # seat: pan 3 bricks high, back rest 9 bricks, side bolsters
    z = Z_DECK
    pan = {(i, j) for i in range(7, 13) for j in range(3, 8)}
    back = {(i, j) for i in range(7, 13) for j in range(8, 10)}
    for c in range(3):
        fill(d, pan | back, 0, z + BRICK * (c + 1), BRICKS, along="x" if c % 2 else "y")
    fill(d, {(i, j) for i in range(8, 12) for j in range(3, 8)}, 0, z + 3 * BRICK + PLATE, TILES)
    bol = {(7, j) for j in range(3, 8)} | {(12, j) for j in range(3, 8)}
    fill(d, bol, 0, z + 4 * BRICK, BRICKS)
    fill(d, bol, 0, z + 4 * BRICK + PLATE, TILES)
    for c in range(3, 7):
        fill(d, back, 0, z + BRICK * (c + 1), BRICKS, along="x" if c % 2 else "y")
    head = {(i, j) for i in range(8, 12) for j in range(8, 10)}
    fill(d, head, 0, z + 8 * BRICK, BRICKS, along="x")
    fill(d, back - head, 0, z + 7 * BRICK + PLATE, TILES)
    fill(d, head, 0, z + 8 * BRICK + PLATE, TILES)
    d.step("Seat")
    # storage box behind the seat (the CAD's "back storage")
    for c in range(5):
        fill(d, box, cc, z + BRICK * (c + 1), BRICKS, along="x" if c % 2 else "y")
    fill(d, box, cp, z + 5 * BRICK + PLATE, TILES)
    d.step("Storage box")
    # control column with the stick, pedals, throttle
    zc = z
    for c in range(4):
        zc += BRICK
        d.add("3941", 71, (9.5 * S, -1.5 * S, zc), I3)
    d.pin("4519", 0, (9.5 * S, -1.5 * S, zc + 14), axis="z")
    d.add("3713", 0, (9.5 * S, -1.5 * S, zc + 40), rx(90))
    for i in (8, 11):
        d.add("3040b", 0, (i * S, -80, z + BRICK), rz(180))
    d.add("3004", 72, (5 * S, 4.5 * S, z + BRICK), rz(90))
    d.add("4592", 72, (5 * S, 5 * S, z + BRICK + PLATE), rz(90))      # on a stud, not between two
    d.add("4593", 0, (5 * S, 5 * S, z + BRICK + PLATE), rz(90))
    d.step("Stick, throttle and pedals")
    plat.place(d, (o1[0], o1[1], 0), I3)
    plat.step("Floor, seat and controls")


LEG = 14 * S        # pivot to pivot: the end holes of a 15L beam


def leg_models():
    """One actuator leg made from ordinary Technic parts (used six times).
    Leg frame: y along the leg from the bottom pivot hole, x along the pivot pins, z = x cross y.
    A 15L beam is the ram from pivot to pivot; a 9L beam beside it is the actuator tube, a black 3L
    beam the servo motor on the side, like the real ball-screw actuators."""
    leg = Model("leg-actuator", "Actuator leg")
    leg.beam(15, 71, (0, 0, 0), (0, 1, 0), "x")              # ram, pivot hole to pivot hole
    leg.beam(9, 72, (-S, 0, 0), (0, 1, 0), "x")              # tube
    leg.beam(3, 0, (-2 * S, S, 0), (0, 1, 0), "x")           # motor
    for y in (1, 3):
        leg.pin("6558", 1, (-S, y * S, 0), axis="x")         # 3L pins through motor, tube and ram
    leg.beam(7, 72, (S, 2 * S, 0), (0, 1, 0), "x")           # tube, other side
    for y in (5, 7):
        leg.pin("6558", 1, (0, y * S, 0), axis="x")          # 3L pins through tube, ram, tube
    leg.step("Actuator leg")
    return leg


def place_leg(main, leg, gb, gt):
    """Place one leg between base yaw point gb and platform yaw point gt (swivel block centres)."""
    D = gt - gb
    h = np.cross([0, 0, 1.0], D); h /= np.linalg.norm(h)        # pivot pin axis (horizontal)
    zb = np.cross([0, 0, 1.0], h)                                # direction of the swivel block's second lobe
    mid = (gb + gt) / 2
    if (zb[:2] @ mid[:2]) > 0:                                   # keep the lobes on the outside
        h, zb = -h, -zb
    u = D / np.linalg.norm(D)
    lz = np.cross(h, u)
    O = gb - 20 * zb - 20 * h                                    # bottom pivot hole of the leg
    main.place(leg, O, np.column_stack([h, u, lz]))
    # bottom swivel: cross block on a vertical axle in the base mount, 2L pin into the leg
    main.add("6536", 72, gb, axes("x", (0, 0, 1), "y", h))
    main.pin("2780", 0, O + 10 * h, axis=h)
    main.pin("3705", 0, gb - np.array([0, 0, 30]), axis="z")      # 4L axle down into the base mount
    # top swivel: 2L pin from the leg into the cross block, 2L axle up into the tower mount plate
    # top swivel: cross block turning on the pin under the tower mount (pin hole up), axle-pin into the leg
    cb_ = gt - 20 * zb                                           # the block's axle hole
    main.add("6536", 72, cb_, axes("x", h, "y", (0, 0, 1)))
    main.pin("43093", 1, cb_ - 10 * h, axis=-h)                 # axle end in the block, pin end in the leg
