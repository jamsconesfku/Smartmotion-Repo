"""SmartMotion 6-DOF motion simulator, large LEGO model (about 1:3, three times the size of LG-001).
v3 (Sam, 28 Nov 2026): base proportions and the whole platform redone from the CAD; the platform frame is built
from Technic beams like the real aluminium tubes. v4: every joint locked so nothing can fold (rigidity check).

Copied from Sam's CAD model "SIM DEMO 2026" (DOC-10). Built with scripts/lego/kit.py; every part is checked
stud by stud and pin by pin by scripts/lego/check.py.

Kit frame: x right, y back (the rider faces -y), z up, LDU (1 stud = 20). Inside each module studs sit on
half-stud coordinates, so whole-number points are the corners between four studs (where Technic plate holes are).
"""
import math
from functools import lru_cache
import numpy as np

from lego.kit import Model, rz, rx, ry, axes, I3, C, STUD, PLATE, BRICK
from lego import ldraw, check as _check, rigidity as _rig

S = STUD
MM = 20 / 24.0            # LDU per real millimetre at 1:3 (1 stud = 24 mm)

META = {
    "title": "SmartMotion 6-DOF simulator, large model",
    "category": "SmartMotion rigs",
    "section": "sim",
    "summary": "A big, detailed model of our motion rig at about 1:3, laid out from Sam's CAD: the steel base with "
               "its centre box, six round actuators with servo motors, and the aluminium platform frame built from "
               "light grey Technic beams: a hexagon floor frame, six legs leaning out to three tower tops with "
               "sloped cowls, and the front hoop, so it looks like a hexagon from the front and from above.",
    "purpose": "A centrepiece for the stand at events and the office, and the detailed sister of the small model (LG-001).",
    "scale": "About 1:3 (1 stud = 24 mm on the real rig)",
    "source": "docs/source/lego/SIM_DEMO_2026.zip (DOC-10)",
    "steps": [
        "Measured every tube in Sam's CAD model and scaled it to 1:3.",
        "Base: three corner modules (short side and spoke) turned 120° apart, joined to three long sides at round "
        "corner nodes, with the same proportions as the real steel frame: short sides 24 studs between nodes at 45 "
        "studs out, long sides 66 studs. The base ducts (120 mm box section) are 4-stud ducts of Technic plates, "
        "bricks and tiles.",
        "Platform frame: every aluminium tube is two Technic beams pinned together. The bottom is a hexagon (beams "
        "20 and 19 holes long, hinged at the corners on axles, so the shape closes exactly), with three floor rails, "
        "a spine and a pedal V under the front tongue.",
        "Six legs lean out from the hexagon corners to the three tower tops, like the real up-beams. They join the "
        "frame and the tower tops through cross blocks on upright axles, so each leg can lean at its true angle.",
        "The front hoop stands on the two front legs: two sloped beams and a top bar. Seen from the front, the legs "
        "and the hoop make the same hexagon as the CAD model.",
        "Each tower top is a small light grey deck with the two actuator mounts underneath; a navy cowl hangs below "
        "it with its sloped face following the legs. The back tower carries the seventh motor.",
        "The floor has the CAD's shape (hexagon, front tongue for the stick column, back side wings), pinned to the "
        "frame through Technic plates. The bucket seat, stick, throttle and pedals are added from the rig "
        "specification.",
        "Every brick was checked to sit squarely on studs, every pin and axle to go into real holes, and the whole "
        "model to hold together as one piece.",
        "v4, stiffness: every joint was checked for whether it can still turn, slide or fold (scripts/lego/rigidity.py), "
        "and every one that could was locked: each tube's beams overlap by two holes or more and take two pins; the "
        "leg swivel blocks sit on axles held square by a liftarm with a cross-shaped hole at each frame corner and a "
        "round plate with a cross-shaped hole under each tower top; the hoop's joints use cross-shaped holes; the "
        "cut-corner beams are trapped on their corner axles; edge pieces on a single stud were left out. Result: "
        "nothing in the model can move except round pieces spinning in place.",
    ],
    "learning": [
        "Two beams pinned together make a good square tube, but only if every beam overlaps the other layer by two "
        "holes or more: a one-hole overlap takes one pin and folds there.",
        "One stud or one pin is a hinge. A joint only locks with two of them, or with an axle in a cross-shaped hole "
        "(a 2-hole liftarm 60483 or a round plate 4032a gives you one anywhere).",
        "A cross block (6536) on an upright axle turns a sideways pin into an upright one, so beams at any angle can "
        "join a flat frame or a deck.",
        "A frame of beams hinged at the corners closes exactly for any lengths (the hinged-triangle rule); "
        "Pythagorean triangles such as 5-12-13 put both ends of a sloping beam on the grid.",
        "At the base, the 120° joins are easiest as one pin through stacked plates at the corner, hidden under a "
        "round node.",
        "Curved slopes give the seat its rounded edges without any special parts.",
    ],
    "assumptions": [
        "Colours are a guess: the CAD model has no paint colours (light grey for the aluminium, navy cowls).",
        "Big model: about 77 cm across and 60 cm tall, around 4,200 pieces. It has not been built yet; run Studio's "
        "stability check before making instructions.",
        "The legs are fixed at the real rig's resting height (the rods slide through their top swivels).",
        "The seat, stick, throttle and pedals are not in the CAD model; they are added from the rig specification. "
        "The seat is 19 studs wide, so it sits half a stud right of the middle.",
    ],
}

PARAMS = {
    "base_colour": {"value": "dark_bluish_grey", "unit": "", "label": "Base frame colour"},
    "platform_colour": {"value": "light_bluish_grey", "unit": "", "label": "Platform frame colour"},
    "cowl_colour": {"value": "dark_blue", "unit": "", "label": "Cowling colour"},
    "trim_colour": {"value": "orange", "unit": "", "label": "Trim colour (base and motors)"},
}

# ---------------------------------------------------------------------------
# pieces by (width, length)
PLATES = {(2, 16): "4282", (2, 14): "91988", (2, 12): "2445", (2, 10): "3832", (2, 8): "3034", (2, 6): "3795",
          (2, 4): "3020", (2, 3): "3021", (2, 2): "3022", (1, 12): "60479", (1, 10): "4477", (1, 8): "3460",
          (1, 6): "3666", (1, 4): "3710", (1, 3): "3623", (1, 2): "3023b", (1, 1): "3024"}
TPLATES = {(2, 8): "3738", (2, 6): "32001", (2, 4): "3709b"}
BRICKS = {(2, 10): "3006", (2, 8): "3007", (2, 6): "2456", (2, 4): "3001", (2, 3): "3002", (2, 2): "3003",
          (1, 16): "2465", (1, 12): "6112", (1, 10): "6111", (1, 8): "3008", (1, 6): "3009", (1, 4): "3010",
          (1, 3): "3622", (1, 2): "3004", (1, 1): "3005"}
TILES = {(2, 6): "69729", (2, 4): "87079", (2, 3): "26603", (2, 2): "3068b", (1, 8): "4162", (1, 6): "6636",
         (1, 4): "2431", (1, 3): "63864", (1, 2): "3069b", (1, 1): "3070b"}


def fill(m, cells, kinds, color, z_top, along="x", maxlen=99, parity=True, shift=0):
    """Cover stud cells (i, j) (stud centre at ((i+0.5), (j+0.5)) studs) with the longest pieces that fit, in strips
    running `along` x or y; 2-wide strips start on an even row so the next layer can bond across them.
    Returns the list of placed (pid, cells)."""
    left = set(cells)
    order = sorted(left, key=(lambda c: (c[1], c[0])) if along == "x" else (lambda c: (c[0], c[1])))
    sizes = sorted(kinds.keys(), key=lambda k: (-k[0], -k[1]))
    out = []
    for c in order:
        if c not in left:
            continue
        for w, l in sizes:
            if l > maxlen:
                continue
            if parity and w == 2 and (c[1] if along == "x" else c[0]) % 2:
                continue
            a, b = (l, w) if along == "x" else (w, l)
            block = [(c[0] + di, c[1] + dj) for di in range(a) for dj in range(b)]
            if all(q in left for q in block):
                cx, cy = c[0] + a / 2, c[1] + b / 2
                m.add(kinds[(w, l)], color, (cx * S, cy * S, z_top), I3 if a >= b else rz(90))
                left -= set(block)
                out.append((kinds[(w, l)], block))
                break
    assert not left, sorted(left)[:5]
    return out


