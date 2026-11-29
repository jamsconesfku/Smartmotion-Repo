#!/usr/bin/env python3
"""Sharper fields for SmartMotion Flight (v1.24.0), from the map pictures already in godot/assets/world/.

The ground colour comes from the 10 m Copernicus Sentinel-2 photo, so every field edge is a 10-20 m smear even in
the 1 m detail picture (the hedges, roads and trees drawn into it are sharp; the fields between them are not).
This script finds where one field's colour changes to the next and moves each smeared edge back to a crisp line,
keeping all the fine detail (LIDAR field texture, tree crowns, roads) as it was. It also works out which way each
field is farmed, so the tractor tracks (tramlines) the ground shader draws run along the field, as they do in real
life, instead of at a random angle.

  detail_photo_src.jpg  (in)  the 1 m picture made by build_uk_detail.py (8192 x 8192, the 8 km detail square)
  detail_mask.png       (in)  2 m: R tree canopy, G road, B water, A building (left as they are)
  ortho.jpg             (in)  the 8 m Sentinel-2 picture of the whole 32 km map (for the field directions)
  detail_photo.jpg      (out) the 1 m picture with crisp field edges (what the game loads)
  fields_dir.png        (out) 4096 x 4096, 8 m, the whole 32 km map: the direction the field here is farmed in
                              (0 = not a field; 1..255 = 0..180 degrees from the x axis towards +z)

How the edges are made crisp: at 2 m, each pixel near an edge looks a few metres across the edge either way (the
direction comes from the colour's structure tensor) and takes the colour on whichever side it is closer to,
repeated five times. A smear becomes a step at its middle, flat colour stays as it was, and nothing gets brighter
or darker than the colours either side (no halo). Then the edges are smoothed along their length (never across),
so they come out straight instead of stepped. Only the change is added to the 1 m picture.
How the direction is found: the 8 m picture is split into patches of like colour (about one field each);
each patch takes the main direction of the field edges round it (averaged so a field's two pairs of sides agree)
and then the one of the two right-angled directions along the field's long side.

Needs: pip install numpy scipy scikit-image pillow       Run: python3 scripts/build_fields.py   (a few minutes)
"""
import json, os, sys, time
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__))
WORLD = os.path.join(HERE, "..", "godot", "assets", "world")


def log(*a):
    print(f"[{time.strftime('%H:%M:%S')}]", *a, flush=True)


def edge_dirs(v, sig):
    """Direction across the colour edge at each pixel (Di Zenzo structure tensor) and how strong the edge is."""
    h, W, _ = v.shape
    j = np.zeros((h, W, 3), np.float32)
    for c in range(3):
        g = ndi.gaussian_filter(v[..., c], 1.0)
        gx = ndi.sobel(g, 1) / 8.0
        gy = ndi.sobel(g, 0) / 8.0
        j[..., 0] += gx * gx
        j[..., 1] += gx * gy
        j[..., 2] += gy * gy
    for k in range(3):
        j[..., k] = ndi.gaussian_filter(j[..., k], sig)
    a, b, d = j[..., 0], j[..., 1], j[..., 2]
    ang = 0.5 * np.arctan2(2 * b, a - d)
    lam = 0.5 * (a + d + np.sqrt((a - d) ** 2 + 4 * b * b))
    return ang, lam


def strips(u, pad, fn, strip=512):
    """Run fn on horizontal strips (with an overlap) to keep the memory down."""
    H = u.shape[0]
    out = np.empty_like(u)
    for y0 in range(0, H, strip):
        a0, a1 = max(0, y0 - pad), min(H, y0 + strip + pad)
        res = fn(u[a0:a1])
        out[y0:min(H, y0 + strip)] = res[y0 - a0:y0 - a0 + min(strip, H - y0)]
    return out


def smooth_along(u, length=4, sig=3.0, thr=0.02):
    """Straighten the edges: average along each edge (never across it), so the stepped, wobbly line the snapping
    leaves becomes a smooth one, as real field edges are."""
    def fn(v):
        h, W, _ = v.shape
        ang, lam = edge_dirs(v, sig)
        tx, ty = -np.sin(ang), np.cos(ang)   # along the edge
        yy, xx = np.mgrid[0:h, 0:W].astype(np.float32)
        acc = v.copy()
        for k in range(1, length + 1):
            for s in (-1, 1):
                acc += np.stack([ndi.map_coordinates(v[..., c], [yy + ty * k * s, xx + tx * k * s], order=1, mode="nearest") for c in range(3)], -1)
        acc /= 2 * length + 1
        w = np.clip((np.sqrt(lam) - thr) / thr, 0.0, 1.0)[..., None]
        return v + (acc - v) * w
    return strips(u, length + int(4 * sig) + 6, fn)


