#!/usr/bin/env python3
"""Make the stud-by-stud picture for the Colne Valley map set (LG-004) from real map data.

    python3 -I lego/colne-map/make_map.py          # writes lego/colne-map/map.json and map-plan.png

The picture is 160 x 128 studs: a main map of the Colne valley (96 x 128, 16 m per stud, with a title strip)
and two close-ups on the right (63 studs wide): Colne Engaine's green, church, pub and shop (3.6 m per stud)
and Earls Colne High Street (5.5 m per stud).

Data (downloaded once, kept outside the repo):
  ~/ukdata/oml/...           OS OpenMap Local, TL square (roads, buildings, woods, water). Open Government Licence.
                             The same download scripts/build_roads.py uses.
  ~/osmdata/colne.osm        OpenStreetMap: village green, churchyard, school, golf course, pubs, shops (ODbL).
                             curl "https://api.openstreetmap.org/api/0.6/map?bbox=0.672,51.918,0.722,51.950"
  ~/ukdata/colne_s2.npy      Sentinel-2 true colour, 7 July 2023 (Copernicus), on the British National Grid
                             at 4 m: the colour of each field. Fetch it with --fetch-s2 (needs rasterio).
Needs: pip install pyshp shapely pyproj numpy pillow (rasterio for --fetch-s2).
"""
import glob, json, math, os, sys
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
UK = os.path.expanduser("~/ukdata")
OSM = os.path.expanduser("~/osmdata/colne.osm")
S2 = os.path.join(UK, "colne_s2.npy")
S2_X0, S2_Y1, S2_RES = 584400, 230900, 4.0          # Sentinel-2 grid (BNG metres)

W, H = 160, 128                                      # the whole picture, studs (10 x 8 panels of 16 x 16)
STRIP = 8                                            # title strip rows
# Map areas: (name, first col, first row, cols, rows, BNG centre east, north, metres per stud)
AREAS = [
    ("main", 0, STRIP, 96, H - STRIP, 585470, 229650, 16.0),
    ("engaine", 97, 49 + STRIP, 63, 79 - STRIP, 585065, 230437, 3.6),
    ("earls", 97, STRIP, 63, 48 - STRIP, 585735, 228935, 5.5),
]
TITLES = [  # (text, first col, cols, first row)
    ("COLNE VALLEY  ESSEX", 0, 84, 0),
    ("COLNE ENGAINE", 97, 63, 49),
    ("EARLS COLNE", 97, 63, 0),
]

# Picture colours: key -> (LDraw colour, "plate" (studs: things that grow) or "tile" (smooth: made or water))
KEY = {
    "a_road": (4, "tile"), "b_road": (25, "tile"), "minor": (14, "tile"), "street": (71, "tile"),
    "building": (72, "tile"), "church": (15, "tile"), "pub": (5, "tile"), "shop": (3, "tile"),
    "water": (322, "tile"), "the_green": (27, "tile"), "paved": (71, "tile"),
    "churchyard": (378, "plate"), "garden": (2, "plate"), "park": (10, "plate"), "wood": (288, "plate"),
    "field_green": (2, "plate"), "field_bright": (10, "plate"), "field_olive": (330, "plate"),
    "field_tan": (19, "plate"), "field_dtan": (28, "plate"), "field_brown": (84, "plate"), "hedge": (288, "plate"),
    "strip": (272, "tile"), "text": (15, "tile"), "accent": (25, "tile"), "inset": (25, "tile"),
}
# Sentinel-2 colours (as the 8-bit true-colour picture shows them) -> field colour
FIELD_ANCHORS = [
    ((38, 62, 30), "hedge"), ((55, 85, 40), "field_green"), ((80, 110, 50), "field_bright"),
    ((105, 105, 60), "field_olive"), ((150, 135, 95), "field_tan"), ((120, 100, 75), "field_dtan"),
    ((105, 80, 62), "field_brown"),
]

FONT = {  # 3 x 5 letters, rows top to bottom
    "A": ["111", "101", "111", "101", "101"], "B": ["110", "101", "110", "101", "110"],
    "C": ["111", "100", "100", "100", "111"], "E": ["111", "100", "110", "100", "111"],
    "G": ["111", "100", "101", "101", "111"], "I": ["111", "010", "010", "010", "111"],
    "L": ["100", "100", "100", "100", "111"], "N": ["1001", "1101", "1011", "1001", "1001"],
    "O": ["111", "101", "101", "101", "111"], "R": ["110", "101", "110", "101", "101"],
    "S": ["111", "100", "111", "001", "111"], "V": ["101", "101", "101", "101", "010"],
    "X": ["101", "101", "010", "101", "101"], "Y": ["101", "101", "010", "010", "010"],
    " ": ["000"] * 5,
}