def tplate_strip(m, color, axis, fixed, a0, a1, z_top, used, first=None):
    """Technic plates with holes (2 wide) along `axis` ('x' or 'y') centred on the line `fixed`, covering
    studs a0..a1-1 along the axis. Holes land on whole-number points of the centre line."""
    n = a1 - a0
    pos = a0
    while n > 0:
        L = next((L for L in (8, 6, 4) if L <= n), None)
        if L is None:
            raise ValueError("Technic plate strip must be an even length of 4 or more")
        if n - L == 2:                 # no 2x2 Technic plate: finish with 6 + 4 instead of 8 + 2
            L -= 2
        if first is not None:
            L, first = first, None
        c = pos + L / 2
        if axis == "x":
            m.add(TPLATES[(2, L)], color, (c * S, fixed * S, z_top), I3)
            used |= {(pos + k, fixed + d) for k in range(L) for d in (-1, 0)}
        else:
            m.add(TPLATES[(2, L)], color, (fixed * S, c * S, z_top), rz(90))
            used |= {(fixed + d, pos + k) for k in range(L) for d in (-1, 0)}
        pos += L
        n -= L


# heights in the base ducts
P0, P1, P2 = 8, 16, 24               # tops of the three plate layers
B_TOP = [48, 72, 96]                 # tops of the three brick courses
D_TOP = 104                          # top of the duct tiles

# base geometry (studs): long sides join the corner modules at (+-PX, QY) on the corner module's grid
PX, QY = 12, -45
SPOKE_END = -15                      # spokes stop at the centre box's short wall
BOX_LONG = 12                        # long walls of the centre box (wall row), studs from the centre
BOX_HALF = 10                        # half length of the long walls
BOX_TOP = 344
TONGUE_Z = [D_TOP + BRICK * (v + 1) for v in range(3)]    # bottoms of the three hub tongues (128, 152, 176)


def R(deg):
    return rz(deg)


def vpin(m, xy, zc, color=0, pid="2780"):
    m.pin(pid, color, (xy[0] * S, xy[1] * S, zc), axis="z")


def duct_cells(rect, near=None, r=0.0):
    """Cells inside the rectangle (x0, x1, y0, y1) in studs (edges on whole numbers), skipping any within r
    studs of the points in `near`."""
    x0, x1, y0, y1 = rect
    out = set()
    for i in range(x0, x1):
        for j in range(y0, y1):
            if near and any(math.hypot(i + 0.5 - px, j + 0.5 - py) < r for px, py in near):
                continue
            out.add((i, j))
    return out


def layer_fill(m, cells, layer, cb, ct, tiles_ok=None):
    """Fill duct cells for one layer: 0..2 plates, 3..5 bricks, 6 tiles. Alternate the strip direction."""
    along = "x" if layer % 2 == 0 else "y"
    if layer <= 2:
        fill(m, cells, PLATES, cb, (P0, P1, P2)[layer], along)
    elif layer <= 5:
        fill(m, cells, BRICKS, cb, B_TOP[layer - 3], along)
    else:
        t = cells if tiles_ok is None else cells & tiles_ok
        if t:
            fill(m, t, TILES, cb, D_TOP, along)
        rest = cells - t
        if rest:
            fill(m, rest, PLATES, cb, D_TOP, along)


def free_studs(m):
    """Up-facing studs of m's own parts that nothing in m sits on: (pid, position)."""
    parts = [it[1] for it in m.items if it[0] == "part"]
    studs, recs = [], set()
    for p in parts:
        W = p.rot @ C.T
        f = ldraw.features(p.pid)
        for sp, up in f["studs"]:
            if (W @ up)[2] > 0.99:
                studs.append((p.pid, W @ sp + p.pos))
        if not _check.is_connector(p.pid) and _check._is_system(p.pid):
            lo, hi = (np.array(v, float) for v in ldraw.bbox(p.pid))
            yb = _check.BOTTOM.get(p.pid, hi[1])
            xs = np.arange(lo[0] + 10, hi[0] - 9.9, 20) if hi[0] - lo[0] >= 19 else [(lo[0] + hi[0]) / 2]
            zs = np.arange(lo[2] + 10, hi[2] - 9.9, 20) if hi[2] - lo[2] >= 19 else [(lo[2] + hi[2]) / 2]
            for x in xs:
                for z in zs:
                    recs.add(tuple(np.round((W @ np.array([x, yb, z]) + p.pos) / 2).astype(int)))
    out = []
    for pid, q in studs:
        k = np.round(q / 2).astype(int)
        if not any((k[0] + a, k[1] + b, k[2] + c) in recs for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)):
            out.append((pid, q))
    return out


def cap(m, color, pick=lambda pid, q: True):
    """Cover the free studs of m's own parts that `pick` chooses with the longest 1-wide tiles that fit
    (runs along x first, then along y, then single tiles). Returns the number of tiles."""
    left = {(int(round(q[0] / 10)), int(round(q[1] / 10)), int(round(q[2]))) for pid, q in free_studs(m) if pick(pid, q)}
    sizes = sorted([k[1] for k in TILES if k[0] == 1], reverse=True)
    n = 0
    for axis in (0, 1, None):
        for k in sorted(left, key=lambda k: (k[2], k[1 - axis], k[axis]) if axis is not None else k):
            if k not in left:
                continue
            run = [k]
            if axis is not None:
                while True:
                    q = list(run[-1]); q[axis] += 2; q = tuple(q)
                    if q not in left:
                        break
                    run.append(q)
                if len(run) < 2:
                    continue
            while run:
                L = next(L for L in sizes if L <= len(run))
                piece, run = run[:L], run[L:]
                c = np.mean([[a[0] * 10, a[1] * 10] for a in piece], axis=0)
                m.add(TILES[(1, L)], color, (c[0], c[1], piece[0][2] + PLATE), rz(90) if axis == 1 else I3)
                left -= set(piece)
                n += 1
    return n


