"""Stiffness check: does the model hold its shape, or can parts of it still move?

check.connections() proves every part is attached to something. This goes further, joint by joint, the way a
builder thinks about it:
  - one stud, one round pin or a round pin through several parts on one line is a HINGE (it can turn);
  - an axle in a round hole is a SLIDING HINGE (it can turn and slide);
  - an axle in a cross-shaped (axle) hole is LOCKED;
  - two hinges between the same two parts on different lines lock them together.
Parts that are locked together are grouped into rigid blocks; then a small linear-algebra model of the blocks and
the hinges between them counts every way the model can still move (its "mechanisms") and names the parts that
move in each.

Usage: report = rigidity.analyse(model); rigidity.print_report(report)
"""
import math
import numpy as np

from . import ldraw
from .check import is_connector, _title, _is_system, _segment, BOTTOM
from .kit import C


def _kind(pid):
    t = _title(pid)
    if "Axle Pin" in t:
        return "axlepin"
    if t.startswith("Technic Axle") and "Pin" not in t and "Joiner" not in t and "Connector" not in t:
        return "axle"
    return "pin"


def joints(model):
    """Bodies (placed parts) and the joints between them: (a, b, type, point, axis) with type rev|cyl|rigid."""
    placed = list(model.walk())
    n = len(placed)
    W = [rot @ C.T for _, _, _, rot, _ in placed]
    conn = [is_connector(p[0]) for p in placed]
    studs, recs, holes, pins = [], [], [], []
    for i, (pid, c, pos, rot, _) in enumerate(placed):
        f = ldraw.features(pid)
        M = W[i]
        for sp, up in f["studs"]:
            studs.append((i, M @ sp + pos, M @ up))
        for hp, ax, k in f["holes"]:
            holes.append((i, M @ hp + pos, M @ ax, k))
        if conn[i] and not _title(pid).startswith("Technic Bush"):
            off, half = _segment(pid)
            pins.append((i, M @ np.array([off, 0, 0]) + pos, M @ np.array([1.0, 0, 0]), half, _kind(pid)))
        else:
            for pp, ax in f["pins"]:
                pins.append((i, M @ pp + pos, M @ ax, 20.0, "pin"))
            if _is_system(pid):
                lo, hi = (np.array(v, float) for v in ldraw.bbox(pid))
                yb = BOTTOM.get(pid, hi[1])
                up = M @ np.array([0, -1.0, 0])
                xs = np.arange(lo[0] + 10, hi[0] - 9.9, 20) if hi[0] - lo[0] >= 19 else [(lo[0] + hi[0]) / 2]
                zs = np.arange(lo[2] + 10, hi[2] - 9.9, 20) if hi[2] - lo[2] >= 19 else [(lo[2] + hi[2]) / 2]
                for x in xs:
                    for z in zs:
                        recs.append((i, M @ np.array([x, yb, z]) + pos, up))
    out = []
    grid = {}
    for k, (i, p, up) in enumerate(studs):
        grid.setdefault(tuple(np.round(p / 5).astype(int)), []).append(k)
    for i, p, up in recs:
        c = np.round(p / 5).astype(int)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for k in grid.get((c[0] + dx, c[1] + dy, c[2] + dz), []):
                        j, sp, sup = studs[k]
                        if j != i and np.linalg.norm(sp - p) < 0.6 and sup @ up > 0.99:
                            out.append((i, j, "rev", sp, up))
    hgrid = {}
    for k, (j, hp, hax, hk) in enumerate(holes):
        hgrid.setdefault(tuple(np.round(hp / 20).astype(int)), []).append(k)
    for i, p, ax, half, kind in pins:
        c = np.round(p / 20).astype(int)
        r = int(half / 20) + 2
        seen = set()
        found = []
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    for k in hgrid.get((c[0] + dx, c[1] + dy, c[2] + dz), []):
                        j, hp, hax, hk = holes[k]
                        if j == i or j in seen or abs(hax @ ax) < 0.995:
                            continue
                        d = hp - p
                        along = d @ ax
                        if abs(along) > half + 1 or np.linalg.norm(d - along * ax) > 1.0:
                            continue
                        seen.add(j)
                        if kind == "pin":
                            t = "rev"
                        elif hk == "axle":
                            t = "rigid"
                        else:
                            t = "cyl" if kind == "axle" else "rev"
                        found.append([j, t, p + along * ax, along])
        # a part on an axle in a round hole, sandwiched between two other parts on the same axle, can turn but
        # not slide
        for f in found:
            if f[1] == "cyl" and any(abs(g[3] - (f[3] - 20)) < 11 for g in found if g[0] != f[0]) and \
                    any(abs(g[3] - (f[3] + 20)) < 11 for g in found if g[0] != f[0]):
                f[1] = "rev"
        for j, t, q, _ in found:
            out.append((i, j, t, q, ax))
    return placed, conn, out


class UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.p[b] = a
            return True
        return False


def _same_line(j1, j2):
    (_, _, t1, p1, u1), (_, _, t2, p2, u2) = j1, j2
    if abs(u1 @ u2) < 0.999:
        return False
    d = p2 - p1
    return np.linalg.norm(d - (d @ u1) * u1) < 2.0


def _locks(j1, j2):
    """Do two hinge-type joints between the same two blocks lock them together?"""
    if _same_line(j1, j2):
        return False
    if j1[2] == "cyl" and j2[2] == "cyl" and abs(j1[4] @ j2[4]) > 0.999:
        return False                                   # two parallel sliding axles still slide
    return True


def _links(J, uf, pinblock):
    """Joints between blocks, with pins that are blocks of their own replaced by the hinge they pass on."""
    out, via = [], {}
    for a, b, t, p, u in J:
        A, B = uf.find(a), uf.find(b)
        if A == B:
            continue
        if not pinblock(A) and not pinblock(B):
            out.append((A, B, t, p, u))
        for P, O in ((A, B), (B, A)):
            if pinblock(P) and not pinblock(O):
                via.setdefault(P, []).append((O, t, p, u))
    for P, lst in via.items():
        for i in range(len(lst)):
            for k in range(i + 1, len(lst)):
                (X, t1, p1, u1), (Y, t2, p2, u2) = lst[i], lst[k]
                if X != Y:
                    out.append((X, Y, "cyl" if "cyl" in (t1, t2) else "rev", p2, u2))
    return out


