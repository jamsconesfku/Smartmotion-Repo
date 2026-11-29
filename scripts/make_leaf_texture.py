#!/usr/bin/env python3
"""Make godot/assets/textures/leaves_col.png (v1.24.0): one clump of broadleaf twigs and leaves on a see-through
background, drawn in code (no outside picture, so nothing to licence). The near trees are built from many cards with
this picture on them (real_scenery.gd _card_tree_mesh, shaders/tree_leaf.gdshader).

RGB is a brightness pattern around mid grey (each tree's own colour is multiplied in by the shader), with a little
yellow and blue-green variation between leaves, lighter midribs and darker leaves underneath. A holds the leaf shapes.
The colour under the see-through part is spread out from the leaves, so the mipmaps (the smaller copies the graphics
card uses far away) don't get dark edges.

Run: python3 scripts/make_leaf_texture.py   (a few seconds; needs numpy, pillow, scipy)
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "godot", "assets", "textures", "leaves_col.png")
N = 512           # final size
SS = 3            # drawn 3x bigger and shrunk, for smooth edges
S = N * SS
rng = random.Random(7)


def leaf(draw, cx, cy, ang, length, width, col):
    """A pointed oval leaf from its stalk end (cx, cy) along ang, with a lighter midrib."""
    pts = []
    for i in range(25):
        t = i / 24.0
        w = width * math.sin(math.pi * t) ** 0.8 * (1.0 - 0.25 * t)
        pts.append((t * length, w))
    pts += [(x, -y) for x, y in reversed(pts)]
    ca, sa = math.cos(ang), math.sin(ang)
    poly = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]
    draw.polygon(poly, fill=col)
    rib = tuple(min(255, int(c * 1.18)) for c in col[:3]) + (255,)
    draw.line([(cx, cy), (cx + length * 0.85 * ca, cy + length * 0.85 * sa)], fill=rib, width=max(1, SS))


def main():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = S / 2.0
    # twigs: from the bottom middle, branching out towards the edges of the clump
    twigs = []
    def twig(x, y, ang, length, w, depth):
        x2, y2 = x + math.cos(ang) * length, y + math.sin(ang) * length
        d.line([(x, y), (x2, y2)], fill=(70, 56, 40, 255), width=max(1, int(w)))
        twigs.append((x, y, x2, y2))
        if depth > 0:
            for _ in range(rng.choice((2, 2, 3))):
                twig(x2, y2, ang + rng.uniform(-0.75, 0.75), length * rng.uniform(0.55, 0.75), w * 0.7, depth - 1)
    twig(c, S * 0.98, -math.pi / 2, S * 0.3, 5 * SS, 4)
    # leaves along the twigs, then a fill of loose leaves so the clump reads as one mass with a ragged edge
    def leaf_at(x, y):
        r = math.hypot(x - c, y - c) / (S * 0.5)
        if r > 0.97:
            return
        size = S * rng.uniform(0.03, 0.05) * (1.0 - 0.3 * r)
        shade = rng.uniform(0.62, 1.0) * (1.0 - 0.25 * r * rng.random())
        hue = rng.uniform(-1, 1)
        base = np.array([118, 128, 110]) * shade
        base += np.array([14, 8, -10]) * max(hue, 0) + np.array([-8, 2, 10]) * max(-hue, 0)
        col = tuple(int(np.clip(v, 0, 255)) for v in base) + (255,)
        leaf(d, x, y, rng.uniform(0, 2 * math.pi), size, size * rng.uniform(0.3, 0.42), col)
    for (x1, y1, x2, y2) in twigs:
        for _ in range(14):
            t = rng.random()
            leaf_at(x1 + (x2 - x1) * t + rng.gauss(0, S * 0.02), y1 + (y2 - y1) * t + rng.gauss(0, S * 0.02))
    for _ in range(1100):
        a = rng.uniform(0, 2 * math.pi)
        r = (rng.random() ** 0.75) * S * 0.45 * (1.0 + 0.12 * math.sin(5 * a + 1.0))
        leaf_at(c + math.cos(a) * r, c + math.sin(a) * r * 0.95)
    small = img.resize((N, N), Image.LANCZOS)
    a = np.asarray(small).astype(np.float32)
    alpha = a[..., 3] / 255.0
    rgb = a[..., :3] / np.maximum(alpha[..., None], 1e-3)          # un-premultiply the smoothed edges
    # spread the leaf colours into the see-through part (nearest leaf), so far-away mipmaps keep their colour
    inside = alpha > 0.5
    _, (iy, ix) = ndi.distance_transform_edt(~inside, return_indices=True)
    rgb = np.where(inside[..., None], rgb, rgb[iy, ix])
    out = np.dstack([np.clip(rgb, 0, 255), alpha * 255.0]).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(OUT, optimize=True)
    print("wrote", os.path.normpath(OUT), "coverage %.0f%%" % (100 * inside.mean()),
          "mean rgb", np.round(rgb[inside].mean(0) / 255.0, 3))


if __name__ == "__main__":
    main()