# ---------------------------------------------------------------- data
def oml(name):
    import shapefile
    f = glob.glob(os.path.join(UK, "oml", "**", f"TL_{name}.shp"), recursive=True)
    if not f:
        sys.exit("OS OpenMap Local not found: download it as scripts/build_roads.py does (into ~/ukdata/oml).")
    return shapefile.Reader(f[0])


def load(bbox):
    """All features inside bbox (BNG e0, n0, e1, n1) as lists of (kind, [rings or lines of (e, n)])."""
    e0, n0, e1, n1 = bbox
    out = {"roads": [], "buildings": [], "woods": [], "water": [], "rivers": [], "osm": []}

    def inside(s):
        b = s.bbox
        return not (b[2] < e0 or b[0] > e1 or b[3] < n0 or b[1] > n1)

    def rings(s):
        idx = list(s.parts) + [len(s.points)]
        return [s.points[idx[i]:idx[i + 1]] for i in range(len(idx) - 1)]
    r = oml("Road")
    for sr in r.iterShapeRecords():
        if inside(sr.shape):
            out["roads"].append((sr.record["CLASSIFICA"], rings(sr.shape)))
    for name, key in (("Building", "buildings"), ("Woodland", "woods"), ("SurfaceWater_Area", "water")):
        for sr in oml(name).iterShapeRecords():
            if inside(sr.shape):
                out[key].append((name, rings(sr.shape)))

    from pyproj import Transformer
    tr = Transformer.from_crs(4326, 27700, always_xy=True)
    root = ET.parse(OSM).getroot()
    nodes = {}
    for n in root.iter("node"):
        e, nn = tr.transform(float(n.get("lon")), float(n.get("lat")))
        nodes[n.get("id")] = (e, nn)
        tags = {t.get("k"): t.get("v") for t in n.iter("tag")}
        if tags.get("amenity") == "pub" or "shop" in tags:
            out["osm"].append(("poi", tags, (e, nn)))
    ways = {}
    for w in root.iter("way"):
        pts = [nodes[nd.get("ref")] for nd in w.iter("nd") if nd.get("ref") in nodes]
        tags = {t.get("k"): t.get("v") for t in w.iter("tag")}
        ways[w.get("id")] = pts
        if tags.get("waterway") in ("river", "stream"):
            out["rivers"].append((tags["waterway"], [pts]))
        if len(pts) > 2 and pts[0] == pts[-1]:
            out["osm"].append(("area", tags, pts))
    for rel in root.iter("relation"):
        tags = {t.get("k"): t.get("v") for t in rel.iter("tag")}
        if tags.get("type") == "multipolygon":
            for m in rel.iter("member"):
                if m.get("type") == "way" and m.get("role") == "outer" and m.get("ref") in ways:
                    pts = ways[m.get("ref")]
                    if len(pts) > 2 and pts[0] == pts[-1]:
                        out["osm"].append(("area", tags, pts))
    return out


def osm_class(tags):
    lu, am, le, na = tags.get("landuse"), tags.get("amenity"), tags.get("leisure"), tags.get("natural")
    if lu == "village_green":
        return "the_green"
    if am == "grave_yard" or lu == "cemetery":
        return "churchyard"
    if le in ("golf_course", "pitch", "park", "recreation_ground") or lu in ("recreation_ground", "grass",
                                                                              "allotments", "meadow"):
        return "park"
    if am == "school":
        return "park"
    if am == "parking":
        return "paved"
    if lu == "residential":
        return "garden"
    if lu == "forest" or na in ("wood", "scrub"):
        return "wood"
    if na == "water":
        return "water"
    return None


# ---------------------------------------------------------------- drawing one map area
ROAD_CLASS = {"A Road": "a_road", "B Road": "b_road", "Minor Road": "minor", "Local Road": "street",
              "Local Access Road": "street", "Restricted Local Access Road": "street", "Primary Road": "a_road"}
