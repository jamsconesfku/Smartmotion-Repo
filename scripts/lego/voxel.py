"""Turn a shape made of cells into ordinary bricks, plates and tiles.

A cell is one stud square and one plate high: (x, y, z) with x, y in studs and z in plates
(kit frame: x right, y back, z up). Each cell has a colour and a kind:
  's'  solid: a brick (3 plates) or a plate may cover it
  'p'  plate only (decks, floors, roofs: they have to reach over the walls below)
  't'  tile (smooth top, nothing above it)
A colour may be voxel.HIDDEN for cells nobody sees: such a cell joins a part of any colour, and a part made
only of hidden cells gets the hidden colour (add_parts' `hidden`, light bluish grey by default), so all the
unseen parts are one colour. A colour may be a (colour, group) pair: parts never join cells of different groups, so a group can be a
section that lifts off (it only sits on the studs below it).

`pack()` fills the cells layer by layer with the cheapest common parts, longest first, and
prefers a part that sits across two or more parts below it, so joints are staggered like a
brick wall and every part is held. It is a greedy method: the kit's own checks
(check.run / check.connections) still have to pass afterwards.
"""
import numpy as np
from .kit import STUD, PLATE, rz, I3

# Common parts by footprint (short side, long side). All are cheap and come in many colours.
BRICKS = {(1, 1): "3005", (1, 2): "3004", (1, 3): "3622", (1, 4): "3010", (1, 6): "3009", (1, 8): "3008",
          (2, 2): "3003", (2, 3): "3002", (2, 4): "3001", (2, 6): "2456", (2, 8): "3007"}
PLATES = {(1, 1): "3024", (1, 2): "3023b", (1, 3): "3623", (1, 4): "3710", (1, 6): "3666", (1, 8): "3460",
          (1, 10): "4477", (1, 12): "60479", (2, 2): "3022", (2, 3): "3021", (2, 4): "3020", (2, 6): "3795",
          (2, 8): "3034", (2, 10): "3832", (2, 12): "2445", (2, 16): "4282", (4, 4): "3031", (4, 6): "3032",
          (4, 8): "3035", (4, 10): "3030", (4, 12): "3029", (6, 6): "3958", (6, 8): "3036", (6, 10): "3033",
          (6, 12): "3028", (6, 14): "3456", (6, 16): "3027", (8, 8): "41539", (8, 16): "92438"}
TILES = {(1, 1): "3070b", (1, 2): "3069b", (1, 3): "63864", (1, 4): "2431", (1, 6): "6636", (1, 8): "4162",
         (2, 2): "3068b", (2, 3): "26603", (2, 4): "87079", (2, 6): "69729"}


def _shapes(table, h):
    out = []
    for (a, b), pid in table.items():
        out.append((b, a, h, pid, False))           # as drawn in LDraw: long side along x
        if a != b:
            out.append((a, b, h, pid, True))        # turned 90 degrees: long side along y
    return out


last_owner = {}
SHAPES = {"brick": _shapes(BRICKS, 3), "plate": _shapes(PLATES, 1), "tile": _shapes(TILES, 1)}


BIG = [s for s in SHAPES["plate"] if s[0] * s[1] >= 16]


def _place(owner, parts, colour, x0, y0, z, w, l, h, pid, turned):
    n = len(parts)
    for dz in range(h):
        for dx in range(w):
            for dy in range(l):
                owner[(x0 + dx, y0 + dy, z + dz)] = n
    parts.append({"pid": pid, "colour": colour, "x": x0, "y": y0, "z": z, "w": w, "l": l, "h": h, "turned": turned})


def _big_plates(cells, z, todo_xy, owner, parts, allow=None):
    """Floors and decks: lay the largest plates first. Even layers run along x, odd layers across,
    and odd layers are laid from the other side, so two plate layers cross each other's joints."""
    flip = z % 2 == 1
    shapes = sorted(BIG, key=lambda s: (-(s[0] * s[1]), (s[0] >= s[1]) == flip))
    free = sorted(((x, y) for (x, y) in todo_xy if cells[(x, y, z)][1] == "p" and (x, y, z) not in owner),
                  key=lambda c: (c[0], -c[1] if flip else c[1]))
    has_below = any((x, y, z - 1) in owner for x, y in free)
    for w, l, h, pid, turned in shapes:
        for x, y in free:
            if (x, y, z) in owner:
                continue
            x0, y0 = x, (y - l + 1 if flip else y)
            foot = [(x0 + dx, y0 + dy) for dx in range(w) for dy in range(l)]
            if any((a, b, z) in owner or cells.get((a, b, z), (None, None))[1] != "p" for a, b in foot):
                continue
            colour = _mix(cells[(x, y, z)][0], [cells[(a, b, z)][0] for a, b in foot])
            if colour is None or (allow and not allow("plate", (min(w, l), max(w, l)), _base(colour))):
                continue
            if has_below and not any((a, b, z - 1) in owner for a, b in foot):
                continue
            _place(owner, parts, colour, x0, y0, z, w, l, h, pid, turned)


