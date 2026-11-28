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
