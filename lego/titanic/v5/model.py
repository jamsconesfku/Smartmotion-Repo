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
    "summary": "The Titanic as a 1.35 m long display model on two cradle stands, built from cheap plain bricks, "
               "plates and tiles: boat-shaped red and black hull, white decks with windows, yellow funnels leaning "
               "back. It splits in two between the third and fourth funnels where the real ship broke: slide two "
               "locking axles out of the side and the halves pull apart along a jagged break. Cabins for "
               "minifigures under a lift-off boat deck.",
    "purpose": "A big showpiece that stays cheap, with a party trick: it cracks in two like the real ship.",
    "scale": "1:200 (1 stud = 1.6 m): 269 m long ship → 168 studs (1.35 m). The cabins are minifigure size.",
    "source": "Published measurements of RMS Titanic (length 269 m, beam 28.2 m, draught 10.5 m, funnel tops "
              "53 m above the keel) and side and plan drawings of the ship. The break is placed between funnels "
              "3 and 4, where the wreck lies in two pieces. Deck positions are approximate.",
    "steps": [
        "Wrote the ship as cells (1 stud x 1 plate) from the real measurements. Boat-shaped hull: red below the "
        "waterline, the bottom rounds in over three brick courses (bilge), the bow and stern get finer below "
        "the waterline and the keel ends short of the stern (cut-up stern).",
        "Hull walls two studs thick, every brick course at the same height and every joint staggered. Under "
        "water each course also covers the wall line of the course below, so the widening hull stays joined.",
        "Every part you can't see (inside the hull, under the decks, inside the deckhouses) is light bluish grey, "
        "so they can all be selected at once in Studio. A brick that shows on one face keeps the colour of that "
        "face, so the walls stay as strong.",
        "The hull is two halves meeting along a jagged break between funnels 3 and 4; each half closes its break "
        "with a dark grey wall, like torn steel, and its teeth fit between the other half's.",
        "Lock: along the break both halves have Technic 1 x 1 bricks with holes, alternating two and two like "
        "the knuckles of a hinge, low in the red hull and at the cabin floor. A 16-long Technic axle slides "
        "through each row from the right-hand (starboard) side, with a bush on the end to pull it by.",
        "Two dark grey stands, one under each half: three cradles shaped to the round bottom, on two rails.",
        "Three cabins for minifigures (16 plates of headroom, bare studs on the floor, doorways) under a boat "
        "deck that lifts off in three sections; the middle and back sections split along the same break.",
        "Raised forecastle, well decks with bulwarks, B and A decks with paired windows, deckhouses, 16 "
        "lifeboats, two masts, four yellow funnels leaning back 5 degrees on friction pins.",
        "Only cheap, common parts: bricks up to 2 x 4, plates up to 4 x 8, tiles up to 2 x 4.",
    ],
    "learning": [
        "A shape written as cells and packed by a program gives a big, strong, cheap model quickly.",
        "Fix the heights where brick courses start, and penalise a brick end that sits over a joint below: the "
        "walls then come out like real brickwork.",
        "Plates cost as much per stud as bricks but are a third of the height: use as little plate area as "
        "possible (open bottom inside the hull, one-layer decks with tiles on top).",
        "Mark the cells nobody sees as 'hidden': they join any colour, and parts made only of them get one "
        "colour, so they're easy to find, and cheap colours can be used for them.",
        "A model that comes apart: give each piece its own group, keep the join the same at every height, and "
        "lock it with an axle through alternating Technic holes from both pieces, like a hinge pin.",
        "Where a shape widens by more than a wall's thickness from one course to the next, each course must "
        "also cover the wall line below it, or the courses don't overlap and fall apart.",
        "To tilt something, pin it through Technic bricks with a gap below it; never rest it on studs at an angle.",
    ],
    "assumptions": [
        "1.35 m long: needs a shelf at least 140 cm long, or two shelves when it's split.",
        "Price is not checked yet: open it in Studio (Model > Model Info) and send the top of the price list.",
        "The inside of the hull is open underneath (no floor), to save plates. It sits on its stands, so it doesn't "
        "show; ask if you want it closed in.",
        "The two halves are held only by the two lock axles: pick each half up by its own stand.",
        "The axles slide in round holes so they come out easily; if they slide out by themselves, a second bush "
        "on the inside end of each will hold them.",
        "The boat deck sections are held only by stud grip so that they come off.",
        "Masts stand upright (on the real ship they lean back slightly). No rudder or propellers.",
        "Run Studio's stability check; Claude can't open Studio.",
    ],
}

