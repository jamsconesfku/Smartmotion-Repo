"""RMS Titanic (1912) as a big, cheap display model: ordinary bricks, plates and tiles.

Build it with:  python3 scripts/build_lego.py titanic --check   (checks only)
                python3 scripts/build_lego.py titanic           (makes the next version)

How it is made: the ship is described as cells (one stud square, one plate high) from the
real ship's measurements, then scripts/lego/voxel.py fills the cells with the cheapest
common parts, with staggered joints. The hull has 2-stud walls, a double floor of big plates,
cross walls (bulkheads), cabins for minifigures under a boat deck that lifts off in three
sections, and smooth tiles on top. Windows are 1 x 1 and 1 x 2 black bricks in the white walls.
The funnels lean back on friction pins through Technic 1 x 1 bricks.

Built with x along the ship (bow at +x), y across, z up, in LDU; turned at the end so the bow faces -y.
"""
import numpy as np
from lego.kit import Model, I3, STUD, PLATE, rx, ry, rz
from lego import voxel

META = {
    "title": "RMS Titanic, 1:200",
    "category": "Ships",
    "section": "other",
    "summary": "The Titanic as a 1.35 m long display model built from plain bricks, plates and tiles: red and black "
               "hull, white decks with rows of windows, four yellow funnels leaning back, two masts, 16 lifeboats, "
               "and three cabins for minifigures under a boat deck that lifts off.",
    "purpose": "A big showpiece for home or the office that stays cheap: mostly 1 x N bricks, large plates and "
               "smooth tiles in common colours, with a hollow hull that has room for a few minifigures.",
    "scale": "1:200 (1 stud = 1.6 m): 269 m long ship → 168 studs (1.35 m). The cabins are minifigure size.",
    "source": "Published measurements of RMS Titanic (length 269 m, beam 28.2 m, draught 10.5 m, funnel tops "
              "53 m above the keel) and side and plan drawings of the ship. Deck positions are approximate.",
    "steps": [
        "Wrote the ship as cells (1 stud x 1 plate) from the real measurements: hull shape narrowing to the bow "
        "and the rounded stern, finer lines and a cut-up stern below the waterline, a rounded bilge.",
        "Hull walls are two studs thick all the way round, every brick course starts at the same height, and the "
        "packing program staggers the joints like a brick wall: each brick sits across the joint below it.",
        "Floor of two layers of large plates, crossed; decks two plates thick; cross walls (bulkheads) under the "
        "cabin floor and under every step in the deck line.",
        "Three cabins for minifigures in the middle of the ship (90 studs long, 14 wide, 16 plates from floor to "
        "ceiling, a minifigure is 12): a three-plate floor with bare studs to stand figures on, doorways between "
        "the cabins, windows in the walls.",
        "The boat deck lifts off in three sections, each with its deckhouse, lifeboats and funnels: the sections "
        "only sit on the studs of the walls below, so they pull off to get at the cabins.",
        "Raised forecastle at the bow, well decks with black bulwarks, B and A decks in white with window rows, "
        "full-width bridge, poop deck at the stern; smooth tiles on every outside top surface.",
        "Four yellow funnels (one sub-model) lean back 5 degrees: each has a Technic 1 x 1 brick with a hole low "
        "in each side, pinned with friction pins to a small mount block on the deckhouse roof.",
        "Two masts on Technic axles and 16 lifeboats.",
    ],
    "learning": [
        "A shape written as cells and packed by a program gives a big, strong, cheap model quickly.",
        "Fix the heights where brick courses start: if courses drift apart the program fills the gaps with 1 x 1 "
        "bricks and plates and the walls get weak. With fixed courses and a penalty for a joint over a joint, "
        "the hull walls came out with about 7% straight joints (the rest are window rows, which are 1 x 1 by design).",
        "Only the joints at the ends of a brick matter for staggering: the seam between the two rows of a "
        "two-stud wall is not a weak spot and must not be counted.",
        "Decks and floors must be plates that reach over the tops of the walls; plates side by side don't hold "
        "each other.",
        "A lift-off section works when no part crosses its edge: give its cells their own group so the packer "
        "never joins them to the rest, and stand its edges on walls.",
        "Price matters more than piece count: in Studio's prices (v2) an 8 x 16 plate cost $2-2.70, a rare red "
        "4 x 10 $26, while 2 x 4 bricks and medium plates are pennies. Keep a list of cheap sizes and colours and "
        "let the packer use only those (voxel.pack allow=...).",
        "To tilt something, don't sit it on studs at an angle: pin it through Technic bricks with a gap below "
        "it, so it can turn on the pins (5 degrees needs about one plate of clearance at the corners).",
    ],
    "assumptions": [
        "It is 1.35 m long and about 3,450 pieces: it needs a shelf or table at least 140 cm long. Lift it by the "
        "hull with two hands, never by the boat deck (it lifts off) or the funnels.",
        "Parts are limited to cheap, common sizes and colours (see CHEAP in model.py) after Studio priced v2 at "
        "$736: no 8 x 16, 6 x 16 or 4 x 10 plates, no black 1 x 8 bricks, windows in pairs. The new total is not "
        "checked yet: open v3 in Studio (Model > Model Info) and send the top of the price list.",
        "Want it cheaper? A waterline version (no red part below the waterline) saves about 900 pieces. Ask for it.",
        "The funnels lean back on friction pins: check they hold at 5 degrees. If one droops, a second plate under "
        "its mount block or a clip can lock it.",
        "The boat deck sections are held only by stud grip so that they come off: don't pick the ship up by them.",
        "Masts stand upright (on the real ship they lean back slightly). No rudder or propellers, so it can sit on "
        "its flat bottom.",
        "Deck positions, funnel spacing and heights are taken from drawings and rounded to whole studs and plates.",
        "Run Studio's stability check; Claude can't open Studio. The long thin hull is the part to watch.",
    ],
}