ROAD_WIDTH = {"a_road": 8.0, "b_road": 7.5, "minor": 6.5, "street": 5.5}


def render_area(data, cols, rows, ce, cn, mpp, detail):
    """Classes for each stud of one map area: list of rows (row 0 at the south), each a list of KEY names."""
    S = 8                                                     # supersampling: 8 x 8 samples per stud
    Wp, Hp = cols * S, rows * S
    e0, n0 = ce - cols * mpp / 2, cn - rows * mpp / 2

    def px(p, s=S):
        return ((p[0] - e0) / mpp * s, (rows * s) - (p[1] - n0) / mpp * s)

    def cover(polys, s=S):
        im = Image.new("L", (cols * s, rows * s), 0)
        d = ImageDraw.Draw(im)
        for ring in polys:
            if len(ring) > 2:
                d.polygon([px(p, s) for p in ring], fill=255)
        a = np.asarray(im, np.float32).reshape(rows, s, cols, s).mean((1, 3)) / 255.0
        return a[::-1]                                          # row 0 = south

    def lines(ls, width_m, s=S):
        im = Image.new("L", (cols * s, rows * s), 0)
        d = ImageDraw.Draw(im)
        wpx = max(1, int(round(width_m / mpp * s)))
        for l in ls:
            q = [px(p, s) for p in l]
            if len(q) > 1:
                d.line(q, fill=255, width=wpx, joint="curve")
                if wpx > 2:
                    r = wpx / 2
                    for x, y in q:
                        d.ellipse((x - r, y - r, x + r, y + r), fill=255)
        a = np.asarray(im, np.float32).reshape(rows, s, cols, s).mean((1, 3)) / 255.0
        return a[::-1]

    def centre(ls):
        """One-stud-wide line along each centre line (keeps every road joined up)."""
        im = Image.new("L", (cols, rows), 0)
        d = ImageDraw.Draw(im)
        for l in ls:
            q = [px(p, 1) for p in l]
            if len(q) > 1:
                d.line(q, fill=255, width=1)
        return np.asarray(im)[::-1] > 0

    cls = np.full((rows, cols), "", object)
    # fields from the satellite picture
    s2 = np.load(S2).astype(np.float32)
    E = e0 + (np.arange(cols) + 0.5) * mpp
    N = n0 + (np.arange(rows) + 0.5) * mpp
    rgb = np.zeros((rows, cols, 3), np.float32)
    k = max(1, int(round(mpp / S2_RES)))
    for j, n in enumerate(N):
        for i, e in enumerate(E):
            c0 = int((e - S2_X0) / S2_RES) - k // 2
            r0 = int((S2_Y1 - n) / S2_RES) - k // 2
            rgb[j, i] = s2[:, r0:r0 + k + 0, c0:c0 + k].reshape(3, -1).mean(1) if k > 1 else s2[:, r0, c0]
    anchors = np.array([a for a, _ in FIELD_ANCHORS], np.float32)
    d2 = ((rgb[:, :, None, :] - anchors[None, None]) ** 2).sum(-1)
    fld = np.array([n for _, n in FIELD_ANCHORS], object)[d2.argmin(-1)]
    fld = mode_filter(fld, 2 if detail else 1, keep=("hedge",) if not detail else ())
    if detail:                                       # close-ups: no hedge speckle, the satellite is too coarse
        fld[fld == "hedge"] = "field_green"
    cls[:] = fld

    # land use from OpenStreetMap, in a sensible order (later wins)
    order = ["garden", "park", "wood", "churchyard", "paved", "the_green", "water"]
    osm_cov = {k_: np.zeros((rows, cols)) for k_ in order}
    for kind, tags, pts in data["osm"]:
        if kind != "area":
            continue
        c = osm_class(tags)
        if c in osm_cov:
            osm_cov[c] = np.maximum(osm_cov[c], cover([pts]))
    wood = np.maximum(cover([r for _, rs in data["woods"] for r in rs]), osm_cov["wood"])
    bld = cover([r for _, rs in data["buildings"] for r in rs])
    near = np.zeros_like(bld)                       # buildings close by: gardens round houses
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            near = np.maximum(near, np.roll(np.roll(bld, dj, 0), di, 1))
    gard = (osm_cov["garden"] > 0.5) | (near > (0.25 if not detail else 0.05))
    cls[gard] = "garden"
    cls[osm_cov["park"] > 0.5] = "park"
    cls[wood > 0.5] = "wood"
    cls[osm_cov["churchyard"] > 0.5] = "churchyard"
    cls[osm_cov["paved"] > 0.5] = "paved"
    cls[osm_cov["the_green"] > 0.45] = "the_green"

    water = np.maximum(cover([r for _, rs in data["water"] for r in rs]), osm_cov["water"])
    river = [l for k_, ls in data["rivers"] if k_ == "river" for l in ls]
    stream = [l for k_, ls in data["rivers"] if k_ == "stream" for l in ls]
    cls[water > 0.4] = "water"
    cls[centre(river) | centre(stream)] = "water"
    if detail:
        cls[(lines(river, 8.0) > 0.3) | (lines(stream, 3.0) > 0.3)] = "water"

    # buildings (whole studs mostly under a roof), churches, pubs and shops
    cls[bld > (0.45 if not detail else 0.5)] = "building"
    if detail:
        for kind, tags, pts in data["osm"]:
            special = "church" if tags.get("amenity") == "place_of_worship" else None
            if kind == "area" and special:
                cls[cover([pts]) > 0.3] = special
        # a pub or shop is a point: colour the building it stands in
        for kind, tags, p in data["osm"]:
            if kind != "poi":
                continue
            special = "pub" if tags.get("amenity") == "pub" else "shop"
            for _, rs in data["buildings"]:
                for ring in rs:
                    if point_in(p, ring):
                        m = cover([ring]) > 0.3
                        if not m.any():
                            m = cover([ring]) > 0.1
                        cls[m] = special

    # roads last, smallest first so the bigger ones win at junctions
    for rc in ("street", "minor", "b_road", "a_road"):
        ls = [l for c, rs in data["roads"] if ROAD_CLASS.get(c) == rc for l in rs]
        if not ls:
            continue
        if not detail and rc == "street":
            ls = [l for c, rs in data["roads"] if c == "Local Road" for l in rs]
        m = centre(ls)
        if detail:
            m |= lines(ls, ROAD_WIDTH[rc]) > 0.4
        cls[m] = rc
    return cls


