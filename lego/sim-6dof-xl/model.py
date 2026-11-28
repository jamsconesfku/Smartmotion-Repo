"""SmartMotion 6-DOF motion simulator, large LEGO model (about 1:3, three times the size of LG-001).

Copied from Sam's CAD model "SIM DEMO 2026" (DOC-10). Built with scripts/lego/kit.py; every part is checked
stud by stud and pin by pin by scripts/lego/check.py.

Kit frame: x right, y back (the rider faces -y), z up, LDU (1 stud = 20). Inside each module studs sit on
half-stud coordinates, so whole-number points are the corners between four studs (where Technic plate holes are).
"""
import math
import numpy as np

from lego.kit import Model, rz, rx, ry, axes, I3, C, STUD, PLATE, BRICK
from lego import ldraw, check as _check

S = STUD
MM = 20 / 24.0            # LDU per real millimetre at 1:3 (1 stud = 24 mm)

META = {
    "title": "SmartMotion 6-DOF simulator, large model",
    "category": "SmartMotion rigs",
    "section": "sim",
    "summary": "A big, detailed model of our motion rig at about 1:3: box-section steel base with bolted corner nodes, "
               "the full-height centre box, gussets under every actuator, six round actuators with servo motors and "
               "belt plates, and the platform with tapered towers, front hoop, bucket seat, storage box and controls.",
    "purpose": "A centrepiece for the stand at events and the office, and the detailed sister of the small model (LG-001).",
    "scale": "About 1:3 (1 stud = 24 mm on the real rig)",
    "source": "docs/source/lego/SIM_DEMO_2026.zip (DOC-10)",
    "steps": [
        "Scaled Sam's CAD model to 1:3. The base ducts (120 mm box section) become 4-stud ducts 4 bricks high, "
        "built from Technic plates with holes at the bottom (so the corners can be pinned) and bricks above, with "
        "smooth tiled tops.",
        "The base is three identical corner modules turned 120° apart, joined to three long sides at round corner "
        "nodes. Each node is a single pin through both parts, placed where the two grids meet to within 0.3 LDU "
        "(about 0.1 mm), plus a centre hub where the three spokes meet inside the centre box.",
        "The centre box is built from the three corner modules: each one carries one long wall across the hub and one "
        "short wall above its spoke, so the six walls make the real hexagon.",
        "Each actuator is a round tube of 2x2 round bricks threaded on a long axle, a black servo motor block and a "
        "belt plate at the bottom, and a bare steel rod to a swivel block at the top. The rod slides through the "
        "swivel, so every leg is exactly the length it needs to be.",
        "The platform is a triangle of three floor sides joined by one stud at each corner (so it comes out exactly "
        "60°), with the floor on four Technic-brick joists, tapered tower walls with 45° slopes, the actuator mounts, the "
        "front hoop on 53° bent liftarms, the storage box and the controls.",
        "The bucket seat stands on a dark grey pedestal and is shaped with curved slopes: a rounded front edge on the "
        "cushion, rounded side bolsters, shoulder wings that sweep down to the front, rounded shoulders and headrest.",
        "Review (v2): bare studs on the floor sides, inside the centre box, on the gussets and on the stick and "
        "throttle tops were covered with tiles, and the tower plates at the actuator mounts now reach the slope.",
        "Every brick was checked to sit squarely on studs, every pin and axle to go into real holes, and the whole "
        "model to hold together as one piece.",
    ],
    "learning": [
        "At this size the 120° joins are easiest as one pin through stacked plates at the corner, hidden under a "
        "round node (a 4x4 round brick turns to any angle).",
        "A rod sliding through a cross block gives any leg length, so the platform can sit at the real height "
        "instead of whatever length a beam happens to be.",
        "Bond every layer: plates or bricks in one layer should cross the joints of the layer below, or the model "
        "comes apart in rows.",
        "Curved slopes (2x1 11477, 2x2 15068, 4x1 61678) are high at one end and curve down to the other; they give "
        "a seat or a cowling its rounded edges without any special parts.",
    ],
    "assumptions": [
        "Colours are a guess: the CAD model has no paint colours.",
        "Big model: about 75 cm across and 55 cm tall, around 3,350 pieces. It has not been built yet; run Studio's "
        "stability check before making instructions.",
        "The actuators are fixed at the real rig's resting height (the rods slide through their top swivels, so "
        "the platform could be set at other heights by hand).",
        "The seat, stick, throttle and pedals are not in the CAD model; they are added from the rig specification.",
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
PX, QY = 14, -41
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
# PLATFORM (its own frame: origin at the middle of the floor triangle, z = 0 under the floor sides)
SIDE = 57                          # studs between the corner pivots of the floor triangle
R_C = SIDE * S / math.sqrt(3)
Z_MEM = 32                         # top of the floor sides (Technic bricks 24 + plates 8)
Z_FLOOR = Z_MEM + 2 * PLATE        # top of the floor tiles
TOWER_C = 13                       # tower height in brick courses
PLATEAU = 6                        # studs of full-height wall next to each corner
MOUNT_C = 10                       # the actuator mount plate sits on top of this course
MOUNT_X = 3                        # first stud of the mount plate, counted from the corner


def pcorner(k):
    a = math.radians(90 + 120 * k)
    return np.array([R_C * math.cos(a), R_C * math.sin(a), 0.0])


def pframe(k):
    """Floor side k runs from corner k to corner k+1. Its grid: stud centres at whole x (corner pivot at x = 0 on
    the inner row), rows at y = -0.5 (outer) and +0.5 (inner, pointing into the triangle)."""
    c0, c1 = pcorner(k), pcorner((k + 1) % 3)
    e = (c1 - c0) / np.linalg.norm(c1 - c0)
    n = np.cross([0, 0, 1.0], e)
    origin = c0 - n * 0.5 * S                 # so the pivot stud (x = 0, y = +0.5) sits exactly on the corner
    return origin, np.column_stack([e, n, [0, 0, 1.0]])


def row_fill(m, kinds, color, x0, x1, y, z_top, stagger=0):
    """1-wide row of pieces covering studs x0..x1 (whole-number centres) on row y."""
    sizes = sorted([k[1] for k in kinds if k[0] == 1], reverse=True)
    x = x0
    first = True
    while x <= x1:
        n = x1 - x + 1
        L = next(L for L in sizes if L <= n)
        if first and stagger and stagger < n:
            L = next(L_ for L_ in sizes if L_ <= stagger)
        first = False
        m.add(kinds[(1, L)], color, ((x + (L - 1) / 2) * S, y * S, z_top), I3)
        x += L


def twin_fill(m, kinds, color, x0, x1, z_top):
    """2-wide pieces covering studs x0..x1 on both rows of a floor side."""
    sizes = sorted([k[1] for k in kinds if k[0] == 2], reverse=True)
    x = x0
    while x <= x1:
        n = x1 - x + 1
        if n == 1:
            m.add(kinds[(1, 2)], color, (x * S, 0, z_top), rz(90))
            break
        L = next(L for L in sizes if L <= n and n - L != 1)
        m.add(kinds[(2, L)], color, ((x + (L - 1) / 2) * S, 0, z_top), I3)
        x += L


TBRICKS = {(1, 16): "3703", (1, 14): "32018", (1, 12): "3895", (1, 10): "2730", (1, 8): "3702", (1, 6): "3894",
           (1, 4): "3701", (1, 2): "3700", (1, 1): "6541"}


def floor_side(cp, cc, ct, front=False):
    m = Model("xl-platform-side-front" if front else "xl-platform-side",
              "Platform front side" if front else "Platform side (one of two)")
    # Technic bricks on both rows; the inner row reaches the far corner pivot, the outer row stops 2 short
    row_fill(m, TBRICKS, cp, 2, SIDE, 0.5, BRICK)
    row_fill(m, TBRICKS, cp, 2, SIDE - 2, -0.5, BRICK, stagger=6)
    # top layer: the inner row starts on the pivot stud of the previous side (x = 0); from x = 4 on, 2-wide plates
    # (and 2-wide tiles where the floor rests) tie both rows together; both rows stop 2 short of the far corner
    m.add("3710", cp, (1.5 * S, 0.5 * S, Z_MEM), I3)
    m.add("3023b", cp, (2.5 * S, -0.5 * S, Z_MEM), I3)
    if front:
        twin_fill(m, PLATES, cp, 4, SIDE - 2, Z_MEM)
    else:
        mid0, mid1 = PLATEAU + TOWER_C + 2, SIDE - PLATEAU - TOWER_C - 3
        twin_fill(m, PLATES, cp, 4, mid0 - 1, Z_MEM)
        twin_fill(m, TILES, cp, mid0, mid1, Z_MEM)
        twin_fill(m, PLATES, cp, mid1 + 1, SIDE - 2, Z_MEM)
    m.step("Floor side")
    # corner post on the pivot stud
    z = Z_MEM
    for c in range(TOWER_C):
        z += BRICK
        m.add("3062b", cc, (0, 0.5 * S, z), I3)
    m.add("98138", cp, (0, 0.5 * S, z + PLATE), I3)
    # tower walls on the outer row at both ends: a plateau, then a 45° staircase of slopes down to the floor
    for end in (0, 1):
        sgn = 1 if end == 0 else -1
        x_of = (lambda d: d) if end == 0 else (lambda d: SIDE - d)
        z = Z_MEM
        for c in range(1, TOWER_C + 1):
            dmax = PLATEAU + (TOWER_C - c)                 # last stud of this course, counted from the corner
            d0 = 2
            bricks_to = dmax - 2 if c < TOWER_C else dmax
            lo, hi = sorted((x_of(d0), x_of(bricks_to)))
            technic = front and c == TOWER_C
            if c == MOUNT_C + 1:
                z += PLATE                                  # the mount plate layer
            z += BRICK
            row_fill(m, TBRICKS if technic else BRICKS, cc, lo, hi, -0.5, z, stagger=3 if c % 2 and not technic else 0)
            if c < TOWER_C:
                hx = x_of(dmax - 1)                          # high (stud) end of the slope
                m.add("3040b", cc, (hx * S, -0.5 * S, z), rz(90) if end == 0 else rz(-90))
            if c == MOUNT_C:
                # actuator mount: Technic plate 2x4 across the wall, sticking out 3 studs, tile on top, and a plate
                # with a pin underneath; the actuator's swivel block turns on that pin
                mx = x_of(MOUNT_X) + (0.5 if end == 0 else -0.5)
                m.add("3709b", cp, (mx * S, -2 * S, z + PLATE), rz(90))
                m.add("26603", cp, (mx * S, -2.5 * S, z + 2 * PLATE), rz(90))
                m.add("2476a", cp, (mx * S, -3 * S, z), I3)
                # the rest of the wall at the mount layer: plates
                xs = [x_of(d) for d in range(2, dmax) if d not in (MOUNT_X, MOUNT_X + 1)]   # up to the slope's stud
                for xx in xs:
                    m.add("3024", cc, (xx * S, -0.5 * S, z + PLATE), I3)
        # plateau top
        lo, hi = sorted((x_of(2), x_of(PLATEAU)))
        row_fill(m, TILES, cp, lo, hi, -0.5, z + PLATE)
    m.step("Tower walls and actuator mounts")
    # tiles on the bare studs of the side's top (on the front side only beside the towers: the floor covers the rest)
    reach = 2 + PLATEAU + TOWER_C
    cap(m, cp, lambda pid, q: abs(q[2] - Z_MEM) < 1 and 1.5 * S < q[0] < (SIDE - 1.5) * S and (
        not front or (q[1] < 0 and (q[0] < reach * S or q[0] > (SIDE - reach) * S))))
    m.step("Tiles on the floor side")
    if front:
        hoop(m, cp, ct)
    return m


def hoop(m, cp, ct):
    """Front hoop ("J" beams): bent 53° liftarms on the front tower tops, 15L beams up the slope, a top bar."""
    zt = Z_MEM + PLATE + TOWER_C * BRICK                    # top of the Technic bricks on the plateau
    zh = zt - 10                                            # their hole height
    yo = -1.5 * S                                           # outside face of the wall
    tops = []
    for end in (0, 1):
        sx = 1 if end == 0 else -1
        x0 = (2.5 if end == 0 else SIDE - 2.5) * S          # axle-hole end of the bent liftarm
        m.add("32348", cp, (x0, yo, zh), axes("y", (sx, 0, 0), "z", (0, sx, 0)))
        for i in (1, 2):
            m.pin("2780", 0, (x0 + sx * i * S, -S, zh), axis="y")            # into the wall's Technic bricks
        bend = np.array([x0 + sx * 3 * S, yo, zh])
        d = np.array([sx * 0.6, 0, 0.8])
        m.beam(15, cp, bend + d * S + np.array([0, -S, 0]), d, "y")
        for i in (1, 2):
            m.pin("2780", 0, bend + d * i * S + np.array([0, -S / 2, 0]), axis="y")
        tops.append(bend + d * 15 * S + np.array([0, -S, 0]))
    gap = int(round((tops[1][0] - tops[0][0]) / S))
    zb = tops[0][2]
    y1, y2 = yo, yo + S                                 # two layers behind the slope beams
    xl = tops[0][0]
    m.beam(15, cp, (xl, y1, zb), (1, 0, 0), "y")                      # holes 0..14
    m.beam(gap - 15, cp, (xl + 16 * S, y1, zb), (1, 0, 0), "y")        # holes 16..gap
    m.beam(15, cp, (xl + 7 * S, y2, zb), (1, 0, 0), "y")              # holes 7..21, ties the two together
    for i in (7, 8, 20, 21):
        m.pin("2780", 0, (xl + i * S, (y1 + y2) / 2, zb), axis="y")
    for x in (xl, xl + gap * S):
        m.pin("2780", 0, (x, (y1 + yo - S) / 2, zb), axis="y")          # to the slope beams' top holes
    m.step("Front hoop")
    return gap


def _sq(c, ang, half):
    co, si = math.cos(ang), math.sin(ang)
    return [np.array([c[0] + co * dx - si * dy, c[1] + si * dx + co * dy]) for dx, dy in
            ((-half, -half), (half, -half), (half, half), (-half, half))]


def _hit(p, q):
    for poly in (p, q):
        for i in range(4):
            e = poly[(i + 1) % 4] - poly[i]
            n = np.array([-e[1], e[0]])
            a = [n @ v for v in p]; b = [n @ v for v in q]
            if max(a) <= min(b) + 1e-6 or max(b) <= min(a) + 1e-6:
                return False
    return True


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


def deck(cp, cc, ct):
    """Floor plates and tiles on the front side's grid (cell (i, j) = front-side stud x = i, row y = j + 0.5),
    with the seat, storage box, stick column, throttle and pedals. Returns the model, placed by the caller."""
    o1, R1 = pframe(1)
    d = Model("xl-platform-deck", "Floor, seat and controls")
    # side cells of the other two floor sides, as squares in the front side's frame (tile cells may carry the floor)
    blocked, carry = [], []
    for k in (0, 2):
        o, Rk = pframe(k)
        ang = math.atan2(Rk[1, 0], Rk[0, 0])
        mid0, mid1 = PLATEAU + TOWER_C + 2, SIDE - PLATEAU - TOWER_C - 3
        for x in range(0, SIDE + 1):
            for y in (-0.5, 0.5):
                c = o + Rk @ np.array([x * S, y * S, 0])
                c = R1.T @ (c - o1)
                sq = _sq(c[:2] / S, ang, 0.5)
                (carry if (y == 0.5 and mid0 <= x <= mid1) else blocked).append(sq)
    cells, inside_cells = set(), set()
    for i in range(-2, SIDE + 3):
        for j in range(-1, 52):
            sq = _sq((i, j + 0.5), 0.0, 0.48)
            if any(_hit(sq, b) for b in blocked):
                continue
            # inside the triangle (or on a tile cell of a side)
            c = o1 + R1 @ np.array([i * S, (j + 0.5) * S, 0])
            inside = all((c[:2] - pframe(k)[0][:2]) @ pframe(k)[1][:2, 1] >= 0.5 * S for k in (0, 2))
            if inside and not any(_hit(sq, b) for b in carry):
                inside_cells.add((i, j))
            if inside or any(_hit(sq, b) for b in carry):
                cells.add((i, j))
    cells = {(i, j) for (i, j) in cells if 0 <= i <= SIDE}
    # keep off the front side's own tower walls (outer row) and corner posts
    wall_reach = 2 + PLATEAU + TOWER_C
    cells -= {(i, -1) for i in range(0, wall_reach)} | {(i, -1) for i in range(SIDE - wall_reach + 1, SIDE + 1)}
    cells -= {(0, 0), (1, 0), (0, -1), (SIDE, 0), (SIDE, -1), (SIDE - 1, 0)}
    tongue = box(21, 37, -13, -1)
    cells |= tongue
    seat_pan = box(19, 38, 7, 26)
    seat_back = box(19, 38, 26, 29)
    sbox = box(23, 34, 30, 34)
    column = box(27, 31, -8, -4)
    pedals = {(24, -11), (24, -10), (33, -11), (33, -10)}
    throttle = box(14, 16, 14, 16)
    pedestal = box(21, 36, 9, 29)          # the seat stands on a pedestal 2 studs in from its edges
    assert seat_pan | seat_back | sbox <= cells
    used = pedestal | sbox | column | pedals | throttle
    assert used <= cells, sorted(used - cells)[:6]
    front = floor_side(cp, cc, ct, front=True)
    from lego import check as _check
    for _ in range(8):
        d.items = []
        fill(d, cells, PLATES, cp, Z_MEM + PLATE, "y")
        fill(d, cells - used, TILES, 71, Z_FLOOR, "x")
        fill(d, used, PLATES, 71, Z_FLOOR, "x")
        t = Model("deck-test")
        t.place(front, (0, 0, 0), I3)
        t.place(d, (-0.5 * S, 0, 0), I3)
        rep = _check.connections(t)
        loose = set()
        for x, y, z in rep["loose_positions"]:
            for dx in (-0.5, 0, 0.5):
                for dy in (-0.5, 0, 0.5):
                    c_ = (int(math.floor((x + 0.5 * S) / S + dx)), int(math.floor(y / S + dy)))
                    if c_ in cells and c_ not in used:
                        loose.add(c_)
        if not loose and rep["pieces"] == 1:
            break
        cells -= loose
    d.step("Floor plates and tiles")
    # joists under the floor (the real floor has fore-and-aft beams): Technic bricks along y under the floor plates,
    # from the front side back to 2 studs short of the side members
    def reach(i):
        j = 1
        while all((i + di, j) in inside_cells and (i + di, j) in cells for di in (-2, -1, 0, 1, 2)):
            j += 1
        return j
    sizes = sorted([k[1] for k in TBRICKS], reverse=True)
    for pair in ((14, SIDE - 14), (28, SIDE - 28)):          # mirror pairs (cell i mirrors SIDE - i)
        n = min(reach(i) for i in pair) - 1
        n -= n % 2                                             # even lengths: no 1x1 ends
        for i in pair:
            y = 1
            while y < n + 1:
                L = next(L for L in sizes if L <= n + 1 - y)
                d.add(TBRICKS[(1, L)], cp, ((i + 0.5) * S, (y + L / 2) * S, Z_MEM), rz(90))
                y += L
    d.step("Floor joists")
    z = Z_FLOOR
    seat(d, z, pedestal)
    # storage box behind the seat (navy, grey lid)
    bt = stack(d, ring(23, 34, 30, 34, 1), cc, z, 14)
    fill(d, sbox, PLATES, cp, bt + PLATE, "x")
    fill(d, sbox, TILES, cp, bt + 2 * PLATE, "y")
    d.step("Storage box")
    # stick column on the floor tongue: 4x4 round bricks, a round cap and the stick
    zc = z
    for _ in range(12):
        zc += BRICK
        d.add("87081", 72, (29 * S, -6 * S, zc), I3)
    d.add("60474", 72, (29 * S, -6 * S, zc + PLATE), I3)
    d.add("3941", 0, (29 * S, -6 * S, zc + PLATE + BRICK), I3)
    d.add("15535", 0, (29 * S, -6 * S, zc + PLATE + BRICK + PLATE), I3)
    d.pin("3706", 0, (29 * S, -6 * S, zc + PLATE + BRICK + 40), axis="z")
    d.add("3713", 0, (29 * S, -6 * S, zc + PLATE + BRICK + 90), rx(90))
    # pedals and throttle
    for i in (24, 33):
        d.add("3040b", 0, ((i + 0.5) * S, -10.5 * S, z + BRICK), rz(180))
    tt = stack(d, throttle, 72, z, 3)
    d.add("3941", 0, (15 * S, 15 * S, tt + BRICK), I3)
    d.add("15535", 0, (15 * S, 15 * S, tt + BRICK + PLATE), I3)
    d.pin("3705", 0, (15 * S, 15 * S, tt + BRICK + 30), axis="z")
    d.add("3713", 25, (15 * S, 15 * S, tt + BRICK + 70), rx(90))
    d.step("Stick, throttle and pedals")
    return d


def platform(cp, cc, ct):
    m = Model("xl-platform", "Motion platform")
    side = floor_side(cp, cc, ct)
    front = floor_side(cp, cc, ct, front=True)
    for k in range(3):
        o, Rk = pframe(k)
        m.place(front if k == 1 else side, o, Rk)
    m.step("Floor triangle and towers")
    o1, R1 = pframe(1)
    m.place(deck(cp, cc, ct), o1 + R1 @ np.array([-0.5 * S, 0, 0]), R1)
    m.step("Floor, seat and controls")
    pivots = []
    for k in range(3):
        o, Rk = pframe(k)
        p_start = o + Rk @ np.array([(MOUNT_X + 0.5) * S, -3 * S, 0])
        o2, R2 = pframe((k - 1) % 3)
        p_end = o2 + R2 @ np.array([(SIDE - MOUNT_X - 0.5) * S, -3 * S, 0])
        zp = Z_MEM + MOUNT_C * BRICK - PLATE - 10                 # middle of the swivel block hanging on the pin
        pivots.append((np.r_[p_start[:2], zp], np.r_[p_end[:2], zp]))
    return m, pivots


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
    # the rod: two axles joined by an axle joiner above the tube, running from the bottom block into the top block
    best = None
    for a1, l1 in (("50450", 640), ("50451", 320)):
        for a2, l2 in (("3708", 240), ("3737", 200), ("3707", 160), ("3706", 120), ("50451", 320)):
            for s0 in range(-8, -1):
                end = s0 + l1 + l2
                j = s0 + l1                              # joiner centre
                # the rod runs right through the top block (sticking out up to a stud) and clear of the tube
                if L + 11 <= end <= L + 30 and j - 20 > tube_top + 4 and j + 20 < L - 12:
                    cand = (end - L, a1, l1, a2, l2, s0)
                    best = cand if best is None or cand < best else best
    assert best, f"no axle pair fits a leg of {L:.0f} LDU"
    _, a1, l1, a2, l2, s0 = best
    main.pin(a1, 71, OB + u * (s0 + l1 / 2), axis=u)
    main.add("6538a", 0, OB + u * (s0 + l1), axes("y", u, "z", v))
    main.pin(a2, 71, OB + u * (s0 + l1 + l2 / 2), axis=u)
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
    pivots_x = (5, length - 5)
    ls = long_side(cb, ct, length, pivots_x)
    ang = math.degrees(math.atan2(ux[1], ux[0]))
    base_piv = []
    for k in range(3):
        Rk = R(120 * k)
        pos = Rk @ np.array([A0[0] * S, A0[1] * S, 0.0])
        main.place(ls, pos, Rk @ rz(ang))
        end = Rk @ np.array([B0[0] * S, B0[1] * S, 0.0])
        for q in (pos, end):
            main.pin("2780", 0, (q[0], q[1], 20), axis="z")
        for px in pivots_x:
            w_ = Rk @ np.array([(A0[0] + ux[0] * px) * S, (A0[1] + ux[1] * px) * S, 0.0])
            base_piv.append(np.array([w_[0], w_[1], D_TOP + 4 * BRICK + 2 * PLATE + 10]))
    main.step("Long sides and corner nodes")
    plat, ppiv = platform(cp, cc, ct)
    # the platform sits level at the real rig's height: platform pivots 1,143 mm above the floor
    z_plat = 1143 * MM - ppiv[0][0][2]
    main.place(plat, (0, 0, z_plat), I3)
    main.step("Platform")
    # pair base pivots with platform pivots: long side k (angle 330 + 120k) holds the pair for the tower above it
    legs = []
    for k in range(3):
        b_right, b_left = base_piv[2 * k], base_piv[2 * k + 1]
        tj = (k + 2) % 3
        t_left, t_right = ppiv[tj]
        legs += [(b_right, t_right + np.array([0, 0, z_plat])), (b_left, t_left + np.array([0, 0, z_plat]))]
    lens = [place_leg(main, b, t, cb, ct) for b, t in legs]
    main.step("Six actuators")
    build.info = {"closure_ldu": round((Lb - length) * S, 3), "platform_z": round(z_plat, 1),
                  "legs_ldu": [round(x, 1) for x in lens]}
    return main