# ---------------------------------------------------------------------------
def corner_module(variant, cb, ct, cc):
    """Base corner ("T duct"): short side along x at y = QY, spoke along y towards the centre, the short wall of
    the centre box above the spoke end, and a hub tongue that leaves that wall at a height set by `variant`
    (so the three tongues cross the centre one above the other with a gap), carrying the long wall of the box
    on the far side. Front corner shown; the others are turned 120°."""
    m = Model(f"xl-base-corner-{variant + 1}", f"Base corner module {variant + 1} of 3")
    A = [(PX, QY), (-PX, QY)]
    NEAR_R = 3.3
    short = duct_cells((-PX - 2, PX + 2, QY - 2, QY + 2), near=A, r=NEAR_R)
    spoke = duct_cells((-2, 2, QY + 2, SPOKE_END), None)
    flange = duct_cells((-4, 4, SPOKE_END - 2, SPOKE_END), None)       # short wall of the box, 2 studs thick
    body = short | spoke | flange
    for layer in range(7):
        used = set()
        if layer in (0, 2):
            z = (P0, P1, P2)[layer]
            if layer == 0:
                tplate_strip(m, cb, "x", QY, -PX - 2, PX + 2, z, used)       # holes at x = -15..15, nodes at +-14
            tplate_strip(m, cb, "y", 0, QY + 2, SPOKE_END, z, used)
        layer_cells = body - used
        if layer >= 1:
            layer_cells = {c for c in layer_cells
                           if not any(math.hypot(c[0] + .5 - px, c[1] + .5 - py) < NEAR_R for px, py in A)}
        layer_fill(m, layer_cells, layer, cb, ct, tiles_ok=body - flange)
        m.step(("Bottom Technic plates", "Second plate layer", "Third plate layer", "First course", "Second course",
                "Third course", "Tiles")[layer])
    # short wall above the spoke end; the hub tongue (two staggered layers of Technic plates) is part of it
    tongue = duct_cells((-1, 1, SPOKE_END - 2, BOX_LONG + 1))
    zt = D_TOP
    k = 0
    while zt + PLATE < BOX_TOP:
        if zt == TONGUE_Z[variant]:
            for lay, first in ((0, None), (1, 4)):
                used = set()
                tplate_strip(m, cb, "y", 0, SPOKE_END - 2, BOX_LONG + 1, zt + PLATE, used, first=first)
                fill(m, flange - used, PLATES, cb, zt + PLATE, "x" if lay else "y")
                zt += PLATE
            continue
        if zt + BRICK + PLATE > BOX_TOP:
            break
        zt += BRICK
        fill(m, flange, BRICKS, cb, zt, "x" if k % 2 else "y")
        k += 1
    fill(m, flange, TILES, ct, zt + PLATE, "x")
    m.step("Short wall of the centre box and hub tongue")
    # long wall on the far side: the tongue's far end widens into a carrier (two plates, bonded to the tongue);
    # wall courses hang below it and stand on it
    zc = TONGUE_Z[variant]
    carrier = duct_cells((-BOX_HALF, BOX_HALF, BOX_LONG - 1, BOX_LONG + 1))
    tongue_end = duct_cells((-1, 1, BOX_LONG - 1, BOX_LONG + 1))
    fill(m, carrier - tongue_end, PLATES, cb, zc + PLATE, "x", parity=False)
    fill(m, carrier - tongue_end, PLATES, cb, zc + 2 * PLATE, "x", parity=False, maxlen=6)
    wall = duct_cells((-BOX_HALF, BOX_HALF, BOX_LONG, BOX_LONG + 1))
    zb = zc
    k = 0
    while zb - BRICK >= 8:                                    # courses hanging below the carrier
        fill(m, wall, BRICKS, cb, zb, "x", maxlen=8 if k % 2 else 6)
        zb -= BRICK
        k += 1
    zt = zc + 2 * PLATE
    k = 0
    while zt + BRICK + PLATE <= BOX_TOP:
        zt += BRICK
        fill(m, wall, BRICKS, cb, zt, "x", maxlen=8 if k % 2 else 6)
        k += 1
    fill(m, wall, TILES, ct, zt + PLATE, "x")
    m.step("Long wall of the centre box")
    # smooth tiles on the tongue and carrier inside the box, clear of where the other tongues cross the middle
    cap(m, cb, lambda pid, q: TONGUE_Z[0] < q[2] < BOX_TOP - BRICK and math.hypot(q[0], q[1]) > 2.6 * S)
    m.step("Tiles inside the centre box")
    return m


def long_side(cb, ct, length, pivots_x):
    """Long side of the base from node A (x = 0) to node B (x = length), with the corner nodes on both ends and
    the actuator gussets. Its grid: x along the side, y across (centre line y = 0)."""
    m = Model("xl-base-long-side", "Base long side")
    nodes = [(0, 0), (length, 0)]
    NEAR_R = 3.3
    low = duct_cells((0, length, -2, 2), near=nodes, r=NEAR_R)          # layers 0 and 1 keep clear of the corners
    full = duct_cells((-2, length + 2, -2, 2))                           # layer 2 runs under the nodes
    upper = full - duct_cells((-2, 2, -2, 2)) - duct_cells((length - 2, length + 2, -2, 2))
    gus = set()
    for px in pivots_x:
        gus |= duct_cells((px - 3, px + 3, -1, 1))
    for layer in range(7):
        used = set()
        if layer == 0:
            lo = min(c[0] for c in low)
            hi = max(c[0] for c in low) + 1
            if (hi - lo) % 2:
                hi -= 1
            tplate_strip(m, cb, "x", 0, lo, hi, P0, used)
            cells = low - used
        elif layer == 1:
            cells = low
        elif layer == 2:
            # Technic plates along the centre line, with holes at both node centres (x = 0 and x = length)
            tplate_strip(m, cb, "x", 0, -2, length + 1 if length % 2 else length + 2, P2, used)
            cells = full - used
        else:
            cells = upper
        layer_fill(m, cells, layer, cb, ct, tiles_ok=upper - gus)
        m.step(("Bottom Technic plates", "Second plate layer", "Third plate layer (runs under the corner nodes)",
                "First course", "Second course", "Third course", "Tiles")[layer])
    # round corner nodes on the third plate layer: the pin through their centre also goes through the corner
    # module's bottom plate. Layer 1 stays empty under them, so nothing rests on the corner module's studs
    # (which run at 60° to these).
    for nx, _ in nodes:
        zt = P2
        for _ in range(3):
            zt += BRICK
            m.add("87081", cb, (nx * S, 0, zt), I3)
        m.add("3960", ct, (nx * S, 0, zt + 16), I3)
    m.step("Corner nodes")
    # gussets under the actuators: two full courses, then a 2x2 core with 45° slopes either side, a third course
    # and a Technic plate whose centre hole takes the actuator's swivel axle
    for px in pivots_x:
        zt = D_TOP
        for k in range(2):
            zt += BRICK
            fill(m, duct_cells((px - 3, px + 3, -1, 1)), BRICKS, cb, zt, "x" if k % 2 == 0 else "y")
        zt += BRICK
        fill(m, duct_cells((px - 1, px + 1, -1, 1)), BRICKS, cb, zt, "x")
        m.add("3039", cb, ((px - 1.5) * S, 0, zt), rz(-90))
        m.add("3039", cb, ((px + 1.5) * S, 0, zt), rz(90))
        zt += BRICK
        fill(m, duct_cells((px - 1, px + 1, -1, 1)), BRICKS, cb, zt, "y")
        used = set()
        tplate_strip(m, cb, "x", 0, px - 2, px + 2, zt + PLATE, used)
        m.add("4032a", ct, (px * S, 0, zt + 2 * PLATE), I3)       # round spacer the actuator's swivel turns on
    cap(m, cb, lambda pid, q: D_TOP + BRICK < q[2] < D_TOP + 4 * BRICK)          # the slopes; the swivel needs the top
    m.step("Actuator gussets")
    return m


# ===========================================================================
# PLATFORM: the CAD's aluminium frame ("Aluminium Platform 2026"), built from light grey Technic beams two beams
# thick (pinned together, like square tubes). Its own frame: origin at the middle of the floor hexagon, z = 0 under
# the bottom frame. On the floor grid whole-number points are Technic hole points (between studs).
HX, HY = 10, 17                    # front and back bottom beams: x = -10..10 at y = -17 and y = +17
A_LEN, D_LEN = 19, 20              # the cut-corner (A) and side (D) bottom beams, holes apart
LZ = 10                            # hole height of the bottom frame's lower layer (the upper layer is 20 higher)
F0 = 40                            # top of the bottom frame: the floor starts here
FLOOR_TOP = F0 + 3 * PLATE         # Technic plates, plates, tiles
LEG_N = 20                         # the six tower legs, holes apart
LEG_Z = 50                         # height of the legs' bottom pins (on the swivel blocks on the corner axles)
DECK_Z = 18                        # tower deck above the leg-top pins: swivel block, round plate with axle hole
TOP_W = {"front": 10, "back": 11}  # tower tops: studs between the two legs' top axles
HOOP_N, BAR_N = 16, 20             # front hoop: sloped beams and top bar, holes apart
MOUNT_Y = 4                        # actuator mounts: studs out from the tower top's inner edge
BEAM_LEN = (15, 13, 11, 9, 7, 5, 3, 2, 1)
TBRICKS = {(1, 16): "3703", (1, 14): "32018", (1, 12): "3895", (1, 10): "2730", (1, 8): "3702", (1, 6): "3894",
           (1, 4): "3701", (1, 2): "3700", (1, 1): "6541"}


