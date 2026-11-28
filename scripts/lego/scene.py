"""Turn a kit Model into triangles (for pictures and the dashboard's 3D view)
and into a list of placed parts (for checks and the parts list)."""
import struct
import numpy as np
from . import ldraw
from .kit import C


def placed(model):
    """[(pid, colour, pos_kit, rot_kit, note)] for every part in the model."""
    return list(model.walk())


def triangles(model, lowres=False, skip=(), lite=False):
    """All triangles in the kit frame (z up) with an RGB colour per triangle."""
    tris, cols = [], []
    for pid, c, pos, rot, _ in placed(model):
        if pid in skip:
            continue
        t, cc = ldraw.mesh(pid, lowres, lite)
        if not len(t):
            continue
        # LDraw local -> kit local -> world
        M = rot @ C.T
        w = t @ M.T + pos
        if np.linalg.det(M) < 0:
            w = w[:, ::-1]
        codes = np.where(cc == 16, c, cc)
        codes = np.where(codes == 24, c, codes)           # edge colour on faces: use the part colour
        tris.append(w.astype(np.float32))
        cols.append(codes)
    if not tris:
        return np.zeros((0, 3, 3), np.float32), np.zeros((0, 3), np.uint8)
    T = np.concatenate(tris)
    codes = np.concatenate(cols)
    lut = {c: ldraw.colour_rgb(int(c)) for c in np.unique(codes)}
    rgb = np.array([lut[c] for c in codes], np.float32)
    return T, (rgb * 255).round().astype(np.uint8)


def write_bin(path, T, rgb, scale=1.0, gz=False):
    """Compact mesh for the browser: header, then int16 positions (0.5 LDU steps)
    and one RGB per triangle.  Format: b'SMLG', n_tris (uint32), scale (float32),
    positions int16[n*9], colours uint8[n*3]."""
    q = np.round(T.reshape(-1, 3) * 2).astype(np.int16)    # 0.5 LDU resolution, kit frame (z up)
    data = b"SMLG" + struct.pack("<If", len(T), 0.5 * scale) + q.tobytes() + rgb.astype(np.uint8).tobytes()
    if gz:
        import gzip
        data = gzip.compress(data, 9, mtime=0)
    with open(path, "wb") as fh:
        fh.write(data)
