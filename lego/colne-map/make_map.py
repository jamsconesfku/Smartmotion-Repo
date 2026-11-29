#!/usr/bin/env python3
"""Make the map of Colne Engaine for the LEGO set LG-004 (v2: the village in 3D) from real map data.

    python3 -I lego/colne-map/make_map.py             # writes lego/colne-map/map.json and map-plan.png
    python3 -I lego/colne-map/make_map.py --fetch-s2  # first fetch the satellite picture (needs rasterio)

The ground is 112 x 176 studs at 8.4 m per stud (about 0.94 x 1.48 km): the village round the green,
Pebmarsh Road to the north-west and Station Road to the south, with a title strip at the bottom. Every
building also goes into map.json as a list of studs, with its kind and colours, so model.py can stand it
up as a little block on the map.

Data (downloaded once, kept outside the repo):
  ~/ukdata/oml/...           OS OpenMap Local, TL square (roads, buildings, woods, water). Open Government Licence.
                             The same download scripts/build_roads.py uses.
  ~/osmdata/colne.osm        OpenStreetMap: village green, churchyard, church, pub, shop, streams (ODbL).
                             curl "https://api.openstreetmap.org/api/0.6/map?bbox=0.672,51.918,0.722,51.950"
  ~/ukdata/engaine_s2.npy    Sentinel-2 true colour, 7 July 2023 (Copernicus), on the British National Grid
                             at 4 m: the colour of each field.
Needs: pip install pyshp pyproj numpy pillow (rasterio and requests for --fetch-s2).
"""
import glob, json, math, os, sys, zlib
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
UK = os.path.expanduser("~/ukdata")
OSM = os.path.expanduser("~/osmdata/colne.osm")
S2 = os.path.join(UK, "engaine_s2.npy")
S2_X0, S2_X1, S2_Y0, S2_Y1, S2_RES = 584000, 586000, 229400, 231600, 4.0   # satellite grid (BNG metres)

W, H = 112, 176                                      # the whole picture, studs (7 x 11 panels of 16 x 16)
STRIP = 8                                            # title strip rows at the bottom
MPP = 8.4                                            # metres per stud
CENTRE = (584830, 230475)                            # BNG east, north of the middle of the map (above the strip)
TITLE = "COLNE ENGAINE"

# Ground colours: key -> (LDraw colour, "plate" (studs: things that grow) or "tile" (smooth: made or water))
KEY = {
    "minor": (72, "tile"), "street": (71, "tile"), "water": (322, "tile"), "the_green": (27, "tile"),
    "paved": (71, "tile"), "churchyard": (378, "plate"), "garden": (10, "plate"), "park": (10, "plate"),
    "wood": (288, "plate"), "field_green": (2, "plate"), "field_bright": (10, "plate"),
    "field_olive": (330, "plate"), "field_tan": (19, "plate"), "field_dtan": (28, "plate"),
    "field_brown": (84, "plate"), "hedge": (288, "plate"), "under": (10, "plate"),
    "strip": (272, "tile"), "text": (15, "tile"), "accent": (25, "tile"),
}
# Sentinel-2 colours (as the 8-bit true-colour picture shows them) -> field colour
FIELD_ANCHORS = [
    ((38, 62, 30), "hedge"), ((55, 85, 40), "field_green"), ((80, 110, 50), "field_bright"),
    ((105, 105, 60), "field_olive"), ((150, 135, 95), "field_tan"), ((120, 100, 75), "field_dtan"),
    ((105, 80, 62), "field_brown"),
]
# Buildings: walls and roofs (LDraw colours). Houses get one of these each, picked from their position
# so a rebuild gives the same village.
HOUSE_WALLS = [15, 19, 15, 19, 15]                   # white render and cream/tan brick
HOUSE_ROOFS = [320, 70, 72, 320, 70]                 # old red tiles, brown tiles, slate
BUILDINGS = {   # kind -> walls, roof, bricks high
    "house": (None, None, 1), "big": (72, 71, 1), "church": (71, 72, 2),
    "pub": (15, 5, 1), "shop": (15, 3, 1),
}
CHURCH_TOWER = 3                                     # bricks high

