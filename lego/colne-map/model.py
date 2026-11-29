"""Colne Engaine in 3D: the village, Pebmarsh Road and Station Road as a LEGO map with little block buildings.

Build it with:  python3 scripts/build_lego.py colne-map --check   (checks only)
                python3 scripts/build_lego.py colne-map           (makes the next version)

The map comes from real map data: lego/colne-map/make_map.py turns Ordnance Survey and OpenStreetMap data
and a summer satellite picture into map.json (one ground colour per stud, 112 x 176, and every building as a
list of studs with its colours). This file turns map.json into LEGO: 77 panels of 16 x 16 studs (one 16 x 16
plate each, covered with plates where things grow and tiles where things are made or wet), joined underneath
by 4 x 4 plates at the panel corners; then every building as a block of bricks with a tile roof; then a
dark blue frame one brick high.

Kit frame: x right (east), y back (north), z up, in LDU. Stud (col, row) of the map is centred at
((col + 0.5) * 20, (row + 0.5) * 20).
"""
import json, os
from lego.kit import Model, I3, STUD, PLATE, rz
from lego import voxel

HERE = os.path.dirname(os.path.abspath(__file__))

META = {
    "title": "Colne Engaine in 3D",
    "category": "Maps",
    "section": "other",
    "summary": "A LEGO map of Colne Engaine, Essex, about 93 x 144 cm, from real map data: the village round its "
               "triangular green, Pebmarsh Road running north-west and Station Road running south to the River "
               "Colne. Every building stands up as a little block (brick walls, tile roof): St Andrew's church "
               "with its tower, the Five Bells, the village shop and about 240 houses, farms and barns. Fields in "
               "their real summer colours, woods, streams and roads in tiles. Built panel by panel, in a dark "
               "blue frame.",
    "purpose": "A big, cheap model of Colne Engaine for a wall or table.",
    "scale": "1 stud = 8.4 m across the ground (0.94 x 1.41 km). Buildings are one brick high (two for the "
             "church, three for its tower), so heights are about one and a half times real.",
    "source": "Contains OS data © Crown copyright and database right 2026 (OS OpenMap Local: roads, buildings, "
              "woods, water; Open Government Licence v3.0). © OpenStreetMap contributors (ODbL): the village "
              "green, churchyard, church, pub, shop, streams. Contains modified Copernicus Sentinel data 2023 "
              "(the field colours, 7 July 2023). Map made by lego/colne-map/make_map.py.",
    "steps": [
        "v2 (Sam, 29 Nov 2026): just Colne Engaine, in 3D. The area runs from the houses at the top of Pebmarsh "
        "Road down Station Road to the River Colne, and from the west end of Brook Street to Green Farm Road.",
        "Ground drawn as a pixel map, one colour per stud, 112 across and 176 down (168 of map and a title "
        "strip). Things that grow (fields, gardens, woods, grass) are plates with studs; roads, the village green "
        "and water are smooth tiles.",
        "Every building from the Ordnance Survey is a block on the map, on the studs it covers: brick walls one "
        "brick high with a smooth tile roof. Houses have white or cream walls and red, brown or slate roofs "
        "(picked from where they stand, so a rebuild gives the same village). Big farm buildings and barns "
        "are dark grey with light grey roofs.",
        "St Andrew's church is light grey stone, two bricks high, with its tower at the west end three bricks "
        "high. The Five Bells has a pink roof and the village shop a turquoise roof so they stand out.",
        "Map key: dark grey roads, light grey side streets and yards (grey roads from v3, Sam, 29 Nov 2026), lime village green, sand green churchyard, bright "
        "green gardens and playing fields, dark green woods and hedges, light blue water; fields in green, tan, "
        "dark tan, brown and olive as the satellite saw them.",
        "Split into 77 panels of 16 x 16 studs (7 across, 11 down), each one 16 x 16 plate with its pixels on "
        "top, so the ground is built a panel at a time like a puzzle. Joined underneath by a 4 x 4 plate at "
        "every corner where four panels meet; the buildings go on after, and a dark blue frame round the edge.",
        "Title in white pixel letters on a dark blue strip with an orange line, and a north arrow.",
        "Only cheap, common parts: one 16 x 16 plate per panel, plates up to 4 x 8, bricks and tiles up to "
        "2 x 4.",
    ],
    "learning": [
        "A map picture: plates for land and tiles for roads and water read like a real map and cost less than "
        "tiling everything.",
        "Fields from a satellite picture: match each stud to the nearest of a few field colours, then even out "
        "each field so it packs into big plates. Dark green is a hedge only where it is thin: a wide dark patch "
        "is a dark crop.",
        "Roads at about 8 m per stud: draw them as one-stud lines along their centre so they never break up, "
        "and let a road win over a building that touches it.",
        "Buildings on a map: give every stud to the building covering most of it, put a plate (not a tile) "
        "under it in the ground so its bricks have studs to hold, and pack each building on its own.",
        "A 3 x 5 pixel font reads best with square letters (O and C as boxes); N needs four columns.",
    ],
    "assumptions": [
        "About 93 x 144 cm with the frame: it needs a big table, or a wall with the panels screwed to a board.",
        "Price is not checked yet: open it in Studio (Model > Model Info) and send the top of the price list. "
        "If a colour is dear in one size (pink, turquoise, lime, olive or medium nougat), Claude can swap it.",
        "Field colours are from 7 July 2023 (harvest time): fields change every year.",
        "Buildings smaller than about half a stud (sheds, small garages) are left out; footpaths too.",
        "House colours are not the real ones (the map data doesn't say what colour a house is): tell Claude "
        "any you want changed, e.g. your own house.",
        "The village green, church, pub and shop come from OpenStreetMap; check they are where you expect.",
        "Run Studio's stability check; Claude can't open Studio.",
    ],
}