PARAMS = {
    "scale": {"value": 200, "unit": "1:", "label": "Scale (200 gives 1.35 m; 150 gives 1.8 m)"},
    "bottom": {"value": "red", "unit": "", "label": "Hull below the waterline"},
    "hull": {"value": "black", "unit": "", "label": "Hull"},
    "upper": {"value": "white", "unit": "", "label": "Decks and deckhouses"},
    "deck": {"value": "tan", "unit": "", "label": "Wooden decks (tiles)"},
    "funnel": {"value": "yellow", "unit": "", "label": "Funnels"},
    "window": {"value": "black", "unit": "", "label": "Windows"},
    "mast": {"value": "tan", "unit": "", "label": "Mast feet"},
    "floor": {"value": "tan", "unit": "", "label": "Cabin floor (studs for minifigures)"},
    "break": {"value": "dbg", "unit": "", "label": "Break faces (torn steel)"},
    "stand": {"value": "dbg", "unit": "", "label": "Stands"},
    "hidden": {"value": "lbg", "unit": "", "label": "Every part you can't see (one colour, to select them all in Studio)"},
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
BULKHEADS = (0.07, 0.30, 0.45, 0.60, 0.93)                        # cross walls inside the hull
BOATS = (0.235, 0.277, 0.319, 0.361, 0.525, 0.572, 0.614, 0.656)  # front end of each boat, both sides
LIDS = ((SUPER_FRONT, 0.445), (0.445, 0.5675), (0.5675, BOAT_END))  # boat deck sections that lift off
BREAK_TEETH = (-1, 1, -2, 0, -3, 1, -2, 0, 0)   # jagged break: rows from the split line for each 2-stud strip
LOCK_LOW = 11                 # the low lock row (plates above the keel); the high one is at the cabin floor
ROOM_HEIGHT = 16              # plates from the cabin floor to the boat deck: a minifigure is 12, with a hat about 14
STANDS = ((0.30, 0.52), (0.61, 0.85))   # where the two stands go (fractions from the bow; each is 40 studs)
BILGE = {2: 3, 5: 2, 8: 1}   # how far the hull steps in at the bottom brick courses (round bilge)
DOOR_HEIGHT = 13              # doorways between the cabins (plates)
FUNNEL_TILT = 5               # degrees the funnels lean back

# Cheap parts only (Sam's Studio prices, 28 Nov 2026): 8 x 16 plates $1.93-2.68 each, 6 x 12 plates
# $1.37-1.74, a red 4 x 10 $26, black 1 x 8 bricks $0.29, 1 x 1 bricks $0.07-0.09. Bricks up to 2 x 4,
# plates up to 4 x 8, tiles up to 2 x 4.
CHEAP = {
    "brick": {(1, 2), (1, 3), (1, 4), (2, 2), (2, 3), (2, 4)},
    "plate": {(1, 2), (1, 3), (1, 4), (1, 6), (1, 8), (2, 2), (2, 3), (2, 4), (2, 6), (2, 8), (2, 10),
              (4, 4), (4, 6), (4, 8)},
    "tile": {(1, 2), (1, 3), (1, 4), (1, 6), (1, 8), (2, 2), (2, 4)},
}


def cheap(kind, shape, colour):
    return shape in CHEAP[kind]


def build(p):
    s = float(p["scale"])
    stud_m, plate_m = 0.008 * s, 0.0032 * s
    L = round(REAL["length"] / stud_m)
    Bh = round(REAL["beam"] / stud_m / 2)            # half beam in studs (beam is even: 2 x Bh)
    zp = lambda m: round(m / plate_m)
    WL, HT, WELL, FC = zp(REAL["waterline"]), zp(REAL["hull_top"]), zp(REAL["well"]), zp(REAL["forecastle"])
    BT, BOAT, HOUSE = zp(REAL["b_deck"]), zp(REAL["boat_deck"]), zp(REAL["house"])
    FTOP = zp(REAL["funnel_top"])
    ZB = 2                                            # bottom of the keel
    LID0 = BOAT - 2                                   # first layer of the lift-off boat deck
    FL = LID0 - ROOM_HEIGHT                           # top of the cabin floor (three plates thick)
    SB = ZB - 6                                       # bottom of the stands
    C = {k: p[k] for k in ("bottom", "hull", "upper", "deck", "funnel", "window", "mast", "floor", "break",
                           "stand", "hidden")}

    f_of = lambda x: (L - (x + 0.5)) / L                 # 0 at the bow, 1 at the stern
    row = lambda f: min(L - 1, max(0, int(round(L * (1 - f) - 0.5))))   # x row at a fraction from the bow
    first_row = lambda f: min(x for x in range(L) if f_of(x) < f)       # the row just forward of fraction f
    bridge_rows = {x for x in range(L) if SUPER_FRONT <= f_of(x) < SUPER_FRONT + 2.0 / L}
    room_rows = {x for x in range(L) if SUPER_FRONT <= f_of(x) < BOAT_END}

    # the break: bow half is x >= cut(y), stern half below it. Jagged teeth, the same at every height.
    xs = first_row(LIDS[2][0])                        # between funnels 3 and 4
    xk = xs - 1                                       # the lock row: teeth of both halves alternate along it
    cut = lambda y: xs + BREAK_TEETH[min(len(BREAK_TEETH) - 1, (y + Bh) // 2)]
    half = lambda x, y: "bow" if x >= cut(y) else "stern"
    lid_of = lambda x, y: 0 if f_of(x) < LIDS[0][1] else (1 if half(x, y) == "bow" else 2)

    def half_width(x, z):
        """Boat-shaped hull: fine bow and stern under water, cut-up stern, round bilge stepping in to the keel."""
        f = f_of(x); g = 1 - f
        zq = 2 + 3 * ((z - 2) // 3)                       # the shape changes once per brick course
        k = max(0.0, (WL - zq) / WL)                      # 0 at the waterline, 1 at the keel
        Eb, eb = 0.27 + 0.10 * k, 0.75 + 0.35 * k
        Es, es = 0.12 + 0.18 * k, 0.45 + 0.85 * k
        g0 = 0.035 * k ** 0.6
        w = float(Bh)
        if f < Eb:
            w *= (1 - (1 - f / Eb) ** 2) ** eb
        if g < g0 + Es:
            if g <= g0:
                return 0.0
            w = min(w, Bh * (1 - (1 - (g - g0) / Es) ** 2) ** es)
        return w - BILGE.get(zq, 0)

    def top(x, y):
        f = f_of(x)
        if x in bridge_rows or (abs(y + 0.5) < HOUSE_HALF and any(a <= f < b for a, b in HOUSES)):
            return HOUSE
        return FC if f < FORECASTLE_END else WELL if f < SUPER_FRONT else BOAT if f < BOAT_END else \
            BT if f < B_END else WELL if f < POOP_FRONT else HT

    ZMAX = HOUSE + 1
    outline = [{(x, y) for x in range(L) for y in range(-Bh, Bh) if abs(y + 0.5) < half_width(x, z)}
               if z >= ZB else set() for z in range(ZMAX + 2)]
    plan = outline[HT]
    env = [{c for c in outline[z] if z < top(*c)} for z in range(ZMAX + 2)]
    rings = [voxel.ring(e) for e in env]                               # outer face (windows, deck edges)
    walls = [voxel.ring(e, 2) if z < LID0 else voxel.ring(e) for z, e in enumerate(env)]   # 2 studs thick

    def colour(x, y, z):
        if z < WL:
            return C["bottom"]
        return C["hull"] if z < HT or f_of(x) < FORECASTLE_END else C["upper"]

    def near_break(x, y):
        h = half(x, y)
        return any((x + dx, y + dy) in plan and half(x + dx, y + dy) != h
                   for dx in range(-2, 3) for dy in range(-2, 3))

    # cross walls: under each step in the deck line, near the ends, and between cabins 1 and 2 (with a doorway)
    steps = {first_row(FORECASTLE_END), first_row(SUPER_FRONT) - 1, first_row(B_END), first_row(POOP_FRONT) - 1}
    bulk_rows = {row(f) for f in BULKHEADS} | steps
    xa = first_row(LIDS[1][0])
    cross_rows = {xa, xa - 1}
    door = lambda x, y, z: y in (-1, 0) and FL <= z < FL + DOOR_HEIGHT

    cells = {}
    for z in range(ZB, ZMAX):
        E, Eu, Ed = env[z], env[z + 1], env[z - 1]
        R, Ru = walls[z], walls[z + 1] & E
        zc = ZB + 3 * ((z - ZB) // 3)                   # under water the shape widens course by course: each
        Rd = (walls[zc - 1] & E) if ZB < zc < HT else set()   # course also covers the wall line of the one below
        top_rows = {x for (x, y) in E if (x, y) not in Eu}
        lid_rows = {x for (x, y) in Eu if (x, y) not in env[z + 2] and x in room_rows and z + 2 == BOAT}  # boat deck: 2 plates
        for (x, y) in E:
            room = x in room_rows
            brk = near_break(x, y) and z < LID0
            if room and FL - 3 <= z < FL:
                kind = "p"                                 # cabin floor: three plates
            elif x in top_rows or x in lid_rows or ((x, y) in Ru and any(x + d in top_rows for d in range(-2, 3))):
                kind = "p"                                 # deck or roof (and under the walls on it)
            elif (x, y) in R or (x, y) in Rd or (z > ZB and (x, y) not in Ed) or brk:
                kind = "s"                                 # walls, the break walls
            elif x in cross_rows and FL <= z < LID0 and not door(x, y, z):
                kind = "s"
            elif x in bulk_rows and z >= ZB and (not room or z < FL - 3 or x in steps):
                kind = "s"
            else:
                continue                                   # hollow (the bottom is open outside the cabins)
            c = colour(x, y, z)
            if room and FL - 3 <= z < FL:
                c = C["floor"] if z == FL - 1 and (x, y) not in R else c
            elif brk and kind == "s" and (x, y) not in rings[z]:
                c = C["break"]                             # torn-steel faces along the break
            cells[(x, y, z)] = [c, kind]

    # windows: rows of black bricks in the white walls (B deck, A deck promenade, deckhouse)
    def band(x, y, z):
        f = f_of(x)
        if HT <= z < HT + 3 and SUPER_FRONT <= f < B_END:
            return lambda i: i % 4 < 2
        if BT <= z < BT + 3 and SUPER_FRONT <= f < BOAT_END:
            return lambda i: i % 6 < 4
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

    # lifeboats on the boat deck edges: two 2 x 6 white plates and white tiles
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

    # two stands: cradles shaped to the hull's round bottom, on rails. Cells like the rest, packed with 2 x 4s.
    stand_cells = {}
    for n, (fa, fb) in enumerate(STANDS):
        x0 = row(fb)
        x1 = x0 + 39
        xm = (x0 + x1) // 2
        for x in range(x0, x1 + 1):
            cradle = x in (x0, x0 + 1, xm, xm + 1, x1 - 1, x1)
            for y in range(-Bh, Bh):
                zb = next((z for z in range(ZB, HT) if (x, y) in outline[z]), None)
                if zb is None:
                    continue
                top_z = zb if cradle else (SB + 6 if y in (-4, -3, 2, 3) else SB)   # rails: two courses
                for z in range(SB, top_z):
                    stand_cells[(x, y, z)] = n
    for (x, y, z), n in stand_cells.items():
        cells[(x, y, z)] = [C["stand"], "s"]

    # funnels: one sub-model, used four times, leaning back on friction pins through Technic 1 x 1 bricks
    fw, fl = 5, 4
    foot = {(i, j) for i in range(fw) for j in range(fl)} - {(0, 0), (fw - 1, 0), (0, fl - 1), (fw - 1, fl - 1)}
    fh = 3 * round((FTOP - HOUSE - 2) / 3)
    fblack = 6
    hinge = {(2, 0), (2, fl - 1)}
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
    reserved = set()
    for ff in FUNNELS:
        x0 = row(ff) - 2
        funnel_at.append(x0)
        for y in (-3, fl - 2):
            for i in (1, 2, 3):
                for z in range(HOUSE, HOUSE + 7):
                    reserved.add((x0 + i, y, z))

    mast_at = []
    for fm in MASTS:
        x0 = row(fm)
        mast_at.append(x0)
        for dx in (-1, 0):
            for dy in (-1, 0):
                for z in range(WELL, WELL + 9):
                    reserved.add((x0 + dx, dy, z))

    # the lock: Technic 1 x 1 bricks along the lock row, at two heights; the axle goes in from the starboard side
    lock_y = range(-Bh, -Bh + 15)
    lock_z = [LOCK_LOW, FL]
    knuckles = []
    for z0 in lock_z:
        for y in lock_y:
            knuckles.append((xk, y, z0, half(xk, y)))
            for dz in range(3):
                cells.pop((xk, y, z0 + dz), None)
                reserved.add((xk, y, z0 + dz))

    # smooth tiles on every top surface open to the sky (the cabin floor keeps its studs)
    high = {}
    for (x, y, z) in list(cells) + list(reserved):
        high[(x, y)] = max(high.get((x, y), -1), z)
    deck_tops = {FC - 1, WELL - 1, HT - 1, BT - 1, BOAT - 1}
    for (x, y, z), v in list(cells.items()):
        if v[1] == "t" or z < ZB and (x, y, z) not in stand_cells:
            continue
        if (x, y, z) in stand_cells:                   # stands: tile any top that nothing sits on
            if (x, y, z + 1) not in cells and (x, y, z + 1) not in reserved and z + 1 < ZB:
                cells[(x, y, z + 1)] = [v[0], "t"]
                stand_cells[(x, y, z + 1)] = stand_cells[(x, y, z)]
            continue
        if high[(x, y)] != z:
            continue
        tan = v[1] == "p" and z in deck_tops and (x, y) not in rings[z] and (x, y) not in boat_cells
        cells[(x, y, z + 1)] = [C["deck"] if tan else v[0], "t"]

    # groups: the two hull halves, the three boat deck sections, the two stands never share a part
    for (x, y, z), v in cells.items():
        if (x, y, z) in stand_cells:
            g = f"stand{stand_cells[(x, y, z)] + 1}"
        elif z >= LID0 and x in room_rows:
            g = f"lid{lid_of(x, y) + 1}"
        else:
            g = half(x, y)
        v[0] = (v[0], g)

    # parts nobody can see get one colour (the "hidden" colour), so Sam can select them all in Studio. Seen means:
    # touching the open air (with the boat deck lifted off, so the cabins count), the other half's break face, or
    # the underside of a boat deck section. The open bottom of the hull counts as unseen (it sits on its stands).
    solid = set(cells) | reserved
    lid = {c for c, v in cells.items() if str(v[0][1]).startswith("lid")}
    xs_, ys_, zs_ = zip(*solid)
    box = (min(xs_) - 1, max(xs_) + 1, min(ys_) - 1, max(ys_) + 1, ZB, max(zs_) + 1)

    def air(blocked):
        seen, todo = set(), [(box[0], box[2], box[5])]
        while todo:
            c = todo.pop()
            if c in seen or c in blocked:
                continue
            x, y, z = c
            if not (box[0] <= x <= box[1] and box[2] <= y <= box[3] and box[4] <= z <= box[5]):
                continue
            seen.add(c)
            todo += [(x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)]
        return seen
    open_air, lid_off_air = air(solid), air(solid - lid)
    nb = lambda x, y, z: ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1))
    hidden_n = 0
    for c, v in cells.items():
        if v[1] == "t" or c in stand_cells:
            continue
        g = v[0][1]
        if c in lid:
            seen = any(n in open_air or (n in cells and cells[n][0][1] != g) for n in nb(*c)) or \
                (c[0], c[1], c[2] - 1) not in solid
        else:
            seen = any(n in lid_off_air or (n in cells and cells[n][0][1] in ("bow", "stern") and cells[n][0][1] != g)
                       for n in nb(*c))
        if not seen:
            v[0] = (voxel.HIDDEN, g)
            hidden_n += 1

    allcells = {k: tuple(v) for k, v in cells.items()}
    # brick courses: outside the cabins from the waterline, over the cabin floor two plates higher (a plate
    # layer just under the B deck brings them back in line)
    plain = set(range(ZB, HT, 3)) | {HT, BT, BOAT, SB, SB + 3}
    courses = plain
    parts = voxel.pack(allcells, brick_z=courses, allow=cheap)
    straight, joints_all = voxel.joints(parts, allcells)
    group = lambda q: q["colour"][1]

    main = Model("titanic", META["title"])
    origin = (-L / 2 * STUD, 0, 0)
    add = lambda m, chunk: voxel.add_parts(m, sorted(chunk, key=lambda q: (q["z"], q["x"], q["y"])), origin,
                                           hidden=C["hidden"])

    for n in range(len(STANDS)):
        st = Model(f"stand-{n + 1}", f"Stand {n + 1}")
        add(st, [q for q in parts if group(q) == f"stand{n + 1}"])
        st.step("Rails and three cradles shaped to the hull")
        main.place(st)
    main.step("Two stands")

    z_up = rx(90)
    for name, title in (("bow", "Bow half"), ("stern", "Stern half")):
        hm = Model(f"{name}-half", title)
        mine = [q for q in parts if group(q) == name]
        lo = ZB - 1
        for hi, step in ((LOCK_LOW, "Keel and the round bottom in red"), (LOCK_LOW + 3, "Low lock row: Technic bricks with holes"),
                         (WL, "Red hull up to the waterline"), (FL - 3, "Black hull and cross walls"),
                         (FL, "Cabin floor: three plates, studs left for minifigures"), (FL + 3, "High lock row"),
                         (WELL + 1, "Hull walls and the break wall"), (HT, "Bulwarks, forecastle and poop"),
                         (BT, "B deck: white with paired windows"), (10 ** 6, "A deck promenade windows and decks")):
            add(hm, [q for q in mine if lo < q["z"] < hi])
            for (x, y, z0, hh) in knuckles:
                if hh == name and lo < z0 < hi:
                    kc = colour(x, y, z0) if y == -Bh else C["break"]          # outer one shows on the hull side
                    hm.add("6541", kc, (origin[0] + (x + 0.5) * STUD, (y + 0.5) * STUD, (z0 + 3) * PLATE))
            hm.step(step)
            lo = hi - 1
        for x0 in mast_at:
            if half(x0, 0) != name:
                continue
            mx, my = origin[0] + x0 * STUD, 0
            for k in range(3):
                hm.add("3941", C["mast"], (mx, my, (WELL + 3 * (k + 1)) * PLATE))
            b = WELL * PLATE + 4
            hm.pin("50451", "black", (mx, my, b + 160), "z")
            hm.add("4032a", C["mast"], (mx, my, b + 250))
            hm.add("59443", "black", (mx, my, b + 320), z_up)
            hm.pin("3707", "black", (mx, my, b + 400), "z")
            hm.add("3713", "black", (mx, my, b + 462), z_up)
            hm.step("Mast")
        main.place(hm)
        main.step(f"{title}: it meets the other half along a jagged break")

    # lock axles: 16 long, from 1 stud outside the starboard side through the alternating Technic bricks
    ax = origin[0] + (xk + 0.5) * STUD
    for z0 in lock_z:
        zh = (z0 + 3) * PLATE - 10
        main.pin("50451", "black", (ax, -Bh * STUD - STUD + 160, zh), "y")
        main.add("3713", "black", (ax, -Bh * STUD - STUD / 2, zh))          # bush: the handle to pull it out
    main.step("Lock axles: slide them out of the side and the halves come apart")

    tilt = ry(-FUNNEL_TILT)
    for n in range(len(LIDS)):
        lid = Model(f"boat-deck-{n + 1}", f"Boat deck section {n + 1} (lifts off)")
        mine = [q for q in parts if group(q) == f"lid{n + 1}"]
        lo = -1
        for hi, title in ((BOAT, "Deck plates and tiles"), (HOUSE, "Deckhouse walls and lifeboats"),
                          (10 ** 6, "Deckhouse roof")):
            add(lid, [q for q in mine if lo < q["z"] < hi])
            lid.step(title)
            lo = hi - 1
        for x0 in funnel_at:
            if lid_of(x0 + 2, 0) != n:
                continue
            ox = origin[0] + x0 * STUD
            for y in (-3, fl - 2):
                yc = (y + 0.5) * STUD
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

    # turn the ship so the bow faces the front (-y)
    R = rz(-90)
    for i, it in enumerate(main.items):
        if it[0] == "part":
            it[1].pos, it[1].rot = R @ it[1].pos, R @ it[1].rot
        elif it[0] == "sub":
            main.items[i] = ("sub", it[1], R @ it[2], R @ it[3], it[4])

    build.info = {"length_cm": round(L * 0.8, 1), "beam_studs": 2 * Bh, "length_studs": L,
                  "break_row": xs, "lock_row": xk, "lock_heights_plates": lock_z,
                  "cabins_studs": [len(room_rows), 2 * Bh - 4], "cabin_headroom_plates": LID0 - FL,
                  "brick_joints": joints_all, "straight_joints": straight,
                  "parts_bow": sum(1 for q in parts if group(q) == "bow"),
                  "parts_stern": sum(1 for q in parts if group(q) == "stern"),
                  "plate_studs": sum(q["w"] * q["l"] for q in parts if q["h"] == 1 and q["pid"] not in voxel.TILES.values()),
                  "tile_studs": sum(q["w"] * q["l"] for q in parts if q["pid"] in voxel.TILES.values()),
                  "hidden_parts": sum(1 for q in parts if q["colour"][0] == voxel.HIDDEN)}
    return main


def extra_views(model):
    """The ship split in two: bow half, its stand and boat deck sections moved forward, lock axles pulled out."""
    split = Model("titanic-split", "Split in two")
    forward = np.array([0, -12 * STUD, 0])              # the bow faces -y
    for it in model.items:
        if it[0] == "sub" and it[1].name[:-4] in ("bow-half", "stand-1", "boat-deck-1", "boat-deck-2"):
            split.items.append(("sub", it[1], it[2] + forward, it[3], it[4]))
        elif it[0] == "part":                           # lock axles and their bushes, slid out of the side
            q = it[1]
            split.add(q.pid, q.color, q.pos + np.array([-13 * STUD, 0, 0]), q.rot)
        elif it[0] == "sub":
            split.items.append(it)
    return [("view-split", split, {"dir": [1.0, -0.9, 0.6], "w": 1200, "h": 800, "fov": 22, "zoom": 1.25}),
            ("view-break", split, {"dir": [-0.9, 1.0, 0.55], "w": 1000, "h": 750, "fov": 22, "zoom": 3.4,
                                   "target": [0, -180, 300]})]