def _brick_ok(brick_z, x, y, z):
    """brick_z: None (bricks start anywhere), a set of layers, or a function (x, y, z) -> bool."""
    if brick_z is None:
        return True
    return brick_z(x, y, z) if callable(brick_z) else z in brick_z


HIDDEN = "hidden"      # a cell nobody sees: it takes the colour of the part it ends up in


def _mix(anchor, colours):
    """The colour of a part covering cells with these colours: all one group, at most one real colour
    (HIDDEN cells go with anything). None if they can't share a part. Keeps the (colour, group) form."""
    g = _group(anchor)
    col = None
    for c in colours:
        if _group(c) != g:
            return None
        b = _base(c)
        if b != HIDDEN:
            if col is None:
                col = b
            elif col != b:
                return None
    col = col or HIDDEN
    return (col, g) if isinstance(anchor, tuple) else col


def _group(colour):
    return colour[1] if isinstance(colour, tuple) else None


def _base(colour):
    return colour[0] if isinstance(colour, tuple) else colour


def _ends(w, l):
    """Directions of a part's ends: the joints that matter in a wall run across its length."""
    if w > l:
        return ((1, 0), (-1, 0))
    if l > w:
        return ((0, 1), (0, -1))
    return ((1, 0), (-1, 0), (0, 1), (0, -1))


def _aligned(foot, z, cells, owner, w, l):
    """How many of a part's ends would sit straight over a joint in the layer below (a 'straight joint',
    the weak spot in a wall). Each end counts once however wide the part is. 0 = all staggered."""
    fs = set(foot)
    n = 0
    for dx, dy in _ends(w, l):
        for a, b in foot:
            c = (a + dx, b + dy)
            if c in fs or (c[0], c[1], z) not in cells:
                continue
            o1, o2 = owner.get((a, b, z - 1)), owner.get((c[0], c[1], z - 1))
            if o1 is not None and o2 is not None and o1 != o2:
                n += 1
                break
    return n


def joints(parts, cells):
    """Report on the bricks: (straight joint faces, all joint faces). A joint is where a brick's end meets
    the next part in the same layer; it is straight when the layer below has a joint in the same place."""
    own = _owner(parts)
    straight = total = 0
    for i, p in enumerate(parts):
        if p["h"] != 3:
            continue
        foot = {(p["x"] + dx, p["y"] + dy) for dx in range(p["w"]) for dy in range(p["l"])}
        for a, b in foot:
            for c in ((a + dx, b + dy) for dx, dy in _ends(p["w"], p["l"])):
                j = own.get((c[0], c[1], p["z"]))
                if c in foot or j is None or j == i or _group(parts[j]["colour"]) != _group(p["colour"]):
                    continue                          # a join between groups (a split line) is meant to be straight
                total += 1
                o1, o2 = own.get((a, b, p["z"] - 1)), own.get((c[0], c[1], p["z"] - 1))
                if o1 is not None and o2 is not None and o1 != o2:
                    straight += 1
    return straight, total


def _fill(cells, todo, owner, parts, stagger, max_brick, order=None, offsets=False, joint=24, brick_z=None,
          allow=None):
    """Cover the cells in `todo` (layer by layer) with parts, adding to owner/parts."""
    by_z = {}
    for (x, y, z) in todo:
        by_z.setdefault(z, []).append((x, y))
    for z in sorted(by_z):
        if not offsets:
            _big_plates(cells, z, by_z[z], owner, parts, allow)
        for x, y in sorted(by_z[z], key=order):
            if (x, y, z) in owner:
                continue
            colour, kind = cells[(x, y, z)]
            cands = SHAPES["tile"] if kind == "t" else (
                SHAPES["plate"] if kind == "p" or not _brick_ok(brick_z, x, y, z)
                else SHAPES["brick"] + SHAPES["plate"])
            best, best_s = None, None
            for w, l, h, pid, turned in cands:
                if max_brick and h == 3 and max(w, l) > max_brick:
                    continue
                for ox in (range(w) if offsets else (0,)):
                    for oy in (range(l) if offsets else (0,)):
                        x0, y0 = x - ox, y - oy
                        ok = True
                        for dz in range(h):
                            for dx in range(w):
                                for dy in range(l):
                                    c = (x0 + dx, y0 + dy, z + dz)
                                    v = cells.get(c)
                                    if v is None or c in owner or _group(v[0]) != _group(colour) or \
                                            (kind == "t") != (v[1] == "t") or (h == 3 and v[1] != "s"):
                                        ok = False; break
                                if not ok:
                                    break
                            if not ok:
                                break
                        if not ok:
                            continue
                        foot = [(x0 + dx, y0 + dy) for dx in range(w) for dy in range(l)]
                        col = _mix(colour, [cells[(a, b, z + dz)][0] for a, b in foot for dz in range(h)])
                        if col is None or (allow and (w, l) != (1, 1) and not allow(
                                "tile" if kind == "t" else "brick" if h == 3 else "plate", (min(w, l), max(w, l)),
                                _base(col))):
                            continue
                        sup = {owner[(a, b, z - 1)] for a, b in foot if (a, b, z - 1) in owner}
                        sup |= {owner[(a, b, z + h)] for a, b in foot if (a, b, z + h) in owner}
                        al = _aligned(foot, z, cells, owner, w, l)
                        score = (1 if sup else 0, h, w * l * h + stagger * min(len(sup), 3) - joint * al, max(w, l))
                        if best_s is None or score > best_s:
                            best, best_s = (x0, y0, w, l, h, pid, turned), score
                            best_col = col
            _place(owner, parts, best_col, *best[:2], z, *best[2:])