def snap_edges(u, r=3.0, iters=5, sig=2.0, thr=0.02):
    """Crisp edges: every pixel on a colour edge takes the colour of the nearer side (see the notes above).
    u: H x W x 3 float32 in 0..1."""
    def fn(v):
        h, W, _ = v.shape
        ang, lam = edge_dirs(v, sig)
        nx, ny = np.cos(ang) * r, np.sin(ang) * r
        yy, xx = np.mgrid[0:h, 0:W].astype(np.float32)
        ca = np.stack([ndi.map_coordinates(v[..., c], [yy + ny, xx + nx], order=1, mode="nearest") for c in range(3)], -1)
        cb = np.stack([ndi.map_coordinates(v[..., c], [yy - ny, xx - nx], order=1, mode="nearest") for c in range(3)], -1)
        pick = np.where((((ca - v) ** 2).sum(-1) < ((cb - v) ** 2).sum(-1))[..., None], ca, cb)
        w = np.clip((np.sqrt(lam) - thr) / thr, 0.0, 1.0)[..., None]
        return v + (pick - v) * w
    for _ in range(iters):
        u = strips(u, int(r) + int(4 * sig) + 6, fn)
    return u


def sharpen_detail():
    src_path = os.path.join(WORLD, "detail_photo_src.jpg")
    src = Image.open(src_path).convert("RGB")
    n1 = src.size[0]
    n2 = n1 // 2
    log(f"detail picture {n1} px; edges worked out at {n2} px (2 m)")
    s2 = np.asarray(src.resize((n2, n2), Image.LANCZOS)).astype(np.float32) / 255.0
    base = ndi.gaussian_filter(s2, (1.2, 1.2, 0))
    snapped = snap_edges(base)
    log("straightening the edges")
    snapped = smooth_along(smooth_along(snapped))
    delta = snapped - base
    del base, snapped
    # leave the sharp things already drawn in (trees, roads, water, roof outlines) alone, with a soft margin
    m = np.asarray(Image.open(os.path.join(WORLD, "detail_mask.png"))).astype(np.float32) / 255.0
    if m.shape[0] != n2:
        m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((n2, n2), Image.BILINEAR)).astype(np.float32) / 255.0
    keep = np.clip(m.max(-1) * 2.0, 0.0, 1.0)
    keep = ndi.maximum_filter(keep, 3)
    keep = ndi.gaussian_filter(keep, 1.0)
    delta *= (1.0 - np.clip(keep, 0.0, 1.0))[..., None]
    del m, keep, s2
    log("adding the change to the 1 m picture")
    out = np.asarray(src).astype(np.float32)
    for c in range(3):
        up = np.asarray(Image.fromarray(delta[..., c]).resize((n1, n1), Image.BILINEAR))
        out[..., c] += up * 255.0
    out = np.clip(out + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(out, "RGB").save(os.path.join(WORLD, "detail_photo.jpg"), quality=90, optimize=True)
    log("wrote detail_photo.jpg")


def texture_dirs(seg, nseg, n):
    """Per patch: the direction of the stripes inside it in the 1 m picture (at 2 m), and how clear they are (0..1).
    Only the detail square; edges of the patch, trees, roads, water and buildings are left out."""
    src_path = os.path.join(WORLD, "detail_photo_src.jpg")
    if not os.path.exists(src_path):
        return None
    wj = json.load(open(os.path.join(WORLD, "world.json")))
    half, dhalf = float(wj["half"]), float(wj["detail"]["half"])
    px8 = 2 * half / n                                  # 8 m
    i0 = int(round((half - dhalf) / px8))
    i1 = int(round((half + dhalf) / px8))
    k = 4                                               # 2 m pixels per 8 m pixel
    m2 = (i1 - i0) * k
    lum = np.asarray(Image.open(src_path).convert("L").resize((m2, m2), Image.LANCZOS)).astype(np.float32) / 255.0
    hp = ndi.gaussian_filter(lum, 0.8) - ndi.gaussian_filter(lum, 5.0)
    gx = ndi.sobel(hp, 1)
    gy = ndi.sobel(hp, 0)
    sig = 6.0
    jxx = ndi.gaussian_filter(gx * gx, sig)
    jxy = ndi.gaussian_filter(gx * gy, sig)
    jyy = ndi.gaussian_filter(gy * gy, sig)
    del gx, gy, hp, lum
    sub = seg[i0:i1, i0:i1]
    lab = np.repeat(np.repeat(sub, k, 0), k, 1)
    # leave out each patch's edges (the field boundary is a stripe too) and anything that isn't open ground
    inner = ndi.binary_erosion(np.ones_like(sub, bool) & (ndi.maximum_filter(sub, 3) == ndi.minimum_filter(sub, 3)), iterations=2)
    inner = np.repeat(np.repeat(inner, k, 0), k, 1)
    mk = np.asarray(Image.open(os.path.join(WORLD, "detail_mask.png"))).astype(np.float32).max(-1) / 255.0
    if mk.shape[0] != m2:
        mk = np.asarray(Image.fromarray((mk * 255).astype(np.uint8)).resize((m2, m2), Image.BILINEAR)).astype(np.float32) / 255.0
    ok = inner & (ndi.maximum_filter(mk, 7) < 0.2)
    idx = np.arange(nseg)
    wl = np.where(ok, 1.0, 0.0).astype(np.float32)
    a = ndi.sum((jxx - jyy) * wl, lab, idx)
    b = ndi.sum(2 * jxy * wl, lab, idx)
    e = ndi.sum((jxx + jyy) * wl, lab, idx)
    conf = np.hypot(a, b) / np.maximum(e, 1e-9)
    grad = 0.5 * np.arctan2(b, a)                  # the stripes' gradient direction
    tdir = (grad + np.pi / 2) % np.pi              # the stripes run across it
    conf = np.where(ndi.sum(wl, lab, idx) > 400, conf, 0.0)
    return tdir, conf


def field_directions():
    from skimage import color, segmentation
    ortho = np.asarray(Image.open(os.path.join(WORLD, "ortho.jpg")).convert("RGB")).astype(np.float32) / 255.0
    lc = np.asarray(Image.open(os.path.join(WORLD, "landcover.png")).convert("RGBA")).astype(np.float32) / 255.0
    n = ortho.shape[0]
    log(f"field directions over the whole map ({n} px, 8 m)")
    lab = color.rgb2lab(ortho)
    lab[..., 0] *= 0.6   # shade and haze change brightness more than colour
    lab = np.stack([ndi.gaussian_filter(lab[..., i], 1.0) for i in range(3)], -1)
    # coarse enough that a patch is a whole field (or two alike side by side), so one field gets one direction
    seg = segmentation.felzenszwalb(lab, scale=2500, sigma=0.0, min_size=400)
    nseg = int(seg.max()) + 1
    log(f"{nseg} patches")
    # edge directions: 4x the gradient angle, so the two pairs of a rectangular field's sides add up instead of
    # cancelling; and 2x the angle, to tell the long sides from the short ones
    g = ndi.gaussian_filter(lab[..., 0] / 0.6 * 0.5 + 0.5 * np.abs(lab[..., 1]) + 0.5 * np.abs(lab[..., 2]), 0.7)
    gx = ndi.sobel(g, 1)
    gy = ndi.sobel(g, 0)
    mag = np.hypot(gx, gy)
    phi = np.arctan2(gy, gx)
    w = mag ** 1.5
    c4 = ndi.gaussian_filter(w * np.cos(4 * phi), 5.0)
    s4 = ndi.gaussian_filter(w * np.sin(4 * phi), 5.0)
    idx = np.arange(nseg)
    mc4 = ndi.mean(c4, seg, idx)
    ms4 = ndi.mean(s4, seg, idx)
    th = 0.25 * np.arctan2(ms4, mc4)          # a direction of the field's sides (as a gradient angle), mod 90
    # the long side: from the patch's own shape (second moments)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
    cnt = np.maximum(ndi.sum(np.ones_like(xx), seg, idx), 1)
    mx = ndi.sum(xx, seg, idx) / cnt
    my = ndi.sum(yy, seg, idx) / cnt
    sxx = ndi.sum(xx * xx, seg, idx) / cnt - mx * mx
    syy = ndi.sum(yy * yy, seg, idx) / cnt - my * my
    sxy = ndi.sum(xx * yy, seg, idx) / cnt - mx * my
    major = 0.5 * np.arctan2(2 * sxy, sxx - syy)   # long axis of the patch
    # gradient angle th means the edge runs along th + 90; the two candidate field directions:
    d1 = th + np.pi / 2
    d2 = th
    def adiff(a, b):
        return np.abs((a - b + np.pi / 2) % np.pi - np.pi / 2)
    use1 = adiff(d1, major) <= adiff(d2, major)
    fdir = np.where(use1, d1, d2) % np.pi
    # inside the 8 km detail square the 1 m picture often shows the real tracks and drill lines (LIDAR intensity):
    # where a patch's own stripes are clear, they choose which of the two side directions the field is farmed in
    tex = texture_dirs(seg, nseg, n)
    if tex is not None:
        tdir, tconf = tex
        sure = tconf > 0.3
        use_t1 = adiff(d1, tdir) <= adiff(d2, tdir)
        fdir = np.where(sure, np.where(use_t1, d1, d2) % np.pi, fdir)
        log(f"{int(sure.sum())} patches take their direction from the stripes in the 1 m picture")
    strength = np.hypot(mc4, ms4) / np.maximum(ndi.mean(w, seg, idx), 1e-6)
    # only farmland: not woods, towns, water or grassland (pasture and parks have no tramlines)
    farm = np.clip(1.0 - (lc[..., 0] + lc[..., 1] + lc[..., 2] + lc[..., 3]) * 1.5, 0.0, 1.0)
    farm_seg = ndi.mean(farm, seg, idx)
    ok = (farm_seg > 0.5) & (cnt >= 200) & (strength > 0.05)
    val = np.where(ok, 1 + np.round(fdir / np.pi * 254.0) % 255, 0).astype(np.uint8)
    out = val[seg]
    Image.fromarray(out, "L").save(os.path.join(WORLD, "fields_dir.png"), optimize=True)
    log(f"wrote fields_dir.png ({int(ok.sum())} field patches of {nseg})")


if __name__ == "__main__":
    what = sys.argv[1:] or ["detail", "dir"]
    if "dir" in what:
        field_directions()
    if "detail" in what:
        sharpen_detail()