def analyse(model, ground=None):
    placed, conn, J = joints(model)
    n = len(placed)
    uf = UF(n)
    for a, b, t, p, u in J:
        if t == "rigid":
            uf.union(a, b)

    def members():
        m = {}
        for i in range(n):
            m.setdefault(uf.find(i), []).append(i)
        return m
    changed = True
    while changed:
        changed = False
        mem = members()
        pinblock = lambda r: all(conn[i] for i in mem[r])
        pair = {}
        for A, B, t, p, u in _links(J, uf, pinblock):
            pair.setdefault((min(A, B), max(A, B)), []).append((A, B, t, p, u))
        for lst in pair.values():
            if any(_locks(lst[i], lst[k]) for i in range(len(lst)) for k in range(i + 1, len(lst))):
                if uf.union(lst[0][0], lst[0][1]):
                    changed = True
    mem = members()
    pinblock = lambda r: all(conn[i] for i in mem[r])
    real = {r: ids for r, ids in mem.items() if not pinblock(r)}
    links = _links(J, uf, pinblock)
    # ground: the biggest block (or the one holding part `ground`)
    order = sorted(real, key=lambda r: -len(real[r]))
    if not order:
        return {"blocks": 0, "mechanisms": 0, "groups": [], "spinners": [], "placed": placed, "real": real,
                "ground": None}
    g = uf.find(ground) if ground is not None else order[0]
    idx = {r: k for k, r in enumerate([r for r in order if r != g])}
    N = len(idx)
    rows = []
    sc = 0.01
    for A, B, t, p, u in links:
        p = p * sc
        u = u / np.linalg.norm(u)
        perp = np.linalg.svd(u[None])[2][1:]
        trans = list(np.eye(3)) if t in ("rev", "rigid") else list(perp)
        rot = list(np.eye(3)) if t == "rigid" else list(perp)
        for e in trans:
            r = np.zeros(6 * N)
            # point velocity v + w x p ; e.(v + w x p) = e.v + (p x e).w
            for X, s in ((B, 1), (A, -1)):
                if X in idx:
                    k = idx[X] * 6
                    r[k:k + 3] += s * np.cross(p, e)
                    r[k + 3:k + 6] += s * e
            rows.append(r)
        for f in rot:
            r = np.zeros(6 * N)
            for X, s in ((B, 1), (A, -1)):
                if X in idx:
                    k = idx[X] * 6
                    r[k:k + 3] += s * f
            rows.append(r)
    # parts that can only spin on one line (round bricks on one stud, a 1x1 on one stud, a wheel on a pin): count
    # them, then hold their spin so they don't hide the real loose sections
    by_block = {}
    for A, B, t, p, u in links:
        by_block.setdefault(A, []).append((A, B, t, p, u))
        by_block.setdefault(B, []).append((A, B, t, p, u))
    spinners = []
    for r, lst in by_block.items():
        if r == g or r not in idx:
            continue
        if all(_same_line(lst[0], j) for j in lst[1:]):
            spinners.append(r)
            A, B, t, p, u = lst[0]
            other = B if A == r else A
            row = np.zeros(6 * N)
            k = idx[r] * 6
            row[k:k + 3] = u / np.linalg.norm(u)
            if other in idx:
                k2 = idx[other] * 6
                row[k2:k2 + 3] -= u / np.linalg.norm(u)
            rows.append(row)
    M = np.array(rows) if rows else np.zeros((0, 6 * N))
    if N == 0:
        return {"blocks": len(real), "mechanisms": 0, "groups": [], "spinners": [], "placed": placed,
                "real": real, "ground": g}
    _, sv, Vt = np.linalg.svd(M, full_matrices=True)
    tol = 1e-7 * (sv[0] if len(sv) else 1)
    rank = int((sv > tol).sum())
    null = Vt[rank:]
    inv = {k: r for r, k in idx.items()}
    loose = set()
    for k in range(N):
        if np.linalg.norm(null[:, 6 * k:6 * k + 6]) > 1e-6:
            loose.add(inv[k])
    # group the loose blocks that are joined to each other; count how many ways each group can move
    uf2 = UF(len(placed))
    for A, B, t, p, u in links:
        if A in loose and B in loose:
            uf2.union(A, B)
    groups = {}
    for r in loose:
        groups.setdefault(uf2.find(r), []).append(r)
    out = []
    for members_ in groups.values():
        cols = [c for r in members_ for c in range(6 * idx[r], 6 * idx[r] + 6)]
        dof = int(np.linalg.matrix_rank(null[:, cols], tol=1e-6)) if cols else 0
        out.append({"blocks": sorted(members_, key=lambda r: -len(real[r])), "dof": dof})
    out.sort(key=lambda gr: -sum(len(real[r]) for r in gr["blocks"]))
    return {"blocks": len(real), "mechanisms": len(null), "groups": out, "spinners": spinners, "placed": placed,
            "real": real, "ground": g, "links": links}


def describe(report, r):
    placed = report["placed"]
    ids = report["real"][r]
    big = max(ids, key=lambda i: float(np.prod(np.ptp(np.array(ldraw.bbox(placed[i][0])), 0) + 1)))
    return f"{len(ids)} part(s) incl. {placed[big][0][:-4]} at {np.round(placed[big][2]).astype(int).tolist()}"


def print_report(report, limit=30):
    print(f"rigid blocks: {report['blocks']}   parts that only spin on one stud or pin: {len(report['spinners'])}"
          f"   ways the rest can still move: {report['mechanisms']}")
    for k, gr in enumerate(report["groups"][:limit]):
        n = sum(len(report["real"][r]) for r in gr["blocks"])
        print(f"  loose section {k + 1}: {n} parts in {len(gr['blocks'])} block(s), {gr['dof']} way(s) to move: "
              + "; ".join(describe(report, r) for r in gr["blocks"][:4]))