@lru_cache(maxsize=None)
def beam_split(n):
    """Fewest thick beams (fewest 1- and 2-hole ones) making a run of n holes."""
    if n == 0:
        return ()
    best = None
    for L in BEAM_LEN:
        if L <= n:
            r = beam_split(n - L)
            if r is None:
                continue
            c = (L,) + r
            if best is None or (len(c), c.count(1), c.count(2)) < (len(best), best.count(1), best.count(2)):
                best = c
    return best


def member(m, color, p0, u, axis, n, layers, skip=(), lock=()):
    """A beam 'tube': layers of thick beams along u from hole 0 at p0 (LDU) to hole n, holes along `axis`.
    layers: (offset, first hole, last hole); a layer sits offset * 20 LDU along `axis`. Joints are staggered
    between layers, and every beam is held to each beam it overlaps by at least two pins (one pin would let them
    fold), counting the pins in `skip` that other parts put through both layers. `lock`: (offset, end hole)
    pairs where the layer ends in a 2-hole liftarm with a cross-shaped axle hole, so an axle there can't turn.
    Returns hole(i, offset)."""
    p0, u, ax = np.asarray(p0, float), np.asarray(u, float), np.asarray(axis, float)
    u, ax = u / np.linalg.norm(u), ax / np.linalg.norm(ax)
    hole = lambda i, off=0: p0 + u * i * S + ax * off * S
    # choose each layer's beam lengths so that every beam overlaps each beam of the next layer by two holes or
    # more (or not at all): then every pair can take two pins and nothing folds
    def options(off, a0, a1):
        lo_lock, hi_lock = (off, a0) in lock, (off, a1) in lock
        b0, b1 = a0 + 2 * lo_lock, a1 - 2 * hi_lock
        cnt = b1 - b0 + 1
        seen = []
        for f in (None, 15, 13, 11, 9, 7, 5, 3, 2):
            for g_ in (None, 3, 5, 7, 9, 2):
                if f is not None and f >= cnt:
                    continue
                rest = cnt - (f or 0)
                if g_ is not None and (f is None or g_ >= rest):
                    continue
                mid = beam_split(rest - (g_ or 0)) if f is not None else beam_split(cnt)
                if mid is None:
                    continue
                pcs = ((f,) if f else ()) + mid + ((g_,) if g_ else ())
                pcs = ((2,) if lo_lock else ()) + pcs + ((2,) if hi_lock else ())
                if pcs not in seen:
                    seen.append(pcs)
        out = []
        for pcs in seen:
            sp, k = [], a0
            for L in pcs:
                sp.append((k, k + L - 1))
                k += L
            out.append((pcs, sp))
        return out

    def ok(s1, s2):
        """No one-hole overlaps, and the beams of both layers all link up through overlaps of two holes or more."""
        nodes = [(0, a_) for a_ in range(len(s1))] + [(1, b_) for b_ in range(len(s2))]
        adj = {nd: [] for nd in nodes}
        for a_, (c0, c1) in enumerate(s1):
            for b_, (d0, d1) in enumerate(s2):
                ov = min(c1, d1) - max(c0, d0) + 1
                if ov == 1:
                    return False
                if ov >= 2:
                    adj[(0, a_)].append((1, b_))
                    adj[(1, b_)].append((0, a_))
        seen, todo = {nodes[0]}, [nodes[0]]
        while todo:
            for nb in adj[todo.pop()]:
                if nb not in seen:
                    seen.add(nb)
                    todo.append(nb)
        return len(seen) == len(nodes)

    opts = [options(*ly) for ly in layers]
    best = None
    def search(i, chosen):
        nonlocal best
        if best is not None:
            return
        if i == len(layers):
            best = list(chosen)
            return
        for pcs, sp in opts[i]:
            if i == 0 or ok(chosen[-1][1], sp):
                chosen.append((pcs, sp))
                search(i + 1, chosen)
                chosen.pop()
    search(0, [])
    if best is None:
        best = [o[0] for o in opts]
    spans = []
    for (off, a0, a1), (pieces, sp) in zip(layers, best):
        lo_lock, hi_lock = (off, a0) in lock, (off, a1) in lock
        for idx_, ((c0, c1), L) in enumerate(zip(sp, pieces)):
            if lo_lock and idx_ == 0:
                m.add("60483", color, hole(a0, off), axes("y", u, "z", ax))          # axle hole at a0
            elif hi_lock and idx_ == len(pieces) - 1:
                m.add("60483", color, hole(a1, off), axes("y", -u, "z", ax))         # axle hole at a1
            else:
                m.beam(L, color, hole(c0, off), u, ax)
        spans.append(sp)
    pinned = set()
    for (o1, _, _), (o2, _, _), s1, s2 in zip(layers, layers[1:], spans, spans[1:]):
        for c0, c1 in s1:
            for d0, d1 in s2:
                lo, hi = max(c0, d0), min(c1, d1)
                if lo > hi:
                    continue
                have = [i for i in range(lo, hi + 1) if i in skip]
                free = [i for i in range(lo, hi + 1) if i not in skip]
                want = {i for i in free if i in (lo, hi) or (i - lo) % 2 == 0}
                if len(want) + len(have) < 2:
                    want |= set(free[:2 - len(have)])
                for i in sorted(want):
                    if (i, o1, o2) not in pinned:
                        pinned.add((i, o1, o2))
                        m.pin("2780", 0, hole(i, (o1 + o2) / 2), axis=ax)
    return hole


def apex(P, Q, a, b, side):
    """The point a from P and b from Q, on the left (side 1) or right (-1) of P -> Q."""
    d = Q - P
    L = np.linalg.norm(d)
    x = (L * L + a * a - b * b) / (2 * L)
    h = math.sqrt(a * a - x * x)
    e = d / L
    return P + e * x + np.array([-e[1], e[0]]) * h * side


def hexagon():
    V0, V1 = np.array([-HX, -HY], float), np.array([HX, -HY], float)
    V3, V4 = np.array([HX, HY], float), np.array([-HX, HY], float)
    V2 = apex(V1, V3, A_LEN, D_LEN, -1)
    V5 = V2 * np.array([-1.0, 1.0])
    return [V0, V1, V2, V3, V4, V5]


def v3(p, z=0.0):
    return np.array([p[0], p[1], z], float)


def inside(pt, poly):
    x, y = pt
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def seg_dist(p, a, b):
    p, a, b = (np.asarray(v, float) for v in (p, a, b))
    t = np.clip((p - a) @ (b - a) / max((b - a) @ (b - a), 1e-9), 0, 1)
    return float(np.linalg.norm(p - a - t * (b - a)))