PARAMS = {
    "scale": {"value": 200, "unit": "1:", "label": "Scale (200 gives 1.35 m; 150 gives 1.8 m)"},
    "bottom": {"value": "red", "unit": "", "label": "Hull below the waterline"},
    "hull": {"value": "black", "unit": "", "label": "Hull"},
    "upper": {"value": "white", "unit": "", "label": "Decks and deckhouses"},
    "deck": {"value": "tan", "unit": "", "label": "Wooden decks (tiles)"},
    "funnel": {"value": "yellow", "unit": "", "label": "Funnels"},
    "floor": {"value": "tan", "unit": "", "label": "Cabin floor (studs for minifigures)"},
    "hidden": {"value": "lbg", "unit": "", "label": "Keel floor (hidden underneath)"},
    "window": {"value": "black", "unit": "", "label": "Windows"},
    "mast": {"value": "tan", "unit": "", "label": "Mast feet"},
}

# Real ship (metres above the keel) and where things are, as a fraction of the length from the bow.
REAL = {"length": 269.0, "beam": 28.2, "waterline": 10.9, "hull_top": 22.4, "well": 20.5, "forecastle": 24.3,
        "b_deck": 25.0, "boat_deck": 28.2, "house": 31.4, "funnel_top": 53.5, "funnel_black": 4.5,
        "mast_top": 59.0}
FORECASTLE_END, SUPER_FRONT, BOAT_END, B_END, POOP_FRONT = 0.145, 0.212, 0.75, 0.80, 0.88
HOUSES = ((SUPER_FRONT, 0.43), (0.46, 0.56), (0.575, 0.68))     # deckhouses on the boat deck (from, to)
HOUSE_HALF = 5                                                  # deckhouses are 10 studs wide
FUNNELS = (0.30, 0.40, 0.50, 0.60)
MASTS = (0.165, 0.84)
BULKHEADS = (0.30, 0.45, 0.60)                                   # under the cabin floor
BOATS = (0.235, 0.277, 0.319, 0.361, 0.525, 0.572, 0.614, 0.656)  # front end of each boat, both sides
LIDS = ((SUPER_FRONT, 0.445), (0.445, 0.5675), (0.5675, BOAT_END))  # boat deck sections that lift off
ROOM_HEIGHT = 16              # plates from the cabin floor to the boat deck: a minifigure is 12, with hat about 14
DOOR_HEIGHT = 13              # doorways between the cabins (plates)
FUNNEL_TILT = 5               # degrees the funnels lean back

