"""Authoring kit for LEGO models that open in BrickLink Studio.

A set is written as Python (lego/<slug>/model.py) using this kit, then
scripts/build_lego.py turns it into an LDraw .mpd file that Studio imports,
plus a parts list, pictures and checks.

Coordinates in this kit are friendlier than LDraw's:
  x = right, y = back (away from you), z = up, in LDU
  (1 stud = 20 LDU, 1 plate = 8, 1 brick = 24, Technic hole pitch = 20).
`rot` matrices act in the same frame. The kit converts to LDraw (-Y up) when
it writes the file.
"""
import math
import numpy as np

STUD, PLATE, BRICK = 20, 8, 24

# kit frame -> LDraw frame:  ld = C @ kit   (x, y, z) -> (x, -z, y)
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)

# Common LDraw colour codes
COL = {
    "black": 0, "blue": 1, "green": 2, "dark_turquoise": 3, "red": 4, "dark_pink": 5,
    "brown": 6, "light_grey_old": 7, "dark_grey_old": 8, "white": 15, "yellow": 14,
    "tan": 19, "orange": 25, "lbg": 71, "dbg": 72, "dark_blue": 272, "dark_red": 320,
    "pearl_grey": 179, "flat_silver": 179, "metal_blue": 137, "trans_clear": 47,
    "trans_black": 40, "trans_orange": 182, "trans_red": 36, "dark_tan": 28,
    "medium_azure": 322, "bright_light_orange": 191, "navy": 272, "sand_blue": 379,
    "pearl_dark_grey": 148, "chrome_silver": 383, "metallic_silver": 80,
    "dark_bluish_grey": 72, "light_bluish_grey": 71, "reddish_brown": 70, "medium_nougat": 84,
}


def col(c):
    return COL[c] if isinstance(c, str) else int(c)


# ---- rotations (degrees, right-hand rule, kit frame)
def rx(a):
    a = math.radians(a); c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    a = math.radians(a); c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    a = math.radians(a); c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


I3 = np.eye(3)


def axes(local_a, world_a, local_b, world_b):
    """Rotation that turns part axis `local_a` to `world_a` and `local_b` to `world_b`.
    Axes are 'x','y','z','-x',... or vectors (kit frame)."""
    def v(a):
        if isinstance(a, str):
            s = -1 if a.startswith("-") else 1
            return s * np.eye(3)["xyz".index(a[-1])]
        a = np.asarray(a, float); return a / np.linalg.norm(a)
    la, lb, wa, wb = v(local_a), v(local_b), v(world_a), v(world_b)
    lb = lb - la * (la @ lb); lb /= np.linalg.norm(lb)
    wb = wb - wa * (wa @ wb); wb /= np.linalg.norm(wb)
    L = np.column_stack([la, lb, np.cross(la, lb)])
    W = np.column_stack([wa, wb, np.cross(wa, wb)])
    return W @ L.T


def look(direction, up=(0, 0, 1)):
    """Rotation turning the kit z axis to `direction` with kit y kept as close to `up` as it can."""
    d = np.asarray(direction, float); d /= np.linalg.norm(d)
    u = np.asarray(up, float)
    if abs(u @ d) > 0.999:
        u = np.array([0, 1.0, 0]) if abs(d[1]) < 0.9 else np.array([1.0, 0, 0])
    return axes("z", d, "y", u)


class Part:
    __slots__ = ("pid", "color", "pos", "rot", "note")

    def __init__(self, pid, color, pos, rot, note=None):
        self.pid, self.color, self.pos, self.rot, self.note = pid, color, np.asarray(pos, float), np.asarray(rot, float), note