def _owner(parts):
    own = {}
    for i, p in enumerate(parts):
        for dz in range(p["h"]):
            for dx in range(p["w"]):
                for dy in range(p["l"]):
                    own[(p["x"] + dx, p["y"] + dy, p["z"] + dz)] = i
    return own


def pack(cells, max_brick=None, stagger=8, repair=40, brick_z=None, allow=None):
    """cells: {(x, y, z): (colour, kind)}. Returns a list of parts
    {pid, colour, x, y, z, w, l, h, turned} (x, y, z = lowest corner cell; w along x, l along y).
    Parts left in small separate groups are lifted out with their neighbours and the patch is
    packed again in another order (up to `repair` times) until the whole shape is one piece.
    brick_z: the layers where a brick may start (keeps every course of a wall in line): a set, a function
    (x, y, z) -> bool, or None for anywhere.
    allow(kind, (short, long), colour) -> bool: which parts may be used ('brick', 'plate', 'tile'), e.g. to
    leave out sizes and colours that are expensive on BrickLink. 1 x 1 parts are always allowed."""
    import random
    owner, parts = {}, []
    _fill(cells, cells, owner, parts, stagger, max_brick, brick_z=brick_z, allow=allow)
    rnd = random.Random(1)
    for attempt in range(repair):
        groups = pieces(parts, owner)
        if len(groups) == 1:
            break
        bad = {i for g in groups[1:] for i in g}
        region = set(bad)
        grow = 1 + attempt // 8
        for i in bad:
            p = parts[i]
            for dz in range(-1, p["h"] + 1):
                for dx in range(-grow, p["w"] + grow):
                    for dy in range(-grow, p["l"] + grow):
                        j = owner.get((p["x"] + dx, p["y"] + dy, p["z"] + dz))
                        if j is not None:
                            region.add(j)
        keep = [p for i, p in enumerate(parts) if i not in region]
        todo = [c for i in region for c in _owner([parts[i]])]
        parts = keep
        owner = _owner(parts)
        key = {c[:2]: rnd.random() for c in todo}
        _fill(cells, todo, owner, parts, stagger, max_brick, order=lambda c: key[c], offsets=True, brick_z=brick_z,
              allow=allow)
    global last_owner
    last_owner = owner
    return parts


def pieces(parts, owner):
    """How many separate pieces the packed parts make, joining parts stacked on each other
    (a quick check while designing; check.connections is the real one)."""
    parent = list(range(len(parts)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for (x, y, z), i in owner.items():
        j = owner.get((x, y, z + 1))
        if j is not None and j != i:
            parent[find(i)] = find(j)
    groups = {}
    for i in range(len(parts)):
        groups.setdefault(find(i), []).append(i)
    return sorted(groups.values(), key=len, reverse=True)


def add_parts(model, parts, origin=(0, 0, 0), hidden="lbg"):
    """Add packed parts to a kit Model. origin = kit position of cell (0, 0, 0)'s lower corner."""
    ox, oy, oz = origin
    for p in parts:
        cx = ox + (p["x"] + p["w"] / 2) * STUD
        cy = oy + (p["y"] + p["l"] / 2) * STUD
        top = oz + (p["z"] + p["h"]) * PLATE
        colour = p["colour"][0] if isinstance(p["colour"], tuple) else p["colour"]   # (colour, group) keys
        colour = hidden if colour == HIDDEN else colour         # parts nobody sees: one colour, easy to select
        model.add(p["pid"], colour, (cx, cy, top), rz(90) if p["turned"] else I3)
    return model


def ring(cells2d, width=1):
    """Cells of a flat set within `width` steps (8 neighbours) of the outside: the outer wall of a layer."""
    out = set()
    for (x, y) in cells2d:
        if any((x + dx, y + dy) not in cells2d for dx in range(-width, width + 1) for dy in range(-width, width + 1)):
            out.add((x, y))
    return out