def platform(cp, cc, ct):
    m = Model("xl-platform", "Motion platform")
    V = hexagon()
    up = np.array([0, 0, 1.0])
    # ---- bottom frame: the hexagon, floor rails, the spine and pedal V under the front tongue
    fr = Model("xl-platform-frame", "Platform bottom frame")
    floor_holes = set()
    sides = [(0, 1, "D"), (1, 2, "A"), (2, 3, "D"), (3, 4, "A"), (4, 5, "D"), (5, 0, "A")]
    for a, b, kind in sides:
        d = V[b] - V[a]
        n = int(round(np.linalg.norm(d)))
        assert abs(np.linalg.norm(d) - n) < 0.02, (a, b, np.linalg.norm(d))
        u = v3(d / np.linalg.norm(d))
        skip = set()
        if (a, b) in ((0, 1), (3, 4)):                      # front and back beams: pins up into the floor
            for i in range(n + 1):
                x = V[a][0] + d[0] / n * i
                if abs(x) <= 7 and int(round(x)) % 2:
                    skip.add(i)
                    floor_holes.add((int(round(x)), int(round(V[a][1]))))
        layers = [(0, 2, n - 2), (1, 0, n)] if kind == "D" else [(0, 0, n), (1, 2, n - 2)]
        member(fr, cp, v3(V[a] * S, LZ), u, up, n, layers, skip)
    for x in (-8, 0, 8):                                     # floor rails
        skip = {i for i in range(31) if (i - 15) % 2}
        member(fr, cp, (x * S, -15 * S, LZ), (0, 1, 0), up, 30, [(0, 0, 30), (1, 0, 30)], skip)
        floor_holes |= {(x, i - 15) for i in skip}
    skip = {i for i in range(13) if i % 2 == 0}              # spine under the front tongue, y = -19..-31
    member(fr, cp, (0, -19 * S, LZ), (0, -1, 0), up, 12, [(0, 0, 12), (1, 0, 12)], skip)
    floor_holes |= {(0, -19 - i) for i in skip}
    for sx in (1, -1):                                       # the pedal V (5-12-13 triangle: both ends on the grid)
        member(fr, cp, (6 * sx * S, -19 * S, LZ), (-5 * sx, -12, 0), up, 13, [(0, 0, 13), (1, 0, 13)], {0, 13})
        floor_holes |= {(6 * sx, -19), (sx, -31)}
    for x, y in floor_holes:
        fr.pin("2780", 0, (x * S, y * S, 28), axis="z")      # through both layers and the floor's Technic plate
    for k, p in enumerate(V):
        # corner: a 2-hole liftarm under the frame, pinned up into the side beam's next hole, holds the corner axle
        # square (its cross-shaped hole), so the leg's swivel block on top can't turn; the cut-corner beam's end
        # is trapped on the axle between this liftarm and the side beam
        j = {0: 1, 1: 0, 2: 3, 3: 2, 4: 5, 5: 4}[k]
        e = (V[k] - V[j]) / np.linalg.norm(V[k] - V[j])
        fr.add("60483", cp, v3(p * S, -10), axes("y", v3(-e), "z", up))
        fr.pin("6558", 0, v3((p - e) * S, 10), axis="z")      # through the liftarm and up into the side beam
        fr.pin("32073", 71, v3(p * S, 30), axis="z")         # corner axle: liftarm, both beams, the swivel block
    fr.step("Bottom frame")
    m.place(fr)
    m.step("Bottom frame")
    # ---- the six legs, leaning out to the three tower tops
    def outward(i):
        j = {0: 1, 1: 0, 2: 3, 3: 2, 4: 5, 5: 4}[i]           # the other end of this corner's D beam
        e = (V[i] - V[j]) / np.linalg.norm(V[i] - V[j])
        n = np.array([-e[1], e[0]])
        if n @ (V[i] + V[j]) < 0:
            n = -n
        return e, n
    towers = [("front", 2, 1), ("back", 4, 3), ("front", 0, 5)]     # clockwise, so the tower's y points outwards
    cosines = {}
    for kind, a, b in towers:
        ea, _ = outward(a)
        eb, _ = outward(b)
        lo, hi = 0.15, 0.8
        for _ in range(60):
            c = (lo + hi) / 2
            dist = np.linalg.norm(V[a] + LEG_N * c * ea - V[b] - LEG_N * c * eb)
            lo, hi = (c, hi) if dist > TOP_W[kind] else (lo, c)
        cosines[a] = cosines[b] = (lo + hi) / 2
    tops = {}
    for i in range(6):
        e, nrm = outward(i)
        e3, n3 = v3(e), v3(nrm)
        rot = axes("x", up, "y", np.cross(e3, up))
        m.add("6536", 72, v3(V[i] * S, LEG_Z), rot)                    # swivel block on the corner axle
        c = cosines[i]
        s = math.sqrt(1 - c * c)
        B = v3((V[i] - e) * S, LEG_Z)
        dirv = c * e3 + s * up
        member(m, cp, B, dirv, n3, LEG_N, [(1, 0, LEG_N), (2, 0, LEG_N)], {0, LEG_N},
               lock={(1, LEG_N)} if i in (0, 1) else ())
        m.pin("6558", 0, B + n3 * S, axis=n3)
        T_pin = B + dirv * LEG_N * S
        T_ax = T_pin + e3 * S
        m.add("6536", 72, T_ax, rot)
        if i in (0, 1):
            m.pin("32073", 71, T_pin, axis=n3)                           # also through the hoop
        else:
            m.pin("6558", 0, T_pin + n3 * S, axis=n3)
        tops[i] = (T_pin, T_ax, e3, n3)
    m.step("Legs")
    # ---- front hoop on the two front legs
    T_l, T_r = tops[0][0], tops[1][0]
    n3 = tops[1][3]
    cphi = (T_r[0] / S - BAR_N / 2) / HOOP_N
    sphi = math.sqrt(1 - cphi * cphi)
    jt = {}
    for i, T in ((0, T_l), (1, T_r)):
        e3 = tops[i][2]
        dj = -cphi * e3 + sphi * up
        member(m, cp, T, dj, n3, HOOP_N, [(-1, 0, HOOP_N), (-2, 0, HOOP_N)], {0, HOOP_N},
               lock={(-1, 0), (-1, HOOP_N)})
        jt[i] = T + dj * HOOP_N * S
    member(m, cp, jt[0], (1, 0, 0), n3, BAR_N, [(-3, 0, BAR_N), (-4, 0, BAR_N)], {0, BAR_N},
           lock={(-3, 0), (-3, BAR_N)})
    for i in (0, 1):
        m.pin("3705", 71, jt[i] - n3 * 2.5 * S, axis=n3)
    m.step("Front hoop")
    # ---- tower tops, cowls and actuator mounts (each tower on its own grid: x from leg a's top axle to leg b's)
    pivots = []
    for kind, a, b in towers:
        d = TOP_W[kind]
        Ta, Tb = tops[a][1], tops[b][1]
        xh = (Tb - Ta)[:2] / np.linalg.norm((Tb - Ta)[:2])
        yh = np.array([-xh[1], xh[0]])
        assert yh @ Ta[:2] > 0
        zT = Ta[2]
        loc = lambda p: np.array([(p[:2] - Ta[:2]) @ xh, (p[:2] - Ta[:2]) @ yh]) / S
        ea_l = np.array([tops[a][2][:2] @ xh, tops[a][2][:2] @ yh])
        eb_l = np.array([tops[b][2][:2] @ xh, tops[b][2][:2] @ yh])
        t = tower(kind, d, cp, cc, ct, zT, ea_l, eb_l,
                  [(loc(tops[i][0]), loc(v3((V[i] - tops[i][2][:2]) * S))) for i in (a, b)])
        ang = math.degrees(math.atan2(xh[1], xh[0]))
        m.place(t, (Ta[0], Ta[1], zT + DECK_Z), rz(ang))
        ps = []
        for px in t.info["pivots"]:
            g = Ta[:2] + (xh * px + yh * MOUNT_Y) * S
            ps.append(np.array([g[0], g[1], zT + DECK_Z - 68]))   # middle of the swivel block on the mount's pin
        pivots.append(ps)
    m.step("Tower tops, cowls and actuator mounts")
    # ---- floor, seat and controls
    m.place(floor_deck(cp, cc, ct, V, floor_holes, fr, outward))
    m.step("Floor, seat and controls")
    return m, pivots