def point_in(p, ring):
    x, y = p
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
            inside = not inside
    return inside


def mode_filter(a, r, keep=()):
    """Most common value in a (2r+1) square round each stud: fields become even patches. Values in `keep`
    (hedges) are left alone where they are and don't spread."""
    out = a.copy()
    rows, cols = a.shape
    for j in range(rows):
        for i in range(cols):
            if a[j, i] in keep:
                continue
            win = a[max(0, j - r):j + r + 1, max(0, i - r):i + r + 1].ravel()
            vals, cnt = np.unique([v for v in win if v not in keep] or [a[j, i]], return_counts=True)
            if cnt.max() > (cnt[list(vals).index(a[j, i])] if a[j, i] in vals else 0):
                out[j, i] = vals[cnt.argmax()]
    return out


def outline(cls, c0, r0, cols, rows, name):
    for i in range(c0, c0 + cols):
        for j in (r0, r0 + rows - 1):
            if 0 <= i < cls.shape[1] and 0 <= j < cls.shape[0]:
                cls[j, i] = name
    for j in range(r0, r0 + rows):
        for i in (c0, c0 + cols - 1):
            if 0 <= i < cls.shape[1] and 0 <= j < cls.shape[0]:
                cls[j, i] = name


def text_width(t):
    return sum(len(FONT[c][0]) + 1 for c in t) - 1