# Cheap parts only (Sam's Studio prices, 28 Nov 2026: 8 x 16 plates $1.93-2.68 each, a red 4 x 10 plate $26,
# a red 6 x 16 $9.65, black 1 x 8 bricks $0.29, 1 x 1 bricks $0.07-0.09). Walls use 2 x 4 and other small
# bricks; plates stay at common sizes, and the bigger ones only in black, white or light grey.
CHEAP = {
    "brick": {(1, 2), (1, 3), (1, 4), (2, 2), (2, 3), (2, 4)},
    "brick_red": {(1, 6), (1, 8)},                       # red 1 x 8 bricks are cheap ($0.16)
    "plate": {(1, 2), (1, 3), (1, 4), (1, 6), (1, 8), (2, 2), (2, 3), (2, 4), (2, 6), (2, 8), (2, 10),
              (4, 4), (4, 6), (4, 8)},
    "plate_big": {(6, 6), (6, 8), (6, 10), (6, 12), (8, 8)},
    "tile": {(1, 2), (1, 3), (1, 4), (1, 6), (1, 8), (2, 2), (2, 4)},
}
BIG_PLATE_COLOURS = {"black", "white", "lbg"}


def cheap(kind, shape, colour):
    if kind == "brick":
        return shape in CHEAP["brick"] or (colour == "red" and shape in CHEAP["brick_red"])
    if kind == "plate":
        return shape in CHEAP["plate"] or (colour in BIG_PLATE_COLOURS and shape in CHEAP["plate_big"])
    return shape in CHEAP["tile"]