FONT = {  # 3 x 5 letters (N is 4 wide), rows top to bottom
    "A": ["111", "101", "111", "101", "101"], "C": ["111", "100", "100", "100", "111"],
    "E": ["111", "100", "110", "100", "111"], "G": ["111", "100", "101", "101", "111"],
    "I": ["111", "010", "010", "010", "111"], "L": ["100", "100", "100", "100", "111"],
    "N": ["1001", "1101", "1011", "1001", "1001"], "O": ["111", "101", "101", "101", "111"],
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


# ---------------------------------------------------------------- drawing the map
ROAD_CLASS = {"Minor Road": "minor", "B Road": "minor", "A Road": "minor", "Local Road": "street",
              "Local Access Road": "street"}


class Grid:
    """Stud grid of the map area: row 0 at the south, supersampled S x S for coverage."""
    S = 8

    def __init__(self, cols, rows, ce, cn, mpp):
        self.cols, self.rows, self.mpp = cols, rows, mpp
        self.e0, self.n0 = ce - cols * mpp / 2, cn - rows * mpp / 2

    def px(self, p, s=None):
        s = s or self.S
        return ((p[0] - self.e0) / self.mpp * s, (self.rows * s) - (p[1] - self.n0) / self.mpp * s)

    def cover(self, polys):
        s = self.S
        im = Image.new("L", (self.cols * s, self.rows * s), 0)
        d = ImageDraw.Draw(im)
        for ring in polys:
            if len(ring) > 2:
                d.polygon([self.px(p) for p in ring], fill=255)
        a = np.asarray(im, np.float32).reshape(self.rows, s, self.cols, s).mean((1, 3)) / 255.0
        return a[::-1]                                          # row 0 = south

    def centre(self, ls):
        """One-stud-wide line along each centre line (keeps every road joined up)."""
        im = Image.new("L", (self.cols, self.rows), 0)
        d = ImageDraw.Draw(im)
        for l in ls:
            q = [self.px(p, 1) for p in l]
            if len(q) > 1:
                d.line(q, fill=255, width=1)
        return np.asarray(im)[::-1] > 0


def ring_area(ring):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]))) / 2


