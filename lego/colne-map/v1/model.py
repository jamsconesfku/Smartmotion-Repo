"""Colne Valley map: Colne Engaine and Earls Colne as a LEGO pixel picture in a frame.

Build it with:  python3 scripts/build_lego.py colne-map --check   (checks only)
                python3 scripts/build_lego.py colne-map           (makes the next version)

The picture comes from real map data: lego/colne-map/make_map.py turns Ordnance Survey and OpenStreetMap
data and a summer satellite picture into map.json (one colour per stud, 160 x 128). This file turns
map.json into LEGO: 80 panels of 16 x 16 studs (one 16 x 16 plate each, covered with plates where things
grow and tiles where things are made or wet), joined underneath by 4 x 4 plates at the panel corners, in
a dark blue frame one brick high.

Kit frame: x right (east), y back (north), z up, in LDU. Stud (col, row) of the picture is centred at
((col + 0.5) * 20, (row + 0.5) * 20).
"""
import json, os
from lego.kit import Model, I3, STUD, PLATE, rz
from lego import voxel

HERE = os.path.dirname(os.path.abspath(__file__))

META = {
    "title": "Colne Valley map: Colne Engaine and Earls Colne",
    "category": "Maps",
    "section": "other",
    "summary": "A 1.3 m wide LEGO map of the Colne valley in Essex, made like a pixel picture from real map data: "
               "fields in their real summer colours, woods, the River Colne, the golf course, every road and "
               "building. Two close-ups on the right: Colne Engaine's triangular village green with the church, "
               "the Five Bells and the village shop, and Earls Colne High Street with its pubs and shops. "
               "Built panel by panel like a puzzle, in a dark blue frame.",
    "purpose": "A big, cheap wall or table piece of the area round Colne Engaine and Earls Colne.",
    "scale": "Main map 1 stud = 16 m (1.5 x 1.9 km). Close-ups: Colne Engaine 1 stud = 3.6 m, Earls Colne "
             "High Street 1 stud = 5.5 m.",
    "source": "Contains OS data © Crown copyright and database right 2026 (OS OpenMap Local: roads, buildings, "
              "woods, water; Open Government Licence v3.0). © OpenStreetMap contributors (ODbL): village greens, "
              "churchyards, the golf course, pubs, shops, rivers. Contains modified Copernicus Sentinel data 2023 "
              "(the field colours, 7 July 2023). Picture made by lego/colne-map/make_map.py.",
    "steps": [
        "Took the area from Colne Engaine (top left) to Earls Colne High Street (bottom) from Ordnance Survey and "
        "OpenStreetMap data, and a clear summer satellite picture for the colour of each field.",
        "Drew it as a pixel picture, one colour per stud: 160 studs across and 128 down. Left: the whole valley "
        "at 16 m per stud. Right: two close-ups, Colne Engaine at 3.6 m per stud and Earls Colne at 5.5 m, with orange boxes on the big map "
        "showing where they are.",
        "Things that grow (fields, gardens, woods, grass) are plates, so their studs give them texture; things "
        "people made or water (roads, buildings, the river, the village green) are smooth tiles, so they stand out.",
        "Map key: red A road, orange B road, yellow minor roads, light grey streets and yards, dark grey "
        "buildings, white churches, pink pubs, turquoise shops, lime village green, light blue water, dark "
        "green woods, sand green churchyards, bright green sports fields and the golf course, green gardens; fields in "
        "tan, dark tan, brown, olive and greens as the satellite saw them.",
        "Split into 80 panels of 16 x 16 studs, each one 16 x 16 plate with its pixels on top, so it can be "
        "built a panel at a time like a puzzle. No piece crosses from one panel to the next.",
        "Joined underneath by a 4 x 4 plate at every corner where four panels meet, and a frame base four studs "
        "wide under the outside edge; a dark blue frame one brick high with smooth tiles on top.",
        "Titles in white pixel letters on dark blue strips with an orange line, and a north arrow.",
        "Only cheap, common parts: one 16 x 16 plate per panel, plates up to 4 x 8, tiles up to 2 x 4. Each "
        "colour area uses the biggest pieces that fit, so a big field is a few big plates, not hundreds of 1 x 1s.",
    ],
    "learning": [
        "A map picture: plates for land and tiles for roads, buildings and water read like a real map and cost "
        "less than tiling everything.",
        "Fields from a satellite picture: match each stud to the nearest of a few field colours, then even out "
        "each field (take the commonest colour round each stud) so it packs into big plates.",
        "At 16 m per stud a road is under one stud: draw roads as one-stud lines along their centre so they "
        "never break up; at about 5 m per stud draw them at their real width.",
        "A 3 x 5 pixel font reads best with square letters (O and C as boxes); N needs four columns.",
    ],
    "assumptions": [
        "About 131 x 106 cm with the frame: it needs a big wall, or a table at least that size.",
        "Price is not checked yet: open it in Studio (Model > Model Info) and send the top of the price list. "
        "If a colour is dear in one size (pink, turquoise, lime, olive or medium nougat), Claude can swap it.",
        "Panels are joined only underneath at their corners and held by the frame: to hang it, screw it to a "
        "board first (the back is flat apart from the corner plates).",
        "Field colours are from 7 July 2023 (harvest time): fields change every year.",
        "Buildings smaller than about half a stud don't show; small streams and footpaths are left out.",
        "The village green, churches, pubs and shops come from OpenStreetMap; check they are where you expect.",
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

    letters = "ABCDEFGHIJ"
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
    voxel.add_parts(main, walls, origin=(-2 * STUD, -2 * STUD, 0), hidden=p["hidden"])
    main.step("Frame")
    build.info = {"panels": (W // PANEL) * npj, "picture_studs": [W, H],
                  "areas": [{k: a[k] for k in ("name", "m_per_stud")} for a in mp["areas"]]}
    return main


def extra_views(model):
    """Close-ups of the two village insets."""
    return [("view-engaine", model, {"dir": [0.0, -0.55, 1.0], "w": 1000, "h": 800, "fov": 22, "zoom": 2.3,
                                     "target": [128.5 * STUD, 90 * STUD, 24]}),
            ("view-earls", model, {"dir": [0.0, -0.55, 1.0], "w": 1000, "h": 800, "fov": 22, "zoom": 2.3,
                                   "target": [128.5 * STUD, 26 * STUD, 24]})]