def build(p):
    s = float(p["scale"])
    stud_m, plate_m = 0.008 * s, 0.0032 * s
    L = round(REAL["length"] / stud_m)
    Bh = round(REAL["beam"] / stud_m / 2)            # half beam in studs (beam is even: 2 x Bh)
    zp = lambda m: round(m / plate_m)
    WL, HT, WELL, FC = zp(REAL["waterline"]), zp(REAL["hull_top"]), zp(REAL["well"]), zp(REAL["forecastle"])
    BT, BOAT, HOUSE = zp(REAL["b_deck"]), zp(REAL["boat_deck"]), zp(REAL["house"])
    FTOP, MTOP = zp(REAL["funnel_top"]), zp(REAL["mast_top"])
    LID0 = BOAT - 2                                   # first layer of the lift-off boat deck
    FL = LID0 - ROOM_HEIGHT                           # top of the cabin floor (minifigures stand here)
    C = {k: p[k] for k in ("bottom", "hull", "upper", "deck", "funnel", "window", "mast", "floor", "hidden")}

    f_of = lambda x: (L - (x + 0.5)) / L                 # 0 at the bow, 1 at the stern
    row = lambda f: min(L - 1, max(0, int(round(L * (1 - f) - 0.5))))   # x row at a fraction from the bow
    first_row = lambda f: min(x for x in range(L) if f_of(x) < f)       # the row just forward of fraction f
    bridge_rows = {x for x in range(L) if SUPER_FRONT <= f_of(x) < SUPER_FRONT + 2.0 / L}
    room_rows = {x for x in range(L) if SUPER_FRONT <= f_of(x) < BOAT_END}
    lid_of = lambda x: next(i for i, (a, b) in enumerate(LIDS) if a <= f_of(x) < b)

    def half_width(x, z):
        f = f_of(x); g = 1 - f
        zq = z if z < 2 else 2 + 3 * ((z - 2) // 3)       # shape changes once per brick
        k = max(0.0, (WL - zq) / WL)                     # 0 at the waterline, 1 at the keel
        Eb, eb = 0.27 + 0.10 * k, 0.75 + 0.35 * k         # bow: finer under water
        Es, es = 0.12 + 0.18 * k, 0.45 + 0.85 * k         # stern: rounded counter above, fine run below
        g0 = 0.035 * k ** 0.6                             # stern cut-up: the keel ends short of the stern
        w = float(Bh)
        if f < Eb:
            w *= (1 - (1 - f / Eb) ** 2) ** eb
        if g < g0 + Es:
            if g <= g0:
                return 0.0
            w = min(w, Bh * (1 - (1 - (g - g0) / Es) ** 2) ** es)
        if z < 2:
            w -= 1.0                                     # rounded bilge
        return w

    def top(x, y):
        f = f_of(x)
        if x in bridge_rows or (abs(y + 0.5) < HOUSE_HALF and any(a <= f < b for a, b in HOUSES)):
            return HOUSE
        return FC if f < FORECASTLE_END else WELL if f < SUPER_FRONT else BOAT if f < BOAT_END else \
            BT if f < B_END else WELL if f < POOP_FRONT else HT

    ZMAX = HOUSE + 1
    outline = [{(x, y) for x in range(L) for y in range(-Bh, Bh) if abs(y + 0.5) < half_width(x, z)}
               for z in range(ZMAX + 1)]
    env = [{c for c in outline[z] if z < top(*c)} for z in range(ZMAX + 1)]
    rings = [voxel.ring(e) for e in env]                               # outer face (windows, deck edges)
    walls = [voxel.ring(e, 2) if z < LID0 else voxel.ring(e) for z, e in enumerate(env)]   # 2 studs thick

    def colour(x, y, z):
        if z < 2:
            return C["hidden"]                           # keel floor: only seen from underneath
        if z < WL:
            return C["bottom"]
        if z < HT or f_of(x) < FORECASTLE_END:
            return C["hull"]
        return C["upper"]

    # cross walls: along the middle under the cabin floor, one under each step in the deck line,
    # and one under each join between the lift-off boat deck sections (with a doorway)
    steps = {first_row(FORECASTLE_END), first_row(SUPER_FRONT) - 1, first_row(B_END), first_row(POOP_FRONT) - 1}
    bulk_rows = {row(f) for f in BULKHEADS} | steps
    cross_rows = set()
    for a, b in LIDS[1:]:
        xa = first_row(a)
        cross_rows |= {xa, xa - 1}
    door = lambda x, y, z: y in (-1, 0) and FL <= z < FL + DOOR_HEIGHT

    cells = {}
    for z in range(ZMAX):
        E, Eu, Ed = env[z], env[z + 1], env[z - 1] if z else set()
        R, Ru = walls[z], walls[z + 1] & E
        top_rows = {x for (x, y) in E if (x, y) not in Eu}
        top_rows |= {x for (x, y) in Eu if (x, y) not in env[z + 2]}      # decks are two plates thick
        for (x, y) in E:
            room = x in room_rows
            if z < 2 or x in top_rows or ((x, y) in Ru and any(x + d in top_rows for d in range(-2, 3))):
                kind = "p"                                 # floor, deck or roof (and under the walls on it)
            elif room and FL - 3 <= z < FL:
                kind = "p"                                 # cabin floor: three plates thick
            elif (x, y) in R or (z and (x, y) not in Ed):
                kind = "s"                                 # walls and undersides
            elif x in cross_rows and FL <= z < LID0 and not door(x, y, z):
                kind = "s"                                 # walls between the cabins
            elif x in bulk_rows and z >= 2 and (not room or z < FL - 3 or x in steps):
                kind = "s"                                 # bulkheads
            else:
                continue                                   # hollow inside
            c = colour(x, y, z)
            if room and z == FL - 1 and (x, y) not in R:
                c = C["floor"]                             # the cabin floor (studs left bare for minifigures)
            cells[(x, y, z)] = [c, kind]

    # windows: rows of black bricks in the white walls (B deck, A deck promenade, deckhouse)
    def band(x, y, z):
        f = f_of(x)
        if HT <= z < HT + 3 and SUPER_FRONT <= f < B_END:
            return lambda i: i % 4 < 2                   # windows in pairs: 1 x 2 bricks, not 1 x 1s
        if BT <= z < BT + 3 and SUPER_FRONT <= f < BOAT_END:
            return lambda i: i % 6 < 4                   # promenade: wide openings, 1 x 4 black bricks
        if BOAT <= z < BOAT + 3 and SUPER_FRONT <= f < HOUSES[-1][1]:
            return lambda i: i % 4 >= 2
        return None

    for (x, y, z), v in cells.items():
        if v[1] != "s" or (x, y) not in rings[z]:
            continue
        pat = band(x, y, z)
        if not pat:
            continue
        E = env[z]
        if ((x, y + 1) not in E or (x, y - 1) not in E) and (x - 1, y) in E and (x + 1, y) in E:
            if pat(x) and (x - 1, y) in rings[z] and (x + 1, y) in rings[z]:
                v[0] = C["window"]
        elif ((x + 1, y) not in E or (x - 1, y) not in E) and (x, y - 1) in E and (x, y + 1) in E:
            if pat(y) and (x, y - 1) in rings[z] and (x, y + 1) in rings[z]:
                v[0] = C["window"]

    # bulwarks round the two well decks
    well_rows = {x for x in range(L) if FORECASTLE_END <= f_of(x) < SUPER_FRONT or B_END <= f_of(x) < POOP_FRONT}
    for z in range(WELL, HT):
        for (x, y) in voxel.ring(outline[z]):
            if x in well_rows and (x, y) not in env[z]:
                cells[(x, y, z)] = [C["hull"], "s"]

    # lifeboats on the boat deck edges: two 2 x 6 white plates and white tiles (they stand out from the tan deck)
    boat_cells = set()
    for fb in BOATS:
        x1 = row(fb)
        for side in (range(Bh - 2, Bh), range(-Bh, -Bh + 2)):
            for x in range(x1 - 5, x1 + 1):
                for y in side:
                    cells[(x, y, BOAT)] = [C["upper"], "p"]
                    cells[(x, y, BOAT + 1)] = [C["upper"], "p"]
                    boat_cells.add((x, y))
                    cells[(x, y, BOAT + 2)] = [C["upper"], "t"]

    # funnels: one sub-model, used four times. Each leans back on two friction pins through Technic
    # 1 x 1 bricks: one in each side of the funnel's bottom, one in a little mount block on the roof.
    fw, fl = 5, 4
    foot = {(i, j) for i in range(fw) for j in range(fl)} - {(0, 0), (fw - 1, 0), (0, fl - 1), (fw - 1, fl - 1)}
    fh = 3 * round((FTOP - HOUSE - 2) / 3)            # whole bricks
    fblack = 6
    hinge = {(2, 0), (2, fl - 1)}                     # funnel cells holding the Technic bricks
    fcells = {}
    for z in range(fh):
        for (i, j) in foot:
            if z < 3 and (i, j) in hinge:
                continue
            fcells[(i, j, z)] = [C["hull"] if z >= fh - fblack else C["funnel"], "s"]
    for (i, j) in foot:
        fcells[(i, j, fh)] = [C["hull"], "t"]
    funnel = Model("funnel", "Funnel")
    fparts = voxel.pack({k: tuple(v) for k, v in fcells.items()}, allow=cheap)
    for (i, j) in sorted(hinge):
        funnel.add("6541", C["funnel"], ((i + 0.5) * STUD, (j + 0.5) * STUD, 3 * PLATE))
    voxel.add_parts(funnel, fparts)
    funnel.step("Funnel: yellow with a black top, a Technic brick with a hole low on each side")

    funnel_at = []
    mounts = set()
    for ff in FUNNELS:
        x0 = row(ff) - 2
        funnel_at.append(x0)
        for y in (-3, fl - 2):                         # beside the funnel's sides (funnel spans y -2..1)
            for i in (1, 2, 3):
                for z in range(HOUSE, HOUSE + 7):
                    mounts.add((x0 + i, y, z))

    mast_at = []
    reserved = set(mounts)
    for fm in MASTS:
        x0 = row(fm)                 # 2 x 2 foot on cells x0-1..x0, y -1..0 (centre line)
        mast_at.append(x0)
        for dx in (-1, 0):
            for dy in (-1, 0):
                for z in range(WELL, WELL + 9):
                    reserved.add((x0 + dx, dy, z))

    # smooth tiles on every top surface open to the sky (the cabin floor keeps its studs)
    high = {}
    for (x, y, z) in list(cells) + list(reserved):
        high[(x, y)] = max(high.get((x, y), -1), z)
    deck_tops = {FC - 1, WELL - 1, HT - 1, BT - 1, BOAT - 1}
    for (x, y, z), v in list(cells.items()):
        if v[1] == "t" or high[(x, y)] != z:
            continue
        tan = v[1] == "p" and z in deck_tops and (x, y) not in rings[z] and (x, y) not in boat_cells
        cells[(x, y, z + 1)] = [C["deck"] if tan else v[0], "t"]

    # the boat deck lifts off in three sections: their parts never join anything outside the section
    for (x, y, z), v in cells.items():
        if z >= LID0 and x in room_rows:
            v[0] = (v[0], f"lid{lid_of(x) + 1}")

    allcells = {k: tuple(v) for k, v in cells.items()}
    # brick courses: every wall layer starts at the same height all round the ship
    courses = set(range(2, HT, 3)) | {HT, BT, BOAT}
    parts = voxel.pack(allcells, brick_z=courses, allow=cheap)
    straight, joints_all = voxel.joints(parts, allcells)

    main = Model("titanic", META["title"])
    origin = (-L / 2 * STUD, 0, 0)
    hull = [q for q in parts if not isinstance(q["colour"], tuple)]
    stages = [(2, "Keel: two layers of large plates"), (8, "Lower hull in red"), (WL, "Red hull up to the waterline"),
              (FL - 3, "Black hull and the cross walls"), (FL, "Cabin floor: three plates, studs left for minifigures"),
              (WELL + 1, "Hull and cabin walls, well decks"), (HT, "Bulwarks, forecastle and poop"),
              (BT, "B deck: white with a row of windows"), (10 ** 6, "A deck promenade windows and cabin walls")]
    lo = -1
    for hi, title in stages:
        chunk = [q for q in hull if lo < q["z"] < hi] if lo >= 0 else [q for q in hull if q["z"] < hi]
        voxel.add_parts(main, sorted(chunk, key=lambda q: (q["z"], q["x"], q["y"])), origin)
        main.step(title)
        lo = hi - 1

    # the three lift-off boat deck sections, each with its deckhouse, lifeboats and funnels
    tilt = ry(-FUNNEL_TILT)                          # tops lean towards the stern
    for n in range(len(LIDS)):
        lid = Model(f"boat-deck-{n + 1}", f"Boat deck section {n + 1} (lifts off)")
        mine = [q for q in parts if isinstance(q["colour"], tuple) and q["colour"][1] == f"lid{n + 1}"]
        for hi, title in ((BOAT, "Deck plates and tiles"), (HOUSE, "Deckhouse walls and lifeboats"),
                          (10 ** 6, "Deckhouse roof")):
            chunk = [q for q in mine if q["z"] < hi and q.get("_done") is None]
            for q in chunk:
                q["_done"] = True
            voxel.add_parts(lid, sorted(chunk, key=lambda q: (q["z"], q["x"], q["y"])), origin)
            lid.step(title)
        for x0 in funnel_at:
            if lid_of(x0 + 2) != n:
                continue
            ox = origin[0] + x0 * STUD
            for y in (-3, fl - 2):                     # mount: two 1 x 3 plates, 1 x 1 bricks round a Technic brick,
                yc = (y + 0.5) * STUD                    # a 1 x 3 plate and a 1 x 3 tile
                cx = ox + 2.5 * STUD
                lid.add("3623", C["upper"], (cx, yc, (HOUSE + 1) * PLATE))
                lid.add("3623", C["upper"], (cx, yc, (HOUSE + 2) * PLATE))
                lid.add("3005", C["upper"], (cx - STUD, yc, (HOUSE + 5) * PLATE))
                lid.add("6541", C["upper"], (cx, yc, (HOUSE + 5) * PLATE))
                lid.add("3005", C["upper"], (cx + STUD, yc, (HOUSE + 5) * PLATE))
                lid.add("3623", C["upper"], (cx, yc, (HOUSE + 6) * PLATE))
                lid.add("63864", C["upper"], (cx, yc, (HOUSE + 7) * PLATE))
            lid.step("Funnel mounts")
            pivot_w = np.array([ox + 2.5 * STUD, -2 * STUD, (HOUSE + 5) * PLATE - 10])
            pivot_l = np.array([2.5 * STUD, 0, 3 * PLATE - 10])
            lid.place(funnel, pivot_w - tilt @ pivot_l, tilt)
            for yp in (-2 * STUD, 2 * STUD):
                lid.pin("2780", "black", (pivot_w[0], yp, pivot_w[2]), "y")
            lid.step(f"Funnel on its two pins, leaning back {FUNNEL_TILT} degrees")
        main.place(lid)
        main.step(f"Boat deck section {n + 1}: sits on the walls and lifts off to show the cabins")

    # masts: three 2 x 2 round bricks on the well deck, a 16-long axle, a crow's nest, a joiner and an 8-long axle
    z_up = rx(90)                    # joiner and bush: their hole runs along LDraw Z, turned to point up
    for x0 in mast_at:
        mx, my = origin[0] + x0 * STUD, 0
        for k in range(3):
            main.add("3941", C["mast"], (mx, my, (WELL + 3 * (k + 1)) * PLATE))
        b = WELL * PLATE + 4                                                # bottom of the long axle
        main.pin("50451", "black", (mx, my, b + 160), "z")                  # axle 16 through the three feet
        main.add("4032a", C["mast"], (mx, my, b + 250))                     # crow's nest
        main.add("59443", "black", (mx, my, b + 320), z_up)                 # axle joiner
        main.pin("3707", "black", (mx, my, b + 400), "z")                   # axle 8: the top mast
        main.add("3713", "black", (mx, my, b + 462), z_up)                  # bush near the masthead
    main.step("Two masts")

    # turn the ship so the bow faces the front (-y): the standard views then show the bow from the front
    # and the full length from the side
    R = rz(-90)
    for i, it in enumerate(main.items):
        if it[0] == "part":
            it[1].pos, it[1].rot = R @ it[1].pos, R @ it[1].rot
        elif it[0] == "sub":
            main.items[i] = ("sub", it[1], R @ it[2], R @ it[3], it[4])

    build.info = {"length_cm": round(L * 0.8, 1), "beam_studs": 2 * Bh, "length_studs": L,
                  "cabins_studs": [len(room_rows), 2 * Bh - 4], "cabin_headroom_plates": LID0 - FL,
                  "brick_joints": joints_all, "straight_joints": straight,
                  "parts_funnel": len(fparts) + 2, "funnel_tilt_deg": FUNNEL_TILT,
                  "heights_plates": {"waterline": WL, "cabin_floor": FL, "hull_top": HT, "boat_deck": BOAT,
                                     "funnel_top": FTOP}}
    return main