def tower(kind, d, cp, cc, ct, zT, ea, eb, legs):
    """Tower top (light grey deck on the two leg-top axles), the cowl hanging under it and the two actuator
    mounts. Local frame: x from leg a's top axle (0, 0) to leg b's (d, 0), y outwards, z = 0 under the deck."""
    t = Model(f"xl-tower-{kind}", f"{'Front' if kind == 'front' else 'Back'} tower top and cowl")
    # deck: Technic plates at both axles, plates, a crossing layer and tiles
    poly = [(-2, -1), (d + 2, -1), (d + 2, 0), (d / 2 + 3.6, 6), (d / 2 - 3.6, 6), (-2, 0)]
    deck = {(i, j) for i in range(-3, d + 3) for j in range(-1, 6) if inside((i + 0.5, j + 0.5), poly)}
    motor = {(int(round(d / 2)) + a, 2 + b) for a in (-1, 0) for b in (-1, 0)} if kind == "back" else set()
    for _ in range(6):                          # drop deck cells that would not be tied in
        dk = Model("deck")
        used = set()
        for x0 in (0, d):
            dk.add("3709b", cp, (x0 * S, 0, PLATE), I3)
            used |= {(x0 + k, j) for k in (-2, -1, 0, 1) for j in (-1, 0)}
        fill(dk, deck - used, PLATES, cp, PLATE, "y")
        used = set()
        for x0, lo in ((0, -1), (d, d - 4)):
            dk.add("32001", cp, ((lo + 3) * S, 0, 2 * PLATE), I3)
            used |= {(lo + k, j) for k in range(6) for j in (-1, 0)}
        fill(dk, deck - used, PLATES, cp, 2 * PLATE, "x")
        fill(dk, deck - motor, TILES, cp, 3 * PLATE, "x")
        if motor:
            fill(dk, motor, PLATES, cp, 3 * PLATE, "x")
        rep = _check.connections(dk)
        if rep["pieces"] == 1:
            break
        comp = rep["component"]
        main_c = comp[0]
        placed = list(dk.walk())
        for i, c in enumerate(comp):
            if c != main_c:
                x, y = placed[i][2][:2] / S
                deck -= {(int(math.floor(x + dx)), int(math.floor(y + dy))) for dx in (-0.4, 0.4) for dy in (-0.4, 0.4)}
    t.items += dk.items
    for x0 in (0, d):
        # the leg-top swivel block's axle goes through a round plate with a cross-shaped hole into the deck, so
        # the deck can't turn on it
        t.add("4032a", cp, (x0 * S, 0, 0), I3)
        t.pin("32062", 0, (x0 * S, 0, -6), axis="z")
    t.step("Tower top")
    # actuator mounts: two bricks and a plate with a pin underneath; the actuator's swivel hangs on the pin
    pivots = [int(round(d / 2 - 2.2)), int(round(d / 2 + 2.2))]
    for px in pivots:
        t.add("3003", cp, (px * S, MOUNT_Y * S, 0), I3)
        t.add("3003", cp, (px * S, MOUNT_Y * S, -BRICK), I3)
        t.add("2476a", cp, (px * S, MOUNT_Y * S, -2 * BRICK), I3)
    t.step("Actuator mounts")
    # cowl: a hollow wedge of bricks hanging under the deck, its sloped inner face along the legs
    (ta, ba), (tb, bb) = legs
    z_leg_top, z_leg_bot = -DECK_Z, LEG_Z - (zT + DECK_Z)
    def y_in(z):
        f = (z - z_leg_top) / (z_leg_bot - z_leg_top)
        return ((ta[1] + tb[1]) / 2) * (1 - f) + ((ba[1] + bb[1]) / 2) * f
    def sd(q, origin, e, sign):
        return sign * (e[0] * (q[1] - origin[1]) - e[1] * (q[0] - origin[0]))
    mid = (d / 2, 1.0)
    sa = 1 if sd(mid, (0, 0), ea, 1) > 0 else -1
    sb = 1 if sd(mid, (d, 0), eb, 1) > 0 else -1
    k = 0
    above = deck - {(x0 + a, b) for x0 in (0, d) for a in (-1, 0) for b in (-1, 0)}
    while (zT + DECK_Z) - BRICK * (k + 1) >= FLOOR_TOP:
        top = -BRICK * k
        yi = y_in(top - 12)
        R = set()
        for i in range(-25, d + 25):
            for j in range(-14, 2):
                q = (i + 0.5, j + 0.5)
                if q[1] >= yi and sd(q, (0, 0), ea, sa) >= 1 and sd(q, (d, 0), eb, sb) >= 1 and \
                        (k > 0 or min(math.hypot(q[0], q[1]), math.hypot(q[0] - d, q[1])) >= 1.6):
                    R.add((i, j))
        ringc = {c for c in R if c[1] + 0.5 < yi + 2 or c[1] == 1
                 or sd((c[0] + .5, c[1] + .5), (0, 0), ea, sa) < 3 or sd((c[0] + .5, c[1] + .5), (d, 0), eb, sb) < 3}
        while ringc:                       # every brick has to hang from the course above it
            trial = fill(Model("trial"), ringc, BRICKS, cc, top, "x" if k % 2 else "y")
            bad = [set(b) for _, b in trial if len(set(b) & above) < min(2, len(b))]   # two studs, or it swivels
            if not bad:
                break
            for b in bad:
                ringc -= b
        if ringc:
            fill(t, ringc, BRICKS, cc, top, "x" if k % 2 else "y")
        above = ringc
        k += 1
    cap(t, cc, lambda pid, q: q[2] < -4)
    t.step("Cowl")
    if kind == "back":                                         # the seventh motor (belt tensioner) on the back top
        mx = int(round(d / 2))
        for zz in (1, 2):
            t.add("3003", 0, (mx * S, 2 * S, 3 * PLATE + BRICK * zz), I3)
        t.add("14769", ct, (mx * S, 2 * S, 3 * PLATE + 2 * BRICK + PLATE), I3)
        t.step("Seventh motor")
    t.info = {"pivots": pivots}
    return t


def ring(x0, x1, y0, y1, t=2):
    """Cells of a rectangular ring t studs thick (x0..x1-1, y0..y1-1)."""
    return {(i, j) for i in range(x0, x1) for j in range(y0, y1)
            if i < x0 + t or i >= x1 - t or j < y0 + t or j >= y1 - t}


def box(x0, x1, y0, y1):
    return {(i, j) for i in range(x0, x1) for j in range(y0, y1)}


def stack(d, cells, color, z, courses, kinds=None, shrink=None):
    """Courses of bricks on `cells` from z (top of what's below), alternating direction. Returns the new top."""
    for k in range(courses):
        z += BRICK
        fill(d, cells if shrink is None else shrink(k, cells), kinds or BRICKS, color, z, "x" if k % 2 else "y")
    return z


def curved(d, cells, color, z, down):
    """Cover cells with curved slopes (2x2 where they fit, 2x1 to finish) sitting on z, curving down towards `down`
    ('x', '-x', 'y', '-y'). Every cell's partner across the slope (towards `down`) must also be in `cells`."""
    rot = {"-y": I3, "y": rz(180), "x": rz(90), "-x": rz(-90)}[down]
    across = 0 if down.endswith("x") else 1             # the slope's 2 studs run along this axis
    left = set(cells)
    for c in sorted(cells, key=lambda c: (c[across], c[1 - across])):
        if c not in left:
            continue
        step = [0, 0]; step[1 - across] = 1
        pair = {c, (c[0] + (across == 0), c[1] + (across == 1))}
        quad = pair | {(q[0] + step[0], q[1] + step[1]) for q in pair}
        block = quad if quad <= left else pair
        assert pair <= left, c
        xs = [q[0] for q in block]; ys = [q[1] for q in block]
        cx, cy = (min(xs) + max(xs) + 1) / 2, (min(ys) + max(ys) + 1) / 2
        d.add("15068" if len(block) == 4 else "11477", color, (cx * S, cy * S, z), rot)
        left -= block


