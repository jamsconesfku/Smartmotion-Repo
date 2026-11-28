"""Rough build checks for a kit Model.

- every part exists in the LDraw library and is not a "moved" placeholder
- parts do not overlap (oriented boxes from each part's shape, studs ignored,
  pins/axles/bushes ignored because they sit inside holes)
- every part touches another part, and the whole model is one piece

These checks catch most placement mistakes. They do not prove the model is
strong or that every connection clicks: BrickLink Studio's stability check is
the next step.
"""
import numpy as np
from . import ldraw
from .kit import C

CONNECTOR_WORDS = ("Technic Pin", "Technic Axle", "Technic Bush", "Technic Ball Joint", "Technic Towball")

# Parts whose bounding box is a poor fit: list of boxes in LDraw part coordinates (min, max).
COMPOUND = {
    "40918-f1.dat": [((-19, -19, 6), (19, 19, 238)), ((-10, 10, -19), (10, 30, 10)),
                     ((-10, -10, 238), (10, 10, 279))],
    "40918-f2.dat": [((-19, -19, 6), (19, 19, 238)), ((-10, 10, -19), (10, 30, 10)),
                     ((-10, -10, 238), (10, 10, 439))],
    "6536.dat": [((-10, -9, -10), (10, 9, 10)), ((-10, 11, -10), (10, 29, 10))],
    "60484.dat": [((-29, -10, -9), (29, 10, 9)), ((-9, -10, 9), (9, 10, 49))],
    "2476a.dat": [((-20, 0, -20), (20, 8, 20))],
    "2476b.dat": [((-20, 0, -20), (20, 8, 20))],
}


# parts made to fit into each other (one goes inside the other)
FITS = {frozenset(("4592.dat", "4593.dat"))}


def is_connector(pid):
    h = ldraw.header(pid)
    t = (h or {}).get("title", "")
    if "Joiner" in t or "Connector" in t:
        return False                     # axle joiners are holders with holes, not pins
    return t.startswith(CONNECTOR_WORDS) or "Pin" in t.split(" ")[:3]


def boxes(pid):
    if pid in COMPOUND:
        return [(np.array(a, float), np.array(b, float)) for a, b in COMPOUND[pid]]
    bb = ldraw.bbox(pid)
    if bb is None:
        return []
    lo, hi = bb[0].astype(float).copy(), bb[1].astype(float).copy()
    if abs(lo[1] + 4) < 0.6:           # studs on top (LDraw -Y): ignore them
        lo[1] = 0.0
    title = (ldraw.header(pid) or {}).get("title", "")
    if " Round" in title or title.startswith(("Cone", "Dish")):
        # round parts: use the square that fits inside the circle, so round parts may sit at any angle
        c = (lo + hi) / 2
        for k in (0, 2):
            h = (hi[k] - lo[k]) / 2 * 0.71
            lo[k], hi[k] = c[k] - h, c[k] + h
    return [(lo, hi)]


def obbs(placed, shrink=1.0):
    """[(part index, centre, axes(3x3 columns), half extents)] in the kit frame."""
    out = []
    for i, (pid, c, pos, rot, _) in enumerate(placed):
        M = rot @ C.T                      # LDraw local -> kit world rotation
        for lo, hi in boxes(pid):
            half = (hi - lo) / 2 - shrink
            if np.any(half <= 0):
                continue
            ctr = M @ ((lo + hi) / 2) + pos
            out.append((i, ctr, M, half))
    return out


def _overlap(a, b):
    """Separating-axis test for two oriented boxes; returns penetration depth (<=0: apart)."""
    _, ca, A, ha = a
    _, cb, B, hb = b
    t = cb - ca
    best = 1e9
    axes_ = [A[:, k] for k in range(3)] + [B[:, k] for k in range(3)]
    for i in range(3):
        for j in range(3):
            v = np.cross(A[:, i], B[:, j])
            n = np.linalg.norm(v)
            if n > 1e-6:
                axes_.append(v / n)
    for L in axes_:
        ra = sum(ha[k] * abs(A[:, k] @ L) for k in range(3))
        rb = sum(hb[k] * abs(B[:, k] @ L) for k in range(3))
        d = ra + rb - abs(t @ L)
        if d <= 0:
            return d
        best = min(best, d)
    return best


