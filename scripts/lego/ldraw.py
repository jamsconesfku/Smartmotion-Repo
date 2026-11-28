"""LDraw parts library reader: part names, BrickLink numbers, colours and
triangle meshes for previews and checks.

The library is the official LDraw "complete.zip" (about 600 MB unpacked). It
is not kept in the repo: `ensure_library()` downloads it to ~/ldraw (or
$LDRAW_DIR) the first time.

Coordinates here are LDraw's own: -Y is up, 1 stud = 20 LDU, 1 plate = 8 LDU.
"""
import os, re, zipfile, urllib.request
from functools import lru_cache
import numpy as np

LIB = os.path.expanduser(os.environ.get("LDRAW_DIR", "~/ldraw"))
URL = "https://library.ldraw.org/library/updates/complete.zip"


def ensure_library():
    if os.path.isdir(os.path.join(LIB, "parts")):
        return LIB
    os.makedirs(os.path.dirname(LIB) or ".", exist_ok=True)
    tmp = LIB + ".zip"
    print(f"Downloading the LDraw parts library to {LIB} (about 100 MB)...")
    urllib.request.urlretrieve(URL, tmp)
    with zipfile.ZipFile(tmp) as z:
        z.extractall(os.path.dirname(LIB))   # the zip holds a top folder "ldraw/"
    os.remove(tmp)
    if os.path.basename(LIB) != "ldraw":
        os.rename(os.path.join(os.path.dirname(LIB), "ldraw"), LIB)
    return LIB


_index = None
def _build_index(lowres=False):
    idx = {}
    dirs = [("parts", ""), ("p", ""), ("models", "")]   # p/8 and p/48 keep their "8\\" / "48\\" names
    if lowres:
        dirs.insert(0, ("p/8", ""))      # 8-sided studs and cylinders: lighter web models
    for d, _ in dirs:
        root = os.path.join(LIB, d)
        for base, _, files in os.walk(root):
            rel = os.path.relpath(base, root)
            for f in files:
                if not f.lower().endswith((".dat", ".ldr")):
                    continue
                key = f.lower() if rel == "." else (rel.replace(os.sep, "\\") + "\\" + f).lower()
                idx.setdefault(key, os.path.join(base, f))
    return idx


def find(name, lowres=False):
    global _index, _index_lo
    name = name.strip().lower().replace("/", "\\")
    if lowres:
        if "_index_lo" not in globals() or _index_lo is None:
            _index_lo = _build_index(lowres=True)
        return _index_lo.get(name)
    if _index is None:
        _index = _build_index()
    return _index.get(name)
_index_lo = None


def read_lines(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read().splitlines()


@lru_cache(maxsize=None)
def header(name):
    """Title, BrickLink number (from !KEYWORDS) and category of a part."""
    path = find(name)
    if not path:
        return None
    lines = read_lines(path)
    title = lines[0][2:].strip() if lines and lines[0].startswith("0") else name
    bl, cat = None, None
    for ln in lines[:40]:
        m = re.search(r"BrickLink\s+([0-9A-Za-z\-]+)", ln)
        if m and ln.startswith("0 !KEYWORDS") and not bl:
            bl = m.group(1)
        if ln.startswith("0 !CATEGORY"):
            cat = ln.split(None, 2)[2].strip()
    if not cat:
        cat = title.lstrip("~=_|").split()[0] if title else "Other"
    return {"title": title, "bricklink": bl, "category": cat}


@lru_cache(maxsize=None)
def colours():
    out = {}
    for ln in read_lines(os.path.join(LIB, "LDConfig.ldr")):
        if "!COLOUR" not in ln:
            continue
        t = ln.split()
        d = {t[i]: t[i + 1] for i in range(len(t) - 1)}
        code = int(d["CODE"])
        out[code] = {"name": t[2].replace("_", " "), "hex": d["VALUE"],
                     "alpha": int(d.get("ALPHA", 255))}
    return out


def colour_rgb(code):
    c = colours().get(code)
    if c is None:
        if code >= 0x2000000:                     # direct colours 0x2RRGGBB
            v = code & 0xFFFFFF
            return ((v >> 16) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255)
        return (0.6, 0.6, 0.6)
    h = c["hex"].lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


HIDDEN = re.compile(r"^(confric|connect)\d*\.dat$")   # pin ridges that sit inside holes


@lru_cache(maxsize=None)
def mesh(name, lowres=False, lite=False):
    """Triangles of a part in its own coordinates.

    Returns (tri: float32 [N,3,3], col: int32 [N]) where col is the LDraw
    colour code, 16 meaning "the colour the part is placed in".
    lowres uses 8-sided studs and cylinders; lite also drops the pin ridges that
    hide inside holes (for the light web view).
    """
    if lite and HIDDEN.match(name.strip().lower().split("\\")[-1]):
        return np.zeros((0, 3, 3), np.float32), np.zeros(0, np.int32)
    path = find(name, lowres)
    if not path:
        return np.zeros((0, 3, 3), np.float32), np.zeros(0, np.int32)
    tris, cols = [], []
    for ln in read_lines(path):
        t = ln.split()
        if not t:
            continue
        kind = t[0]
        if kind == "1" and len(t) >= 15:
            c = int(t[1]) if t[1].lstrip("-").isdigit() else (int(t[1], 16) if t[1].startswith("0x") else 16)
            v = list(map(float, t[2:14]))
            sub = " ".join(t[14:])
            st, sc = mesh(sub, lowres, lite)
            if not len(st):
                continue
            M = np.array([[v[3], v[4], v[5]], [v[6], v[7], v[8]], [v[9], v[10], v[11]]], np.float32)
            p = np.array(v[0:3], np.float32)
            tt = st @ M.T + p
            if np.linalg.det(M) < 0:
                tt = tt[:, ::-1, :]
            cc = np.where(sc == 16, c, sc)
            tris.append(tt); cols.append(cc)
        elif kind in ("3", "4"):
            c = int(t[1]) if t[1].lstrip("-").isdigit() else 16
            nums = list(map(float, t[2:2 + 3 * int(kind)]))
            pts = np.array(nums, np.float32).reshape(-1, 3)
            if kind == "3":
                tris.append(pts[None]); cols.append(np.array([c], np.int32))
            else:
                tris.append(np.stack([pts[[0, 1, 2]], pts[[0, 2, 3]]])); cols.append(np.array([c, c], np.int32))
    if not tris:
        return np.zeros((0, 3, 3), np.float32), np.zeros(0, np.int32)
    return np.concatenate(tris).astype(np.float32), np.concatenate(cols).astype(np.int32)


@lru_cache(maxsize=None)
def bbox(name):
    t, _ = mesh(name)
    if not len(t):
        return None
    p = t.reshape(-1, 3)
    return p.min(0), p.max(0)