class Model:
    """A model or sub-model. Items are parts, placed sub-models and step marks."""

    def __init__(self, name, title=None):
        self.name = name if name.endswith(".ldr") else name + ".ldr"
        self.title = title or name
        self.items = []

    # placement --------------------------------------------------------
    def add(self, pid, color, pos=(0, 0, 0), rot=I3, note=None):
        pid = pid if pid.lower().endswith((".dat", ".ldr")) else pid + ".dat"
        self.items.append(("part", Part(pid, col(color), pos, rot, note)))
        return self

    def place(self, sub, pos=(0, 0, 0), rot=I3, color=16):
        self.items.append(("sub", sub, np.asarray(pos, float), np.asarray(rot, float), col(color)))
        return self

    def step(self, note=None):
        if self.items and self.items[-1][0] != "step":
            self.items.append(("step", note))
        return self

    # helpers ----------------------------------------------------------
    def brick(self, pid, color, x, y, z, rot=I3):
        """Brick/plate/tile with its TOP face at height z, centred on (x, y)."""
        return self.add(pid, color, (x, y, z), rot)

    def beam(self, length, color, start, direction="y", holes="z", pid=None):
        """Technic straight beam (liftarm) with its FIRST hole at `start`, running
        along `direction`, its holes pointing along `holes`."""
        pid = pid or BEAMS[length]
        d = _vec(direction)
        centre = np.asarray(start, float) + d * (length - 1) * STUD / 2
        return self.add(pid, color, centre, axes("y", d, "z", _vec(holes)))

    def pin(self, pid, color, at, axis="z", flip=False):
        """Pin/axle centred at `at`, lying along `axis` (pins' own length axis is LDraw X)."""
        a = _vec(axis) * (-1 if flip else 1)
        side = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([0, 1.0, 0])
        return self.add(pid, color, at, axes("x", a, "z", side))

    # walking ----------------------------------------------------------
    def walk(self, M=I3, t=np.zeros(3), inherit=16):
        """Yield (pid, colour, world_pos, world_rot) for every part, in the kit frame."""
        for it in self.items:
            if it[0] == "part":
                p = it[1]
                c = inherit if p.color == 16 else p.color
                yield p.pid, c, M @ p.pos + t, M @ p.rot, p.note
            elif it[0] == "sub":
                _, sub, pos, rot, c = it
                yield from sub.walk(M @ rot, M @ pos + t, inherit if c == 16 else c)

    def submodels(self, seen=None):
        seen = seen if seen is not None else {}
        for it in self.items:
            if it[0] == "sub" and it[1].name not in seen:
                seen[it[1].name] = it[1]
                it[1].submodels(seen)
        return seen

    def count(self):
        return sum(1 for _ in self.walk())


def _vec(a):
    if isinstance(a, str):
        s = -1 if a.startswith("-") else 1
        return s * np.eye(3)["xyz".index(a[-1])]
    a = np.asarray(a, float)
    return a / np.linalg.norm(a)


# Thick straight Technic beams, by number of holes
BEAMS = {1: "18654", 2: "43857", 3: "32523", 5: "32316", 7: "32524", 9: "40490",
         11: "32525", 13: "41239", 15: "32278"}   # thick beams only come in these lengths


def _fmt(v):
    v = float(v)
    if abs(v - round(v)) < 1e-6:
        return str(int(round(v)))
    return f"{v:.6f}".rstrip("0").rstrip(".")


def ld_line(color, pos, rot, ref):
    p = C @ np.asarray(pos, float)
    R = C @ np.asarray(rot, float) @ C.T
    R[np.abs(R) < 1e-9] = 0
    nums = [*p, *R.reshape(-1)]
    return "1 " + str(color) + " " + " ".join(_fmt(n) for n in nums) + " " + ref


def write_mpd(main, path, author="SmartMotion (designed with Claude)"):
    """Write the model and every sub-model it uses into one LDraw .mpd file."""
    subs = main.submodels()
    out = []

    def emit(m, is_main=False):
        out.append(f"0 FILE {m.name}")
        out.append(f"0 {m.title}")
        out.append(f"0 Name: {m.name}")
        out.append(f"0 Author: {author}")
        out.append("0 !LDRAW_ORG Unofficial_Model")
        out.append("0 BFC CERTIFY CCW")
        out.append("")
        for it in m.items:
            if it[0] == "part":
                p = it[1]
                if p.note:
                    out.append(f"0 // {p.note}")
                out.append(ld_line(p.color, p.pos, p.rot, p.pid))
            elif it[0] == "sub":
                _, sub, pos, rot, c = it
                out.append(ld_line(c, pos, rot, sub.name))
            elif it[0] == "step":
                if it[1]:
                    out.append(f"0 // {it[1]}")
                out.append("0 STEP")
        out.append("0 NOFILE")
        out.append("")

    emit(main, True)
    for m in subs.values():
        emit(m)
    with open(path, "w", newline="\r\n") as fh:
        fh.write("\n".join(out))