def render(data, g):
    """Ground classes for each stud, and the buildings as lists of studs."""
    cols, rows = g.cols, g.rows
    cls = np.full((rows, cols), "", object)
    # fields from the satellite picture (mean over each stud)
    s2 = np.load(S2).astype(np.float32)
    rgb = np.zeros((rows, cols, 3), np.float32)
    k = max(1, int(round(g.mpp / S2_RES)))
    for j in range(rows):
        n = g.n0 + (j + 0.5) * g.mpp
        for i in range(cols):
            e = g.e0 + (i + 0.5) * g.mpp
            c0 = int((e - S2_X0) / S2_RES) - k // 2
            r0 = int((S2_Y1 - n) / S2_RES) - k // 2
            rgb[j, i] = s2[:, r0:r0 + k, c0:c0 + k].reshape(3, -1).mean(1)
    anchors = np.array([a for a, _ in FIELD_ANCHORS], np.float32)
    d2 = ((rgb[:, :, None, :] - anchors[None, None]) ** 2).sum(-1)
    fld = np.array([n for _, n in FIELD_ANCHORS], object)[d2.argmin(-1)]
    fld = mode_filter(fld, 1, keep=("hedge",))
    # dark green from the satellite is a hedge or tree belt only where it is thin: a wide dark patch is a dark
    # crop (real woods come from the OS and OpenStreetMap below)
    from scipy import ndimage
    hedge = fld == "hedge"
    core = ndimage.binary_erosion(hedge, np.ones((3, 3)))
    lab, n = ndimage.label(hedge, np.ones((3, 3)))
    for k_ in range(1, n + 1):
        comp = lab == k_
        if (core & comp).sum() > 3:
            fld[comp] = "field_green"
    cls[:] = fld

    osm_cov = {k_: np.zeros((rows, cols)) for k_ in ("garden", "park", "wood", "churchyard", "paved", "the_green",
                                                      "water")}
    for kind, tags, pts in data["osm"]:
        c = osm_class(tags) if kind == "area" else None
        if c in osm_cov:
            osm_cov[c] = np.maximum(osm_cov[c], g.cover([pts]))
    wood = np.maximum(g.cover([r for _, rs in data["woods"] for r in rs]), osm_cov["wood"])
    bld = g.cover([r for _, rs in data["buildings"] for r in rs])
    near = np.zeros_like(bld)                       # buildings close by: gardens round houses
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            near = np.maximum(near, np.roll(np.roll(bld, dj, 0), di, 1))
    cls[(osm_cov["garden"] > 0.5) | (near > 0.2)] = "garden"
    cls[osm_cov["park"] > 0.5] = "park"
    cls[wood > 0.5] = "wood"
    cls[osm_cov["churchyard"] > 0.5] = "churchyard"
    cls[osm_cov["paved"] > 0.5] = "paved"
    cls[osm_cov["the_green"] > 0.35] = "the_green"
    water = np.maximum(g.cover([r for _, rs in data["water"] for r in rs]), osm_cov["water"])
    cls[water > 0.4] = "water"
    cls[g.centre([l for _, ls in data["rivers"] for l in ls])] = "water"

    # roads, the smaller first so the bigger win at junctions
    road = np.zeros((rows, cols), bool)
    for rc in ("street", "minor"):
        m = g.centre([l for c, rs in data["roads"] if ROAD_CLASS.get(c) == rc for l in rs])
        cls[m] = rc
        road |= m

    # buildings: each stud goes to the building that covers most of it
    churches = [pts for kind, tags, pts in data["osm"] if kind == "area" and tags.get("amenity") == "place_of_worship"]
    pois = [("pub" if tags.get("amenity") == "pub" else "shop", p) for kind, tags, p in data["osm"] if kind == "poi"]
    best = np.zeros((rows, cols))
    owner = np.full((rows, cols), -1)
    blds = []
    for _, rs in data["buildings"]:
        ring = rs[0]
        area = ring_area(ring)
        if area < 20:
            continue
        cx, cy = np.mean([p[0] for p in ring]), np.mean([p[1] for p in ring])
        if not (g.e0 < cx < g.e0 + cols * g.mpp and g.n0 < cy < g.n0 + rows * g.mpp):
            continue
        cov = g.cover([ring])
        if cov.max() < 0.3 and area < 45:          # sheds and garages smaller than half a stud
            continue
        sel = cov >= 0.3
        if not sel.any():
            sel = cov == cov.max()
        n = len(blds)
        take = sel & (cov > best) & ~road
        best[take] = cov[take]
        owner[take] = n
        kind = "big" if area > 300 else "house"
        if any(point_in((cx, cy), c) for c in churches):
            kind = "church"
        for k_, p in pois:
            if point_in(p, ring):
                kind = k_
        blds.append({"kind": kind, "area": round(area), "centre": [round(cx), round(cy)]})
    out = []
    for n, b in enumerate(blds):
        cells = [[int(i), int(j)] for j, i in zip(*np.nonzero(owner == n))]
        if not cells:
            continue
        walls, roof, high = BUILDINGS[b["kind"]]
        if b["kind"] == "house":
            h = zlib.crc32(("%d,%d" % tuple(b["centre"])).encode())
            walls, roof = HOUSE_WALLS[h % len(HOUSE_WALLS)], HOUSE_ROOFS[(h // 7) % len(HOUSE_ROOFS)]
        rec = {"kind": b["kind"], "cells": cells, "walls": walls, "roof": roof, "bricks": high}
        if b["kind"] == "church":                     # the tower at the west end
            west = min(c[0] for c in cells)
            rec["tower"] = [c for c in cells if c[0] == west][:1]
        out.append(rec)
        for i, j in cells:
            cls[j, i] = "under"
    return cls, out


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


def text_width(t):
    return sum(len(FONT[c][0]) + 1 for c in t) - 1


def put_text(pic, text, x, r0):
    for ch in text:
        for dy, line in enumerate(FONT[ch]):
            for dx, b in enumerate(line):
                if b == "1":
                    pic[r0 + 6 - dy, x + dx] = "text"
        x += len(FONT[ch][0]) + 1


def main():
    pic = np.full((H, W), "strip", object)
    g = Grid(W, H - STRIP, CENTRE[0], CENTRE[1], MPP)
    pad = 300
    data = load((g.e0 - pad, g.n0 - pad, g.e0 + W * MPP + pad, g.n0 + (H - STRIP) * MPP + pad))
    print("data: %d roads, %d buildings, %d woods, %d water, %d osm" % tuple(len(data[k]) for k in
          ("roads", "buildings", "woods", "water", "osm")))
    cls, blds = render(data, g)
    pic[STRIP:, :] = cls
    for b in blds:
        for c in b["cells"]:
            c[1] += STRIP
        if "tower" in b:
            for c in b["tower"]:
                if c not in b["cells"]:
                    c[1] += STRIP
    # title, an orange line above it and a north arrow
    tw = text_width(TITLE)
    put_text(pic, TITLE, (W - 8 - tw) // 2, 0)
    for i in range(2, W - 2):
        pic[STRIP - 1, i] = "accent"
    for dy, line in enumerate(["010", "111", "010", "010", "010"]):
        for dx, b in enumerate(line):
            if b == "1":
                pic[6 - dy, W - 6 + dx] = "text"
    put_text(pic, "N", W - 11, 0)

    keys = sorted(set(pic.ravel()))
    kinds = {}
    for b in blds:
        kinds[b["kind"]] = kinds.get(b["kind"], 0) + 1
    out = {"w": W, "h": H, "key": {k: list(KEY[k]) for k in keys},
           "rows": [" ".join(pic[j]) for j in range(H)], "buildings": blds,
           "area": {"east": CENTRE[0], "north": CENTRE[1], "m_per_stud": MPP, "map_rows": H - STRIP}}
    with open(os.path.join(HERE, "map.json"), "w") as fh:
        json.dump(out, fh, separators=(",", ":"))
    # a flat picture to look at: ground, buildings in their roof colour
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "scripts"))
    from lego import ldraw
    cols_ = ldraw.colours()
    hexrgb = lambda c: [int(cols_[c]["hex"][t:t + 2], 16) for t in (1, 3, 5)]
    img = np.zeros((H, W, 3), np.uint8)
    for j in range(H):
        for i in range(W):
            img[H - 1 - j, i] = hexrgb(KEY[pic[j, i]][0])
    for b in blds:
        for i, j in b["cells"]:
            img[H - 1 - j, i] = hexrgb(b["roof"])
    Image.fromarray(img).resize((W * 6, H * 6), Image.NEAREST).save(os.path.join(HERE, "map-plan.png"))
    print("wrote map.json and map-plan.png;", {k: int((pic == k).sum()) for k in keys})
    print("buildings:", kinds, "studs under buildings:", sum(len(b["cells"]) for b in blds))


def fetch_s2():
    """Sentinel-2 true colour for the area (7 July 2023, almost no cloud), on the British National Grid at 4 m."""
    import requests, rasterio
    from rasterio.warp import reproject, Resampling
    from rasterio.transform import from_origin
    from pyproj import Transformer
    t = Transformer.from_crs(27700, 4326, always_xy=True)
    ring = [list(t.transform(x, y)) for x, y in ((S2_X0, S2_Y0), (S2_X1, S2_Y0), (S2_X1, S2_Y1), (S2_X0, S2_Y1),
                                                 (S2_X0, S2_Y0))]
    q = {"collections": ["sentinel-2-l2a"], "intersects": {"type": "Polygon", "coordinates": [ring]},
         "datetime": "2023-07-07T00:00:00Z/2023-07-07T23:59:59Z", "limit": 10}
    items = requests.post("https://earth-search.aws.element84.com/v1/search", json=q, timeout=60).json()["features"]
    it = next(i for i in items if "31UCT" in i["id"])
    w, h = int((S2_X1 - S2_X0) / S2_RES), int((S2_Y1 - S2_Y0) / S2_RES)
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