def seat(d, z, pedestal):
    """Bucket seat (black) on a dark grey pedestal: hollow pan, cushion with a rounded front edge, rounded side
    bolsters, side wings at the shoulders, a tall back with rounded shoulders and a headrest."""
    pz = stack(d, ring(21, 36, 9, 29), 72, z, 3)
    foot = box(19, 38, 7, 29)
    fill(d, foot, PLATES, 0, pz + PLATE, "x")
    fill(d, foot, PLATES, 0, pz + 2 * PLATE, "y")
    pan = ring(19, 38, 7, 26) | box(19, 38, 26, 29)
    pan_top = stack(d, pan, 0, pz + 2 * PLATE, 5)
    pf = pan_top + PLATE
    fill(d, foot, PLATES, 0, pf, "x")                                   # pan floor, also ties the back on
    # cushion: rounded front edge, then a plate and tiles level with its top
    curved(d, box(21, 36, 7, 9), 0, pf, "-y")
    cush = box(21, 36, 9, 24)
    fill(d, cush, PLATES, 0, pf + PLATE, "y")
    fill(d, cush, TILES, 0, pf + 2 * PLATE, "x")
    # bolsters, wings and the back rise together for two courses (bonded), then the bolsters get rounded tops
    side_b = box(19, 21, 7, 22) | box(36, 38, 7, 22)
    back_b = box(21, 36, 24, 26)
    wings = box(19, 21, 22, 26) | box(36, 38, 22, 26)
    back = box(19, 38, 26, 29)
    zt = stack(d, side_b | back_b | wings | back, 0, pf, 2)
    curved(d, box(19, 21, 7, 22), 0, zt, "x")
    curved(d, box(36, 38, 7, 22), 0, zt, "-x")
    curved(d, back_b, 0, zt, "-y")
    zt = stack(d, wings | back, 0, zt, 6)
    for x in (19, 20, 36, 37):                                         # wing tops sweep down to the front
        d.add("61678", 0, ((x + 0.5) * S, 24 * S, zt + BRICK), I3)
    back_top = stack(d, back, 0, zt, 7)
    curved(d, box(19, 21, 26, 29), 0, back_top, "-x")                  # rounded shoulders
    curved(d, box(36, 38, 26, 29), 0, back_top, "x")
    fill(d, box(21, 23, 26, 29) | box(34, 36, 26, 29), TILES, 0, back_top + PLATE, "y")
    head = box(23, 34, 26, 29)
    ht = stack(d, head, 0, back_top, 3)
    curved(d, box(23, 25, 26, 29), 0, ht, "-x")
    curved(d, box(32, 34, 26, 29), 0, ht, "x")
    fill(d, box(25, 32, 26, 29), TILES, 0, ht + PLATE, "x")
    d.step("Bucket seat")


def place_tplates(m, color, holes, cells, z_top, strips=()):
    """Technic plates (2x4, 2x6, 2x8) on `cells` so that every point in `holes` is a plate hole: first the given
    strips (axis, line, from, to), then one plate per remaining hole. Returns the cells they cover."""
    used = set()
    todo = set(holes)
    for axis, fixed, a0, a1 in strips:
        tplate_strip(m, color, axis, fixed, a0, a1, z_top, used)
        todo -= {(k, fixed) if axis == "x" else (fixed, k) for k in range(a0 + 1, a1)}
    assert used <= cells, sorted(used - cells)[:6]
    for h in sorted(todo, key=lambda p: (p[1], p[0])):
        if h not in todo:
            continue
        best = None
        for L in (8, 6, 4):
            for along in ("x", "y"):
                for k in range(1, L):
                    if along == "x":
                        x0, y = h[0] - k, h[1]
                        block = {(x0 + a, y + b) for a in range(L) for b in (-1, 0)}
                        hs = {(x0 + a, y) for a in range(1, L)}
                    else:
                        x, y0 = h[0], h[1] - k
                        block = {(x + b, y0 + a) for a in range(L) for b in (-1, 0)}
                        hs = {(x, y0 + a) for a in range(1, L)}
                    if block <= cells and not block & used:
                        score = (len(hs & todo), L)
                        if best is None or score > best[0]:
                            best = (score, along, block, hs, (x0 + L / 2, y) if along == "x" else (x, y0 + L / 2), L)
        assert best, f"no Technic plate fits hole {h}"
        _, along, block, hs, c, L = best
        m.add(TPLATES[(2, L)], color, (c[0] * S, c[1] * S, z_top), I3 if along == "x" else rz(90))
        used |= block
        todo -= hs
    return used


def floor_deck(cp, cc, ct, V, holes, frame, outward):
    """Floor plate (the CAD's shape: hexagon, front tongue, back ears), with the seat and controls."""
    f = Model("xl-platform-floor", "Floor, seat and controls")
    hexp = [tuple(p) for p in V]
    tongue = [(-8, -16), (8, -16), (8, -31), (7, -32), (-7, -32), (-8, -31)]
    ear_r = [(18.6, -1.0), (23.5, 8.0), (23.5, 16.5), (20.5, 19.5), (11.5, 19.5), (10, 17)]
    ear_l = [(-x, y) for x, y in ear_r][::-1]
    back = [(-8, 16), (8, 16), (8, 18), (-8, 18)]
    cells = set()
    for i in range(-26, 26):
        for j in range(-34, 21):
            q = (i + 0.5, j + 0.5)
            if any(inside(q, P) for P in (hexp, tongue, ear_r, ear_l, back)):
                cells.add((i, j))
    # keep clear of the corner swivel blocks and the bottoms of the legs
    for k in range(6):
        e, n = outward(k)
        segs = [(V[k] - e, V[k])] + [(V[k] - 1.3 * e + n * o, V[k] + 0.3 * e + n * o) for o in (1, 2)]
        cells = {c for c in cells if all(seg_dist((c[0] + .5, c[1] + .5), a, b) >= 1.25 for a, b in segs)}
    # seat (19 studs wide, so it sits half a stud right of the middle), stick column, pedals, throttle
    SX, SY = -28, -14                       # the seat is drawn on its own old grid; this moves it onto the floor
    pedestal = {(i + SX, j + SY) for i, j in box(21, 36, 9, 29)}
    column = box(-2, 2, -27, -23)
    pedals = {(-4, -15), (-4, -14), (5, -15), (5, -14)}
    throttle = box(-14, -12, 0, 2)
    used = pedestal | column | pedals | throttle
    assert {(i + SX, j + SY) for i, j in box(19, 38, 7, 29)} <= cells
    assert used <= cells, sorted(used - cells)[:6]
    for _ in range(8):
        f.items = []
        strips = [("x", -HY, -8, 8), ("x", HY, -8, 8), ("y", 0, -30, -18)] + [("y", x, -16, 16) for x in (-8, 0, 8)]
        tp = place_tplates(f, cp, holes, cells, F0 + PLATE, strips)
        fill(f, cells - tp, PLATES, cp, F0 + PLATE, "x")
        fill(f, cells, PLATES, cp, F0 + 2 * PLATE, "y")
        fill(f, cells - used, TILES, 72, FLOOR_TOP, "x")
        fill(f, used, PLATES, 72, FLOOR_TOP, "x")
        t = Model("floor-test")
        t.place(frame)
        t.place(f)
        rep = _check.connections(t)
        loose = set()
        for x, y, z in rep["loose_positions"]:
            for dx in (-0.5, 0, 0.5):
                for dy in (-0.5, 0, 0.5):
                    c_ = (int(math.floor(x / S + dx)), int(math.floor(y / S + dy)))
                    if c_ in cells and c_ not in used:
                        loose.add(c_)
        if not loose and rep["pieces"] == 1:
            # also drop edge pieces that hang on a single stud (they would swivel)
            rr = _rig.analyse(t)
            for gr in rr["groups"]:
                for r in gr["blocks"]:
                    for i in rr["real"][r]:
                        x, y = rr["placed"][i][2][:2] / S
                        c_ = (int(math.floor(x)), int(math.floor(y)))
                        if c_ in cells and c_ not in used and c_ not in tp:
                            loose.add(c_)
            if not loose:
                break
        cells -= loose
    f.step("Floor")
    z = FLOOR_TOP
    s = Model("xl-seat", "Bucket seat")
    seat(s, 0, None)
    f.place(s, (SX * S, SY * S, z), I3)
    f.step("Bucket seat")
    zc = z
    for _ in range(12):
        zc += BRICK
        f.add("87081", 72, (0, -25 * S, zc), I3)
    f.add("60474", 72, (0, -25 * S, zc + PLATE), I3)
    f.add("3941", 0, (0, -25 * S, zc + PLATE + BRICK), I3)
    f.add("15535", 0, (0, -25 * S, zc + PLATE + BRICK + PLATE), I3)
    f.pin("3706", 0, (0, -25 * S, zc + PLATE + BRICK + 40), axis="z")
    f.add("3713", 0, (0, -25 * S, zc + PLATE + BRICK + 90), rx(90))
    for i in (-4, 5):
        f.add("3040b", 0, ((i + 0.5) * S, -14.5 * S, z + BRICK), rz(180))
    tt = stack(f, throttle, 72, z, 3)
    f.add("3941", 0, (-13 * S, 1 * S, tt + BRICK), I3)
    f.add("15535", 0, (-13 * S, 1 * S, tt + BRICK + PLATE), I3)
    f.pin("3705", 0, (-13 * S, 1 * S, tt + BRICK + 30), axis="z")
    f.add("3713", 25, (-13 * S, 1 * S, tt + BRICK + 70), rx(90))
    f.step("Stick, throttle and pedals")
    return f


