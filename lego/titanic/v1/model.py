"""RMS Titanic (1912) as a big, cheap display model: ordinary bricks, plates and tiles.

Build it with:  python3 scripts/build_lego.py titanic --check   (checks only)
                python3 scripts/build_lego.py titanic           (makes the next version)

How it is made: the ship is described as cells (one stud square, one plate high) from the
real ship's measurements, then scripts/lego/voxel.py fills the cells with the cheapest
common parts. The hull is hollow: 1-stud walls of 1 x N bricks round the outside, a double
floor of big plates, a few cross walls (bulkheads) to keep it straight, and plate decks with
smooth tiles on top. Windows are 1 x 1 and 1 x 2 black bricks set into the white walls.

Built with x along the ship (bow at +x), y across, z up, in LDU; turned at the end so the bow faces -y.
"""
import math
from lego.kit import Model, I3, STUD, PLATE, rx, rz
from lego import voxel

META = {
    "title": "RMS Titanic, 1:200",
    "category": "Ships",
    "section": "other",
    "summary": "The Titanic as a 1.35 m long display model built from plain bricks, plates and tiles: "
               "red and black hull, white decks with rows of windows, four funnels, two masts and 16 lifeboats.",
    "purpose": "A big showpiece for home or the office that stays cheap: mostly 1 x N bricks, large plates and "
               "smooth tiles in common colours, with a hollow hull.",
    "scale": "1:200 (1 stud = 1.6 m): 269 m long ship → 168 studs (1.35 m)",
    "source": "Published measurements of RMS Titanic (length 269 m, beam 28.2 m, draught 10.5 m, funnel tops "
              "53 m above the keel) and side and plan drawings of the ship. Deck positions are approximate.",
    "steps": [
        "Wrote the ship as cells (1 stud x 1 plate) from the real measurements: hull shape narrowing to the bow "
        "and the rounded stern, finer lines and a cut-up stern below the waterline, a rounded bilge.",
        "Hull is hollow: 1-stud walls round the outside, a two-layer floor of large plates, two-layer decks, seven cross walls "
        "(bulkheads) from the floor to the deck, one under each step in the deck line, and plate decks that reach "
        "over the walls.",
        "Raised forecastle at the bow, well decks with black bulwarks, B and A decks in white with window rows, "
        "boat deck with three deckhouses and a full-width bridge, poop deck at the stern.",
        "A packing program fills the cells with the cheapest common parts, longest first, and prefers parts "
        "that sit across two parts below, so the joints are staggered like a brick wall.",
        "Every top surface is covered with smooth tiles: tan wooden decks, white roofs, black edges.",
        "Four funnels (one sub-model, used four times), two masts on Technic axles and 16 lifeboats.",
    ],
    "learning": [
        "A shape written as cells and packed by a program gives a big, strong, cheap model quickly: the walls "
        "come out staggered like real brickwork and every part is held by two or more below it where it can be.",
        "Decks and floors must be plates that reach over the tops of the walls; plates side by side don't hold "
        "each other, so a deck that only touched the walls from the side would fall in.",
        "A hollow hull with a few cross walls (bulkheads) is far cheaper than a solid one and still stays straight.",
        "An even beam (18 studs) puts the centre line between studs: 2 x 2 round bricks sit on it exactly, "
        "so they make the mast feet.",
    ],
    "assumptions": [
        "It is 1.35 m long and about 2,700 pieces: it needs a shelf or table at least 140 cm long. Lift it by the "
        "hull with two hands, never by the decks or funnels.",
        "Cost is a rough guess only: about £250 to £400 for new parts from BrickLink sellers. Upload the wanted list "
        "to see real prices; most of the money is in the 1 x 8 bricks and the large plates.",
        "Want it cheaper? A waterline version (no red part below the waterline, sits flat like a ship in water) "
        "saves about 600 pieces. Ask for it.",
        "The funnels and masts stand upright; on the real ship they lean back slightly (rake). The model has no "
        "rudder or propellers so it can sit on its flat bottom.",
        "Deck positions, funnel spacing and heights are taken from drawings and rounded to whole studs and plates.",
        "Rigging (the wires from the masts) isn't included: black thread works well if wanted.",
        "Run Studio's stability check; Claude can't open Studio. The long thin hull is the part to watch.",
    ],
}