PARAMS = {
    "frame": {"value": "dark_blue", "unit": "", "label": "Frame colour"},
    "hidden": {"value": "lbg", "unit": "", "label": "Every part you can't see (one colour, to select them all in Studio)"},
}

PLATE_IDS = voxel.PLATES
TILE_IDS = voxel.TILES
PLATE_SHAPES = [(4, 8), (4, 6), (4, 4), (2, 8), (2, 6), (2, 4), (2, 3), (2, 2), (1, 8), (1, 6), (1, 4), (1, 3),
                (1, 2), (1, 1)]
TILE_SHAPES = [(2, 4), (2, 2), (1, 8), (1, 6), (1, 4), (1, 3), (1, 2), (1, 1)]
# Colours that are rarer in big sizes: keep them to small, common pieces.
LIMITED = {5, 3, 27, 330, 84, 378}
LIMITED_SHAPES = {(1, 1), (1, 2), (1, 3), (1, 4), (2, 2), (2, 4)}
PANEL = 16
FRAME_CHEAP = {
    "brick": {(1, 2), (1, 3), (1, 4), (2, 2), (2, 3), (2, 4)},
    "plate": {(1, 2), (1, 3), (1, 4), (1, 6), (1, 8), (2, 2), (2, 3), (2, 4), (2, 6), (2, 8), (2, 10),
              (4, 4), (4, 6), (4, 8)},
    "tile": {(1, 2), (1, 3), (1, 4), (1, 6), (1, 8), (2, 2), (2, 4)},
}


def load_map():
    m = json.load(open(os.path.join(HERE, "map.json")))
    rows = [r.split(" ") for r in m["rows"]]
    return m, rows


def pack_panel(cells):
    """cells: {(c, r): (colour, kind)} for one panel. Biggest pieces first; returns
    [(c0, r0, w, l, colour, kind)] with w along x (cols) and l along y (rows)."""
    done = set()
    out = []
    order = sorted(cells)
    for kind, shapes in (("plate", PLATE_SHAPES), ("tile", TILE_SHAPES)):
        for a, b in shapes:
            for w, l in {(a, b), (b, a)}:
                for c, r in sorted(order, key=lambda k: (k[1], k[0])):
                    if (c, r) in done:
                        continue
                    colour, k = cells[(c, r)]
                    if k != kind or (colour in LIMITED and (a, b) not in LIMITED_SHAPES):
                        continue
                    foot = [(c + i, r + j) for i in range(w) for j in range(l)]
                    if all(f in cells and f not in done and cells[f] == (colour, kind) for f in foot):
                        done.update(foot)
                        out.append((c, r, w, l, colour, kind))
    assert len(done) == len(cells)
    return out


def panel_model(name, title, cells, hidden):
    """One 16 x 16 panel: the base plate and its pixels, in four steps of four rows (local origin: the
    panel's lower left corner, the base plate's top at z = PLATE)."""
    m = Model(name, title)
    m.add("91405", hidden, (PANEL * STUD / 2, PANEL * STUD / 2, PLATE))
    m.step("16 x 16 plate")
    parts = pack_panel(cells)
    for band in range(4):
        for c, r, w, l, colour, kind in sorted(parts, key=lambda p: (p[1], p[0])):
            if r // 4 != band:
                continue
            a, b = min(w, l), max(w, l)
            pid = (PLATE_IDS if kind == "plate" else TILE_IDS)[(a, b)]
            turned = l > w                        # LDraw draws the long side along x
            m.add(pid, colour, ((c + w / 2) * STUD, (r + l / 2) * STUD, 2 * PLATE), rz(90) if turned else I3)
        m.step(f"Rows {band * 4 + 1}-{band * 4 + 4}")
    return m