# ===========================================================================
# ACTUATOR LEGS
TUBE_N = 20                        # 2x2 round bricks in the actuator tube


def place_leg(main, gb, gt, cb, ct):
    """One actuator between the base swivel axle point gb and the platform swivel pin point gt."""
    D = gt - gb
    L = float(np.linalg.norm(D))
    u = D / L
    h = np.cross([0, 0, 1.0], D); h /= np.linalg.norm(h)
    mid = (gb + gt) / 2
    if (np.cross([0, 0, 1.0], h)[:2] @ mid[:2]) > 0:        # keep the swivel lobes on the outside
        h = -h
    w = np.cross(u, h)
    sg = 1.0 if w[2] >= 0 else -1.0                  # turn the leg's end blocks so they sit above the swivels
    sw = sg * w
    zh = np.cross([0, 0, 1.0], h)
    # base swivel (cross block on a vertical axle in the gusset plate)
    PA = gb - 20 * zh
    main.add("6536", 72, gb, axes("x", (0, 0, 1), "y", h))
    main.pin("4519", 71, gb + np.array([0, 0, 2]), axis="z")           # 3L axle: gusset plate, spacer, swivel block
    main.pin("2780", 0, PA + 10 * h, axis=h)
    OB = PA + 20 * h + 20 * sw
    OT = OB + L * u
    main.add("6536", 72, OB, axes("x", u, "y", sg * h))
    main.add("6536", 72, OT, axes("x", u, "y", sg * h))
    # top: swivel block hanging on the mount's pin, axle-pin into the leg's top block
    PT = OT - 20 * sw
    OC = PT - 20 * h
    main.add("6536", 72, OC, axes("x", h, "y", (0, 0, 1)))
    main.pin("43093", 1, OC + 10 * h, axis=h)
    # belt plate, tube, gland and motor (frame: up = u, across = w and h)
    v = sw                                                   # the motor sits on the upper side of the tube
    Rp = axes("z", u, "x", v)                                # plate: studs towards +u, long side along v
    zp = 58                                                  # belt plate a little way up the rod, clear of the gusset
    main.add("3709b", 72, OB + u * zp + v * 20, Rp)
    z = zp
    for i in range(TUBE_N):
        z += BRICK
        main.add("3941", cb, OB + u * z, Rp)
    main.add("4032a", 71, OB + u * (z + PLATE), Rp)
    tube_top = z + PLATE
    zm = zp
    for i in range(3):
        zm += BRICK
        main.add("3003", 0, OB + u * zm + v * 40, Rp)
    main.add("14769", ct, OB + u * (zm + PLATE) + v * 40, Rp)
    # the rod: a long axle and one or two more, joined by axle joiners above the tube, from the bottom block
    # into the top block
    AX = (("3708", 240), ("23948", 220), ("3737", 200), ("60485", 180), ("3707", 160), ("44294", 140),
          ("3706", 120), ("32073", 100), ("3705", 80))
    best = None
    for first in (("50450", 640), ("50451", 320)):
        for more in [(x,) for x in AX + (("50451", 320),)] + [(x, y) for x in AX for y in AX if x[1] >= y[1]]:
            rod = (first,) + more
            for s0 in range(-8, -1):
                end = s0 + sum(l for _, l in rod)
                joins = [s0 + sum(l for _, l in rod[:k]) for k in range(1, len(rod))]
                # right through the top block (sticking out up to a stud), joiners clear of the tube and the block
                if L + 11 <= end <= L + 30 and all(j - 20 > tube_top + 4 and j + 20 < L - 12 for j in joins) and \
                        all(b_ - a_ >= 60 for a_, b_ in zip(joins, joins[1:])):
                    cand = (len(rod), end - L, rod, s0)
                    best = cand if best is None or cand < best else best
    assert best, f"no axles fit a leg of {L:.0f} LDU"
    _, _, rod, s0 = best
    z = s0
    for k, (pid, l) in enumerate(rod):
        if k:
            main.add("6538a", 0, OB + u * z, axes("y", u, "z", v))
        main.pin(pid, 71, OB + u * (z + l / 2), axis=u)
        z += l
    return L


def build(p):
    cb, cp, cc, ct = p["base_colour"], p["platform_colour"], p["cowl_colour"], p["trim_colour"]
    main = Model("smartmotion-6dof-xl", META["title"])
    corners = [corner_module(v, cb, ct, cc) for v in range(3)]
    for k in range(3):
        main.place(corners[k], (0, 0, 0), R(120 * k))
    main.step("The three base corners")
    hub = Model("xl-base-hub", "Centre hub")
    hub.pin("3706", 0, (0, 0, (TONGUE_Z[0] + TONGUE_Z[2] + 2 * PLATE) / 2), axis="z")   # 6L axle through all three
    main.place(hub)
    A0 = np.array([PX, QY], float)
    B0 = (R(120) @ np.array([-PX, QY, 0.0]))[:2]
    Lb = float(np.linalg.norm(B0 - A0))
    ux = (B0 - A0) / Lb
    length = round(Lb)
    half = length // 2
    pivots_x = (half - 26, length - half + 26)        # the real base pivots are 637 mm either side of the middle
    ls = long_side(cb, ct, length, pivots_x)
    ang = math.degrees(math.atan2(ux[1], ux[0]))
    shift = ux * (Lb - length) / 2                    # share the closing gap between both corner nodes
    base_piv = []
    for k in range(3):
        Rk = R(120 * k)
        pos = Rk @ np.array([(A0[0] + shift[0]) * S, (A0[1] + shift[1]) * S, 0.0])
        main.place(ls, pos, Rk @ rz(ang))
        for q in (A0, B0):
            w_ = Rk @ np.array([q[0] * S, q[1] * S, 0.0])
            main.pin("2780", 0, (w_[0], w_[1], 20), axis="z")
        for px in pivots_x:
            w_ = Rk @ np.array([(A0[0] + shift[0] + ux[0] * px) * S, (A0[1] + shift[1] + ux[1] * px) * S, 0.0])
            base_piv.append(np.array([w_[0], w_[1], D_TOP + 4 * BRICK + 2 * PLATE + 10]))
    main.step("Long sides and corner nodes")
    plat, ppiv = platform(cp, cc, ct)
    # the platform sits level at the real rig's height: platform pivots 1,143 mm above the floor
    z_plat = 1143 * MM - ppiv[0][0][2]
    main.place(plat, (0, 0, z_plat), I3)
    main.step("Platform")
    # each long side's pair of base pivots goes to the tower above it, left to left and right to right
    legs = []
    for k in range(3):
        bp = base_piv[2 * k: 2 * k + 2]
        mid = (bp[0] + bp[1])[:2] / 2
        tw = min(ppiv, key=lambda ps: -((ps[0] + ps[1])[:2] @ mid))
        tang = np.array([-mid[1], mid[0]])
        bp = sorted(bp, key=lambda p: p[:2] @ tang)
        tp = sorted(tw, key=lambda p: p[:2] @ tang)
        legs += [(b, t + np.array([0, 0, z_plat])) for b, t in zip(bp, tp)]
    lens = [place_leg(main, b, t, cb, ct) for b, t in legs]
    main.step("Six actuators")
    build.info = {"closure_ldu": round((Lb - length) * S, 3), "platform_z": round(z_plat, 1),
                  "legs_ldu": [round(x, 1) for x in lens]}
    return main