PARAMS = {
    "scale": {"value": 200, "unit": "1:", "label": "Scale (200 gives 1.35 m; 150 gives 1.8 m)"},
    "bottom": {"value": "red", "unit": "", "label": "Hull below the waterline"},
    "hull": {"value": "black", "unit": "", "label": "Hull"},
    "upper": {"value": "white", "unit": "", "label": "Decks and deckhouses"},
    "deck": {"value": "tan", "unit": "", "label": "Wooden decks (tiles)"},
    "funnel": {"value": "medium_nougat", "unit": "", "label": "Funnels (White Star buff)"},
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
BULKHEADS = (0.30, 0.45, 0.60)
BOATS = (0.235, 0.277, 0.319, 0.361, 0.53, 0.572, 0.614, 0.656)   # front end of each boat, both sides


def build(p):
    s = float(p["scale"])
    stud_m, plate_m = 0.008 * s, 0.0032 * s
    L = round(REAL["length"] / stud_m)
    Bh = round(REAL["beam"] / stud_m / 2)            # half beam in studs (beam is even: 2 x Bh)
    zp = lambda m: round(m / plate_m)
    WL, HT, WELL, FC = zp(REAL["waterline"]), zp(REAL["hull_top"]), zp(REAL["well"]), zp(REAL["forecastle"])
    BT, BOAT, HOUSE = zp(REAL["b_deck"]), zp(REAL["boat_deck"]), zp(REAL["house"])
    FTOP, FBLACK, MTOP = zp(REAL["funnel_top"]), zp(REAL["funnel_black"]), zp(REAL["mast_top"])
    C = {k: p[k] for k in ("bottom", "hull", "upper", "deck", "funnel", "window", "mast")}

    f_of = lambda x: (L - (x + 0.5)) / L                 # 0 at the bow, 1 at the stern
    row = lambda f: min(L - 1, max(0, int(round(L * (1 - f) - 0.5))))   # x row at a fraction from the bow
    bridge_rows = {x for x in range(L) if SUPER_FRONT <= f_of(x) < SUPER_FRONT + 2.0 / L}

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
    rings = [voxel.ring(e) for e in env]
    # below the waterline at the bow and stern the shape steps out every course: walls two studs thick there
    thick = [{c for c in voxel.ring(env[z], 2) if not 0.36 < f_of(c[0]) < 0.78} if 2 <= z < WL else set()
             for z in range(ZMAX + 1)]

    def colour(x, y, z):
        if z < WL:
            return C["bottom"]
        if z < HT or f_of(x) < FORECASTLE_END:
            return C["hull"]
        return C["upper"]

    # cross walls: three along the middle and one under each step in the deck line
    steps = [min(x for x in range(L) if f_of(x) < FORECASTLE_END), max(x for x in range(L) if f_of(x) >= SUPER_FRONT),
             min(x for x in range(L) if f_of(x) < B_END), max(x for x in range(L) if f_of(x) >= POOP_FRONT)]
    bulk_rows = {row(f) for f in BULKHEADS} | set(steps)
    cells = {}
    for z in range(ZMAX):
        E, Eu, Ed = env[z], env[z + 1], env[z - 1] if z else set()
        R, Ru, Rd = rings[z], rings[z + 1] & E, (rings[z - 1] & E) if z else set()
        top_rows = {x for (x, y) in E if (x, y) not in Eu}
        top_rows |= {x for (x, y) in Eu if (x, y) not in env[z + 2]}      # decks are two plates thick
        for (x, y) in E:
            if z < 2 or x in top_rows or ((x, y) in Ru and any(x + d in top_rows for d in range(-2, 3))):
                kind = "p"                                 # floor, deck or roof (and under the walls on it)
            elif (x, y) in R or (x, y) in Ru or (x, y) in Rd or (x, y) in thick[z] or (z and (x, y) not in Ed) \
                    or x in bulk_rows:
                kind = "s"                                 # walls, undersides and bulkheads
            else:
                continue                                   # hollow inside
            cells[(x, y, z)] = [colour(x, y, z), kind]

    # windows: rows of black bricks in the white walls (B deck, A deck promenade, deckhouse)
    def band(x, y, z):
        f = f_of(x)
        if HT <= z < HT + 3 and SUPER_FRONT <= f < B_END:
            return lambda i: i % 2 == 0
        if BT <= z < BT + 3 and SUPER_FRONT <= f < BOAT_END:
            return lambda i: i % 3 != 0
        if BOAT <= z < BOAT + 3 and SUPER_FRONT <= f < HOUSES[-1][1]:
            return lambda i: i % 2 == 1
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

    # funnels: one sub-model, used four times, standing on the deckhouse roof
    fw, fl = 5, 4
    foot = {(i, j) for i in range(fw) for j in range(fl)} - {(0, 0), (fw - 1, 0), (0, fl - 1), (fw - 1, fl - 1)}
    fh = FTOP - HOUSE
    fcells = {}
    for z in range(fh):
        for (i, j) in foot:
            fcells[(i, j, z)] = [C["hull"] if z >= fh - FBLACK else C["funnel"], "s"]
    for (i, j) in foot:
        fcells[(i, j, fh)] = [C["hull"], "t"]
    funnel = Model("funnel", "Funnel")
    fparts = voxel.pack({k: tuple(v) for k, v in fcells.items()})
    voxel.add_parts(funnel, fparts)
    funnel.step("Funnel: buff with a black top")
    funnel_at = []
    reserved = set()
    for ff in FUNNELS:
        x0 = row(ff) - 2
        funnel_at.append(x0)
        for (i, j) in foot:
            for z in range(HOUSE, FTOP + 1):
                reserved.add((x0 + i, j - 2, z))

    mast_at = []
    for fm in MASTS:
        x0 = row(fm)                 # 2 x 2 foot on cells x0-1..x0, y -1..0 (centre line)
        mast_at.append(x0)
        for dx in (-1, 0):
            for dy in (-1, 0):
                for z in range(WELL, WELL + 9):
                    reserved.add((x0 + dx, dy, z))

    # smooth tiles on every top surface open to the sky
    high = {}
    for (x, y, z) in list(cells) + list(reserved):
        high[(x, y)] = max(high.get((x, y), -1), z)
    deck_tops = {FC - 1, WELL - 1, HT - 1, BT - 1, BOAT - 1}
    for (x, y, z), v in list(cells.items()):
        if v[1] == "t" or high[(x, y)] != z:
            continue
        tan = v[1] == "p" and z in deck_tops and (x, y) not in rings[z] and (x, y) not in boat_cells
        cells[(x, y, z + 1)] = [C["deck"] if tan else v[0], "t"]

    parts = voxel.pack({k: tuple(v) for k, v in cells.items()})

    main = Model("titanic", META["title"])
    origin = (-L / 2 * STUD, 0, 0)
    stages = [(2, "Keel: two layers of large plates"), (8, "Lower hull in red"), (WL, "Red hull up to the waterline"),
              (26, "Black hull"), (WELL, "Black hull and the well decks"), (HT, "Bulwarks, forecastle and poop"),
              (BT, "B deck: white with a row of windows"), (BOAT, "A deck promenade windows"),
              (HOUSE, "Boat deck, lifeboats and the deckhouse"), (10 ** 6, "Deckhouse roof")]
    lo = -1
    for hi, title in stages:
        chunk = [q for q in parts if lo < q["z"] < hi] if lo >= 0 else [q for q in parts if q["z"] < hi]
        voxel.add_parts(main, sorted(chunk, key=lambda q: (q["z"], q["x"], q["y"])), origin)
        main.step(title)
        lo = hi - 1
    for x0 in funnel_at:
        main.place(funnel, (origin[0] + x0 * STUD, -2 * STUD, HOUSE * PLATE))
    main.step("Four funnels")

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
                  "parts_hull": len(parts), "parts_funnel": len(fparts),
                  "heights_plates": {"waterline": WL, "hull_top": HT, "boat_deck": BOAT, "funnel_top": FTOP}}
    return main