def run(model):
    placed = list(model.walk())
    report = {"parts": len(placed), "missing": [], "moved": [], "overlaps": [], "loose": [], "pieces": 0}
    for pid, *_ in placed:
        h = ldraw.header(pid)
        if h is None:
            if pid not in report["missing"]:
                report["missing"].append(pid)
        elif h["title"].startswith("~Moved") and pid not in report["moved"]:
            report["moved"].append(pid)
    conn = [is_connector(p[0]) for p in placed]
    solid = obbs(placed, 1.0)
    touch = obbs(placed, -1.5)       # grown boxes for "touches something"

    def aabb(o):
        _, c, M, h = o
        r = np.abs(M) @ h
        return c - r, c + r

    def pairs(boxes_):
        bb = [aabb(o) for o in boxes_]
        order = np.argsort([b[0][0] for b in bb])
        for ii in range(len(order)):
            a = order[ii]
            for jj in range(ii + 1, len(order)):
                b = order[jj]
                if bb[b][0][0] > bb[a][1][0]:
                    break
                if np.all(bb[a][0] <= bb[b][1]) and np.all(bb[b][0] <= bb[a][1]):
                    yield boxes_[a], boxes_[b]

    seen = set()
    for a, b in pairs(solid):
        i, j = a[0], b[0]
        if i == j or conn[i] or conn[j] or frozenset((placed[i][0], placed[j][0])) in FITS:
            continue
        d = _overlap(a, b)
        if d > 0.5 and (min(i, j), max(i, j)) not in seen:
            seen.add((min(i, j), max(i, j)))
            report["overlaps"].append({"a": placed[i][0], "b": placed[j][0], "depth": round(float(d), 1),
                                       "at": [round(float(v)) for v in (a[1] + b[1]) / 2]})
    # connectivity
    parent = list(range(len(placed)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    touched = [False] * len(placed)
    for a, b in pairs(touch):
        i, j = a[0], b[0]
        if i != j and _overlap(a, b) > 0:
            touched[i] = touched[j] = True
            parent[find(i)] = find(j)
    for i, t in enumerate(touched):
        if not t:
            report["loose"].append({"part": placed[i][0], "at": [round(float(v)) for v in placed[i][2]]})
    groups = {}
    for i in range(len(placed)):
        groups.setdefault(find(i), []).append(i)
    report["pieces"] = len(groups)
    if len(groups) > 1:
        big = sorted(groups.values(), key=len, reverse=True)
        report["separate_groups"] = [{"parts": len(g), "example": placed[g[0]][0],
                                      "at": [round(float(v)) for v in placed[g[0]][2]]} for g in big[1:8]]
    return report


# ---------------------------------------------------------------------------
# Connection check: is every part really held by studs, pins or axles?
SYSTEM_WORDS = ("Brick", "Plate", "Tile", "Slope", "Panel", "Wedge", "Technic Brick", "Technic Plate", "Cone",
                "Hinge Control Stick Base", "Bracket", "Arch", "Turntable", "Dish")
BOTTOM = {"2476a.dat": 8.0, "2476b.dat": 8.0}          # parts whose underside isn't the bottom of their box


def _title(pid):
    return (ldraw.header(pid) or {}).get("title", "").lstrip("~=_")


def _is_system(pid):
    t = _title(pid)
    return t.startswith(SYSTEM_WORDS) and not t.startswith("Technic Panel")


def _segment(pid):
    """Pins and axles lie along LDraw x: (centre offset, half length) along x."""
    lo, hi = ldraw.bbox(pid)
    return (lo[0] + hi[0]) / 2, (hi[0] - lo[0]) / 2


def connections(model):
    """Returns a report: illegal stud placements, parts held by nothing, connectors in fewer than two parts,
    pins in cross-shaped axle holes, and how many separate pieces the model falls into."""
    placed = list(model.walk())
    n = len(placed)
    conn = [is_connector(p[0]) for p in placed]
    W = [rot @ C.T for _, _, _, rot, _ in placed]
    studs, recs, holes, pins = [], [], [], []      # world features with owner index
    foot = {}
    for i, (pid, c, pos, rot, _) in enumerate(placed):
        f = ldraw.features(pid)
        M = W[i]
        for sp, up in f["studs"]:
            studs.append((i, M @ sp + pos, M @ up))
        for hp, ax, k in f["holes"]:
            holes.append((i, M @ hp + pos, M @ ax, k))
        if not conn[i]:
            for pp, ax in f["pins"]:
                pins.append((i, M @ pp + pos, M @ ax, 20.0, "pin"))
        if conn[i] and not _title(pid).startswith("Technic Bush"):
            off, half = _segment(pid)
            ax = M @ np.array([1.0, 0, 0])
            kind = "axle" if _title(pid).startswith("Technic Axle") and "Pin" not in _title(pid) else (
                "axlepin" if "Axle Pin" in _title(pid) else "pin")
            pins.append((i, M @ np.array([off, 0, 0]) + pos, ax, half, kind))
        elif _is_system(pid):
            lo, hi = (np.array(v, float) for v in ldraw.bbox(pid))
            yb = BOTTOM.get(pid, hi[1])
            up = M @ np.array([0, -1.0, 0])
            xs = np.arange(lo[0] + 10, hi[0] - 9.9, 20) if hi[0] - lo[0] >= 19 else np.array([(lo[0] + hi[0]) / 2])
            zs = np.arange(lo[2] + 10, hi[2] - 9.9, 20) if hi[2] - lo[2] >= 19 else np.array([(lo[2] + hi[2]) / 2])
            for x in xs:
                for z in zs:
                    recs.append((i, M @ np.array([x, yb, z]) + pos, up))
            foot[i] = (lo, hi, yb, up)

    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[x]
            x = parent[x]
        return x

    def join(a, b):
        parent[find(a)] = find(b)

    held = [0] * n
    grid = {}
    for k, (i, p, up) in enumerate(studs):
        grid.setdefault(tuple(np.round(p / 5).astype(int)), []).append(k)

    def near_studs(p, r=1):
        c = np.round(p / 5).astype(int)
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    yield from grid.get((c[0] + dx, c[1] + dy, c[2] + dz), [])

    for i, p, up in recs:
        for k in near_studs(p):
            j, sp, sup = studs[k]
            if j != i and np.linalg.norm(sp - p) < 0.6 and sup @ up > 0.99:
                held[i] += 1; held[j] += 1; join(i, j)
    # studs pressing into a part's underside off the grid (wrong place or wrong angle)
    rep = {"illegal": [], "unheld": [], "half_pins": [], "pin_in_axle_hole": [], "duplicates": [], "pieces": 0}
    seen_parts = {}
    for i, (pid, c, pos, rot, _) in enumerate(placed):
        key = (pid, tuple(np.round(pos, 1)), tuple(np.round(W[i], 3).reshape(-1)))
        if key in seen_parts:
            rep["duplicates"].append({"part": pid, "at": [round(float(v)) for v in pos]})
        seen_parts[key] = i
    for i, (lo, hi, yb, up) in foot.items():
        Mi, posi = W[i], placed[i][2]
        Minv = Mi.T
        mine = [p for ii, p, _ in recs if ii == i]
        for k in range(len(studs)):
            pass
        # candidate studs near the part's bottom plane
        centre = Mi @ np.array([(lo[0] + hi[0]) / 2, yb, (lo[2] + hi[2]) / 2]) + posi
        rad = np.hypot(hi[0] - lo[0], hi[2] - lo[2]) / 2 + 5
        cidx = tuple(np.round(centre / 5).astype(int))
        r = int(rad / 5) + 2
        seen = set()
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    for k in grid.get((cidx[0] + dx, cidx[1] + dy, cidx[2] + dz), []):
                        if k in seen:
                            continue
                        seen.add(k)
                        j, sp, sup = studs[k]
                        if j == i or abs(sup @ up) < 0.99:
                            continue
                        local = Minv @ (sp - posi)
                        if abs(local[1] - yb) > 2 or not (lo[0] + 3 < local[0] < hi[0] - 3 and lo[2] + 3 < local[2] < hi[2] - 3):
                            continue
                        if sup @ up < 0:          # stud pointing the other way: not under this part
                            continue
                        if not any(np.linalg.norm(sp - q) < 0.6 for q in mine):
                            rep["illegal"].append({"part": placed[i][0], "on": placed[j][0],
                                                   "at": [round(float(v)) for v in sp]})
    # pins and axles in holes
    for i, p, ax, half, kind in pins:
        owners = set()
        for j, hp, hax, hk in holes:
            if j == i or abs(hax @ ax) < 0.995:
                continue
            d = hp - p
            along = d @ ax
            if abs(along) > half + 1:
                continue
            if np.linalg.norm(d - along * ax) > 1.0:
                continue
            owners.add(j)
            if kind == "pin" and hk == "axle" and not conn[j]:
                rep["pin_in_axle_hole"].append({"pin": placed[i][0], "part": placed[j][0],
                                                "at": [round(float(v)) for v in hp]})
        for j in owners:
            held[i] += 1; held[j] += 1; join(i, j)
        if conn[i] and len(owners) < 2:
            rep["half_pins"].append({"part": placed[i][0], "holes": len(owners), "at": [round(float(v)) for v in p]})
    for a_, b_ in ((i, j) for i in range(n) for j in range(i + 1, n)
                   if frozenset((placed[i][0], placed[j][0])) in FITS
                   and np.linalg.norm(placed[i][2] - placed[j][2]) < 30):
        held[a_] += 1; held[b_] += 1; join(a_, b_)
    for i in range(n):
        if held[i] == 0:
            rep["unheld"].append({"part": placed[i][0], "at": [round(float(v)) for v in placed[i][2]]})
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    rep["pieces"] = len(groups)
    big = sorted(groups.values(), key=len, reverse=True)
    rep["groups"] = [{"parts": len(g), "example": placed[g[0]][0], "at": [round(float(v)) for v in placed[g[0]][2]]}
                     for g in big[1:10]]
    rep["component"] = [find(i) for i in range(n)]
    rep["loose_positions"] = [[float(v) for v in placed[i][2]] for g in big[1:] for i in g]
    # de-duplicate
    for k in ("illegal", "pin_in_axle_hole", "half_pins", "unheld"):
        uniq, keys = [], set()
        for e in rep[k]:
            key = (e.get("part", e.get("pin")), tuple(e["at"]))
            if key not in keys:
                keys.add(key); uniq.append(e)
        rep[k] = uniq
    return rep