def frame_cells(W, H, colour):
    """The frame as voxel cells; cell (0, 0) is picture stud (-2, -2). Layer 0: four studs wide (the inner two
    hold the panel edges from below); layer 1: two wide beside the panels; layers 2-4: one course of bricks;
    layer 5: tiles."""
    cells = {}
    for x in range(W + 4):
        for y in range(H + 4):
            edge = min(x, y, W + 3 - x, H + 3 - y)       # 0, 1 = frame; 2, 3 = under the panel edge
            if edge <= 3:
                cells[(x, y, 0)] = (colour if edge <= 1 else voxel.HIDDEN, "p")
            if edge <= 1:
                cells[(x, y, 1)] = (colour, "p")
                for z in (2, 3, 4):
                    cells[(x, y, z)] = (colour, "s")
                cells[(x, y, 5)] = (colour, "t")
    return cells


def build(p):
    mp, rows = load_map()
    W, H = mp["w"], mp["h"]
    key = {k: (v[0], v[1]) for k, v in mp["key"].items()}
    main = Model("colne-map", META["title"])

    # frame: packed by voxel.py into cheap, staggered parts
    cheap = lambda kind, shape, colour: shape in FRAME_CHEAP[kind]
    fparts = voxel.pack(frame_cells(W, H, p["frame"]), brick_z={2}, allow=cheap)
    base = [q for q in fparts if q["z"] == 0]
    walls = [q for q in fparts if q["z"] > 0]
    voxel.add_parts(main, base, origin=(-2 * STUD, -2 * STUD, 0), hidden=p["hidden"])
    # 4 x 4 plates under every inside corner where four panels meet
    for i in range(1, W // PANEL):
        for j in range(1, H // PANEL):
            main.add("3031", p["hidden"], (i * PANEL * STUD, j * PANEL * STUD, PLATE))
    main.step("Frame base and corner plates")

    letters = "ABCDEFGHIJKLMNOP"
    npj = H // PANEL
    for pj in reversed(range(npj)):                  # row A is the top (north) row of panels
        rname = letters[npj - 1 - pj]
        for pi in range(W // PANEL):
            cells = {}
            for c in range(PANEL):
                for r in range(PANEL):
                    colour, kind = key[rows[pj * PANEL + r][pi * PANEL + c]]
                    cells[(c, r)] = (colour, kind)
            sub = panel_model(f"panel-{rname}{pi + 1}", f"Panel {rname}{pi + 1}", cells, p["hidden"])
            main.place(sub, (pi * PANEL * STUD, pj * PANEL * STUD, PLATE))
        main.step(f"Panel row {rname}")
    special = [b for b in mp["buildings"] if b["kind"] in ("church", "pub", "shop")]
    others = [b for b in mp["buildings"] if b["kind"] not in ("church", "pub", "shop")]
    nparts = 0
    for group, note in ((special, "The church, the Five Bells and the village shop"),
                        (others, "Houses, farms and barns")):
        for b in group:
            bp = voxel.pack(building_cells(b), brick_z={0, 3, 6}, allow=cheap)
            voxel.add_parts(main, bp, origin=(0, 0, 3 * PLATE), hidden=p["hidden"])
            nparts += len(bp)
        main.step(note)
    voxel.add_parts(main, walls, origin=(-2 * STUD, -2 * STUD, 0), hidden=p["hidden"])
    main.step("Frame")
    kinds = {}
    for b in mp["buildings"]:
        kinds[b["kind"]] = kinds.get(b["kind"], 0) + 1
    build.info = {"panels": (W // PANEL) * npj, "picture_studs": [W, H], "m_per_stud": mp["area"]["m_per_stud"],
                  "buildings": kinds, "building_parts": nparts}
    return main


def building_cells(b):
    """One building as voxel cells on the map (z = 0 is the first layer above the ground picture): walls of
    bricks with a roof of tiles; the church's tower stands one brick taller."""
    cells = {}
    tower = {tuple(c) for c in b.get("tower", [])}
    for c, r in b["cells"]:
        high = 3 * (b["bricks"] + (1 if (c, r) in tower else 0))
        for z in range(high):
            cells[(c, r, z)] = (b["walls"], "s")
        cells[(c, r, high)] = (b["roof"], "t")
    return cells


def extra_views(model):
    """Close-ups of the village centre (the green, church, pub and shop) and of the whole village."""
    mp, _ = load_map()
    church = next(b for b in mp["buildings"] if b["kind"] == "church")
    cx = sum(c for c, r in church["cells"]) / len(church["cells"])
    cy = sum(r for c, r in church["cells"]) / len(church["cells"])
    t = [(cx + 6) * STUD, (cy + 4) * STUD, 3 * PLATE]
    return [("view-centre", model, {"dir": [0.35, -1.0, 0.9], "w": 1200, "h": 850, "fov": 22, "zoom": 5.0,
                                    "target": t}),
            ("view-village", model, {"dir": [-0.3, -1.0, 0.75], "w": 1200, "h": 850, "fov": 22, "zoom": 2.2,
                                     "target": [t[0] - 15 * STUD, t[1] + 10 * STUD, t[2]]})]