def main():
    pic = np.full((H, W), "strip", object)
    pad = 400
    allb = [min(a[5] - a[3] * a[7] / 2 for a in AREAS) - pad, min(a[6] - a[4] * a[7] / 2 for a in AREAS) - pad,
            max(a[5] + a[3] * a[7] / 2 for a in AREAS) + pad, max(a[6] + a[4] * a[7] / 2 for a in AREAS) + pad]
    data = load(allb)
    print("data: %d roads, %d buildings, %d woods, %d water, %d osm" % tuple(len(data[k]) for k in
          ("roads", "buildings", "woods", "water", "osm")))
    main_area = AREAS[0]
    for name, c0, r0, cols, rows, ce, cn, mpp in AREAS:
        cls = render_area(data, cols, rows, ce, cn, mpp, detail=name != "main")
        pic[r0:r0 + rows, c0:c0 + cols] = cls
        print(name, {k: int((cls == k).sum()) for k in sorted(set(cls.ravel()))})
    # where the close-ups are, drawn on the main map
    _, mc0, mr0, mcols, mrows, mce, mcn, mmpp = main_area
    for name, c0, r0, cols, rows, ce, cn, mpp in AREAS[1:]:
        w, h = cols * mpp / mmpp, rows * mpp / mmpp
        x = mc0 + (ce - mce) / mmpp + mcols / 2 - w / 2
        y = mr0 + (cn - mcn) / mmpp + mrows / 2 - h / 2
        outline(pic, int(round(x)) - 1, int(round(y)) - 1, int(round(w)) + 2, int(round(h)) + 2, "inset")
    # titles
    for text, c0, cols, r0 in TITLES:
        x = c0 + (cols - text_width(text)) // 2
        for ch in text:
            for dy, line in enumerate(FONT[ch]):
                for dx, b in enumerate(line):
                    if b == "1":
                        pic[r0 + 6 - dy, x + dx] = "text"
            x += len(FONT[ch][0]) + 1
        for i in range(c0 + 2, c0 + cols - 2):      # orange line along the top of each title strip
            pic[r0 + STRIP - 1, i] = "accent"
    # north arrow at the right of the main strip
    arrow = ["010", "111", "010", "010", "010"]
    for dy, line in enumerate(arrow):
        for dx, b in enumerate(line):
            if b == "1":
                pic[6 - dy, 91 + dx] = "text"
    for dy, line in enumerate(FONT["N"]):
        for dx, b in enumerate(line):
            if b == "1":
                pic[6 - dy, 86 + dx] = "text"

    keys = sorted(set(pic.ravel()))
    out = {"w": W, "h": H, "key": {k: list(KEY[k]) for k in keys},
           "rows": [" ".join(pic[j]) for j in range(H)],
           "areas": [{"name": a[0], "col": a[1], "row": a[2], "cols": a[3], "rows": a[4], "east": a[5],
                      "north": a[6], "m_per_stud": a[7]} for a in AREAS]}
    with open(os.path.join(HERE, "map.json"), "w") as fh:
        json.dump(out, fh, separators=(",", ":"))
    # a quick flat picture to look at
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "scripts"))
    from lego import ldraw
    cols_ = ldraw.colours()
    img = np.zeros((H, W, 3), np.uint8)
    for j in range(H):
        for i in range(W):
            h = cols_[KEY[pic[j, i]][0]]["hex"].lstrip("#")
            img[H - 1 - j, i] = [int(h[t:t + 2], 16) for t in (0, 2, 4)]
    Image.fromarray(img).resize((W * 6, H * 6), Image.NEAREST).save(os.path.join(HERE, "map-plan.png"))
    print("wrote map.json and map-plan.png;", {k: int((pic == k).sum()) for k in keys})


def fetch_s2():
    """Sentinel-2 true colour for the area (7 July 2023, almost no cloud), on the British National Grid at 4 m."""
    import requests, rasterio
    from rasterio.warp import reproject, Resampling
    from rasterio.transform import from_origin
    poly = {"type": "Polygon", "coordinates": [[[0.674, 51.920], [0.722, 51.920], [0.722, 51.948],
                                                [0.674, 51.948], [0.674, 51.920]]]}
    q = {"collections": ["sentinel-2-l2a"], "intersects": poly, "datetime": "2023-07-07T00:00:00Z/2023-07-07T23:59:59Z",
         "limit": 10}
    items = requests.post("https://earth-search.aws.element84.com/v1/search", json=q, timeout=60).json()["features"]
    it = next(i for i in items if "31UCT" in i["id"])
    w, h = int((586500 - S2_X0) / S2_RES), int((S2_Y1 - 228400) / S2_RES)
    out = np.zeros((3, h, w), np.uint8)
    with rasterio.open(it["assets"]["visual"]["href"]) as src:
        for b in range(3):
            reproject(rasterio.band(src, b + 1), out[b], dst_transform=from_origin(S2_X0, S2_Y1, S2_RES, S2_RES),
                      dst_crs="EPSG:27700", resampling=Resampling.bilinear)
    os.makedirs(UK, exist_ok=True)
    np.save(S2, out)
    print("saved", S2)


if __name__ == "__main__":
    if "--fetch-s2" in sys.argv:
        fetch_s2()
    main()
