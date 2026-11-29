#!/usr/bin/env python3
"""Build a LEGO set for BrickLink Studio.

    python3 scripts/build_lego.py <slug>                       # make the next version
    python3 scripts/build_lego.py <slug> --changes "what changed"
    python3 scripts/build_lego.py <slug> --same                # rebuild the current version in place
    python3 scripts/build_lego.py <slug> --check               # checks only, writes nothing

Reads lego/<slug>/model.py (META, PARAMS, build(p) -> kit.Model) and writes
lego/<slug>/<version>/:
  <slug>-<v>.mpd       LDraw model with sub-models and steps: Studio > File > Import > Import LDraw
  parts.csv            parts list (LDraw and BrickLink numbers, colours, counts)
  bricklink.xml        BrickLink wanted list (upload at bricklink.com > Want > Upload)
  preview.png, view-*.png, stage-*.png   pictures (a set can add its own views with extra_views(model))
  view.bin.gz          light 3D mesh for the dashboard (gzip)
  <slug>-<v>.zip       all of the above with a README
and adds or updates the set in data/lego.json. Only the newest version is kept: older
version folders are deleted and remembered as one line each in the set's "history".
Needs the LDraw library (downloaded to ~/ldraw on first use), numpy, scipy and
Playwright (pre-installed) for the pictures.
"""
import argparse, csv, datetime, importlib.util, io, json, os, shutil, subprocess, sys, zipfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from lego import ldraw, kit, scene, check, rigidity   # noqa: E402

# LDraw colour code -> BrickLink colour id (the common ones)
BL_COLOUR = {0: 11, 1: 7, 2: 6, 3: 39, 4: 5, 5: 47, 6: 8, 7: 9, 8: 10, 14: 3, 15: 1, 19: 2, 25: 4, 28: 69,
             70: 88, 71: 86, 72: 85, 272: 63, 320: 59, 47: 12, 40: 13, 36: 17, 182: 98, 179: 95, 191: 110,
             322: 156, 379: 55, 148: 77, 326: 120, 84: 150, 226: 103, 27: 34, 92: 28, 73: 62, 85: 89,
             10: 36, 288: 80, 330: 155, 378: 48, 321: 153, 484: 68}

VIEWS = [
    {"name": "preview", "dir": [1.0, -1.35, 0.85], "w": 1200, "h": 900, "fov": 22, "zoom": 1.35},
    {"name": "view-front", "dir": [0.0, -1.0, 0.22], "w": 900, "h": 680, "fov": 22, "zoom": 1.3},
    {"name": "view-side", "dir": [1.0, 0.0, 0.22], "w": 900, "h": 680, "fov": 22, "zoom": 1.3},
    {"name": "view-back", "dir": [-0.8, 1.2, 0.75], "w": 900, "h": 680, "fov": 22, "zoom": 1.3},
    {"name": "view-top", "dir": [0.0, -0.02, 1.0], "w": 900, "h": 680, "fov": 22, "zoom": 1.3},
]


def load_set(slug):
    path = os.path.join(ROOT, "lego", slug, "model.py")
    spec = importlib.util.spec_from_file_location(f"legoset_{slug.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def params_values(P):
    return {k: v["value"] for k, v in P.items()}


def parts_list(model):
    cnt = Counter((pid, c) for pid, c, *_ in model.walk())
    rows = []
    cols = ldraw.colours()
    for (pid, c), n in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0])):
        h = ldraw.header(pid) or {"title": "?", "bricklink": None, "category": "?"}
        base = pid[:-4] if pid.endswith(".dat") else pid
        bl = h["bricklink"] or base.split("-f")[0]
        rows.append({"ldraw": base, "bricklink": bl, "name": h["title"].lstrip("~=_"), "category": h["category"],
                     "colour": c, "colour_name": cols.get(c, {}).get("name", str(c)), "bl_colour": BL_COLOUR.get(c),
                     "qty": n})
    return rows


def write_csv(rows, path):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["LDraw part", "BrickLink part", "Name", "Colour", "LDraw colour", "BrickLink colour", "Qty"])
        for r in rows:
            w.writerow([r["ldraw"], r["bricklink"], r["name"], r["colour_name"], r["colour"], r["bl_colour"] or "", r["qty"]])


def write_xml(rows, path):
    out = ["<INVENTORY>"]
    for r in rows:
        out.append("  <ITEM><ITEMTYPE>P</ITEMTYPE><ITEMID>%s</ITEMID>%s<MINQTY>%d</MINQTY></ITEM>" % (
            r["bricklink"], f"<COLOR>{r['bl_colour']}</COLOR>" if r["bl_colour"] else "", r["qty"]))
    out.append("</INVENTORY>")
    with open(path, "w") as fh:
        fh.write("\n".join(out) + "\n")


def stages(main):
    """Cumulative models at each STEP of the main model (for the build-stage pictures)."""
    cuts = [i for i, it in enumerate(main.items) if it[0] == "step"]
    out = []
    for n, i in enumerate(cuts):
        m = kit.Model(f"stage{n}")
        m.items = main.items[:i]
        out.append((main.items[i][1] or f"Stage {n + 1}", m))
    return out


def render(model, prefix, views, lowres=True):
    T, rgb = scene.triangles(model, lowres=lowres)
    binp = prefix + "mesh.bin"
    scene.write_bin(binp, T, rgb)
    vj = prefix + "views.json"
    with open(vj, "w") as fh:
        json.dump(views, fh)
    subprocess.run(["node", os.path.join(HERE, "lego", "render.js"), binp, prefix, vj], check=True)
    os.remove(vj)
    return binp, len(T)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--changes", default=None)
    ap.add_argument("--same", action="store_true", help="rebuild the current version instead of making a new one")
    ap.add_argument("--check", action="store_true", help="only build and check, write nothing")
    a = ap.parse_args()

    ldraw.ensure_library()
    mod = load_set(a.slug)
    p = params_values(mod.PARAMS)
    model = mod.build(p)
    info = getattr(mod.build, "info", {})

    rep = check.run(model)
    print(f"{rep['parts']} parts, {len(set(pid for pid, *_ in model.walk()))} different")
    for k in ("missing", "moved"):
        if rep[k]:
            print(f"  {k.upper()}: {', '.join(rep[k])}")
    print(f"  overlaps: {len(rep['overlaps'])}   loose parts: {len(rep['loose'])}   separate pieces: {rep['pieces']}")
    for o in rep["overlaps"][:40]:
        print(f"    overlap {o['a']} / {o['b']} by {o['depth']} LDU at {o['at']}")
    for o in rep["loose"][:20]:
        print(f"    loose {o['part']} at {o['at']}")
    for g in rep.get("separate_groups", []):
        print(f"    separate group of {g['parts']} parts, e.g. {g['example']} at {g['at']}")
    con = check.connections(model)
    print(f"  connections: {len(con['illegal'])} studs off the grid, {len(con['unheld'])} parts held by nothing, "
          f"{len(con['half_pins'])} pins/axles in fewer than two parts, {len(con['pin_in_axle_hole'])} pins in axle holes, "
          f"{len(con['duplicates'])} doubled parts; held together as {con['pieces']} piece(s)")
    for k in ("illegal", "unheld", "half_pins", "pin_in_axle_hole", "duplicates"):
        for e in con[k][:15]:
            print(f"    {k}: {e}")
    for g in con["groups"]:
        print(f"    not attached to the rest: {g['parts']} parts, e.g. {g['example']} at {g['at']}")
    stiff = None
    if not rep["missing"] and con["pieces"] == 1:
        stiff = rigidity.analyse(model)
        print(f"  stiffness: {stiff['mechanisms']} way(s) the model can still move or fold "
              f"({len(stiff['spinners'])} parts can only spin on one stud or pin, e.g. round bricks)")
        for k_, gr in enumerate(stiff["groups"][:10]):
            print(f"    can move: {gr['dof']} way(s): " + "; ".join(rigidity.describe(stiff, r) for r in gr["blocks"][:3]))
    if info:
        print("  info:", json.dumps(info))
    if rep["missing"]:
        sys.exit("Unknown part numbers: fix them before building.")
    bad = len(rep["overlaps"]) + sum(len(con[k]) for k in ("illegal", "unheld", "pin_in_axle_hole", "duplicates")) \
        + (con["pieces"] - 1)
    if a.check:
        print("  RESULT:", "all checks passed" if bad == 0 and not con["half_pins"] else "NOT ready to publish")
        return
    if bad:
        sys.exit("Not built: fix the problems above first (overlaps, illegal placements, or parts not attached).")

    db_path = os.path.join(ROOT, "data", "lego.json")
    db = json.load(open(db_path)) if os.path.exists(db_path) else []
    entry = next((e for e in db if e["slug"] == a.slug), None)
    today = datetime.date.today().isoformat()
    if entry is None:
        nums = [int(e["id"].split("-")[1]) for e in db]
        entry = {"id": f"LG-{(max(nums) + 1) if nums else 1:03d}", "slug": a.slug, "status": "ready_for_studio",
                 "notes": "", "build_log": [], "versions": []}
        db.append(entry)
    # Only the newest version of a set is kept (Sam, 28 Nov 2026): older ones live on as a line in "history".
    nums = [int(v["v"][1:]) for v in entry["versions"] + entry.get("history", []) if v["v"][1:].isdigit()]
    if a.same and entry["versions"]:
        ver = entry["versions"][-1]["v"]
    else:
        ver = f"v{max(nums, default=0) + 1}"
    outdir = os.path.join(ROOT, "lego", a.slug, ver)
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    os.makedirs(outdir)
    rel = lambda f: f"lego/{a.slug}/{ver}/{f}"
    name = f"{a.slug}-{ver}"

    mpd = os.path.join(outdir, name + ".mpd")
    kit.write_mpd(model, mpd)
    rows = parts_list(model)
    write_csv(rows, os.path.join(outdir, "parts.csv"))
    write_xml(rows, os.path.join(outdir, "bricklink.xml"))
    shutil.copy(os.path.join(ROOT, "lego", a.slug, "model.py"), os.path.join(outdir, "model.py"))

    # pictures
    tmp = os.path.join(outdir, "_")
    binp, ntri = render(model, tmp, VIEWS)
    for v in VIEWS:
        os.replace(tmp + v["name"] + ".png", os.path.join(outdir, v["name"] + ".png"))
    os.remove(binp)
    extra = []
    if hasattr(mod, "extra_views"):              # e.g. LG-003 split in two: [(name, model, view), ...]
        for vname, vmodel, view in mod.extra_views(model):
            b, _ = render(vmodel, tmp, [dict(view, name=vname)])
            os.remove(b)
            os.replace(tmp + vname + ".png", os.path.join(outdir, vname + ".png"))
            extra.append(vname)
    Tl, rgbl = scene.triangles(model, lowres=True, lite=True)
    scene.write_bin(os.path.join(outdir, "view.bin.gz"), Tl, rgbl, gz=True)
    stage_list = []
    for n, (title, sm) in enumerate(stages(model)):
        if sm.count() == 0:
            continue
        sv = [{"name": f"stage-{n + 1}", "dir": [1.0, -1.35, 0.85], "w": 600, "h": 450, "fov": 22, "zoom": 1.3}]
        b, _ = render(sm, tmp, sv)
        os.remove(b)
        os.replace(tmp + f"stage-{n + 1}.png", os.path.join(outdir, f"stage-{n + 1}.png"))
        stage_list.append({"title": title, "img": rel(f"stage-{n + 1}.png"), "parts": sm.count()})

    # size
    import numpy as np
    pts = np.array([pos for _, _, pos, _, _ in model.walk()])
    T, _ = scene.triangles(model, lowres=True)
    P = T.reshape(-1, 3)
    lo, hi = P.min(0), P.max(0)
    size_ldu = (hi - lo)
    size = {"studs": [round(float(s) / 20, 1) for s in size_ldu], "cm": [round(float(s) * 0.04, 1) for s in size_ldu]}

    readme = f"""{mod.META['title']} ({entry['id']}, {ver})
Made for BrickLink Studio by the SmartMotion Dashboard's LEGO workshop.

FILES
  {name}.mpd     The model. In Studio: File > Import > Import LDraw file, pick this file.
                 Each sub-model (corner, leg, tower...) shows as its own part of the instructions.
  parts.csv      Parts list: {rep['parts']} parts, {len(rows)} different part and colour lines.
  bricklink.xml  Wanted list for bricklink.com (Want > Upload). Studio can also make one: File > Export as > BrickLink XML.
  model.py       The design source.

MAKING INSTRUCTIONS IN STUDIO
  1. Import the .mpd file.  2. Click "Instructions" (top bar).  3. Studio uses the steps and sub-models in the file;
  check each page, then Export as PDF.
  Run Studio's stability check first (in the Instructions view) and tell Claude what it flags.

SIZE  about {size['cm'][0]} x {size['cm'][1]} x {size['cm'][2]} cm ({size['studs'][0]} x {size['studs'][1]} studs, {size['studs'][2]} studs high)
SCALE {mod.META.get('scale', '')}

CHECK BEFORE BUILDING
""" + "\n".join("  - " + x for x in mod.META.get("assumptions", [])) + "\n"
    with open(os.path.join(outdir, "README.txt"), "w") as fh:
        fh.write(readme)
    zpath = os.path.join(outdir, name + ".zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in (name + ".mpd", "parts.csv", "bricklink.xml", "model.py", "README.txt", "preview.png"):
            z.write(os.path.join(outdir, f), f"{name}/{f}")

    cols = Counter()
    hexes = {}
    for r in rows:
        cols[r["colour_name"]] += r["qty"]
        hexes[r["colour_name"]] = ldraw.colours().get(r["colour"], {}).get("hex", "#888888")
    vrec = {
        "v": ver, "date": today, "changes": a.changes or ("First version" if ver == "v1" else ""),
        "mpd": rel(name + ".mpd"), "zip": rel(name + ".zip"), "parts_csv": rel("parts.csv"), "xml": rel("bricklink.xml"),
        "preview": rel("preview.png"), "views": [rel(v["name"] + ".png") for v in VIEWS[1:]] + [rel(n + ".png") for n in extra],
        "view": rel("view.bin.gz"),
        "stages": stage_list, "source": rel("model.py"),
        "pieces": rep["parts"], "lines": len(rows), "colours": [{"name": k, "qty": v, "hex": hexes[k]} for k, v in cols.most_common()],
        "size": size, "triangles": int(len(Tl)),
        "checks": {"overlaps": len(rep["overlaps"]), "loose": len(con["unheld"]), "pieces": con["pieces"],
                   "missing": rep["missing"], "moved": rep["moved"], "illegal": len(con["illegal"]),
                   "half_pins": len(con["half_pins"]), "pin_in_axle_hole": len(con["pin_in_axle_hole"]),
                   "connection_check": True,
                   "can_move": stiff["mechanisms"] if stiff else None,
                   "spin_only": len(stiff["spinners"]) if stiff else None},
        "info": info,
        "top_parts": [{"name": r["name"], "ldraw": r["ldraw"], "colour": r["colour_name"], "qty": r["qty"]} for r in rows[:12]],
    }
    hist = [h for h in entry.get("history", []) if h["v"] != ver]
    for old_v in entry["versions"]:
        if old_v["v"] != ver and not any(h["v"] == old_v["v"] for h in hist):
            hist.append({"v": old_v["v"], "date": old_v["date"], "changes": old_v.get("changes", "")})
    hist.append({"v": ver, "date": today, "changes": vrec["changes"]})
    entry["history"] = sorted(hist, key=lambda h: int(h["v"][1:]))
    entry["versions"] = [vrec]
    entry["current"] = ver
    for d_ in os.listdir(os.path.join(ROOT, "lego", a.slug)):
        full = os.path.join(ROOT, "lego", a.slug, d_)
        if os.path.isdir(full) and d_ != ver and d_[:1] == "v" and d_[1:].isdigit():
            shutil.rmtree(full)
    for k in ("title", "category", "section", "summary", "purpose", "scale", "source", "steps", "learning", "assumptions"):
        if k in mod.META:
            entry[k] = mod.META[k]
    entry["params"] = [{"key": k, **v} for k, v in mod.PARAMS.items()]
    entry["updated"] = today
    with open(db_path, "w") as fh:
        json.dump(db, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(f"Built {rel('')}  ({rep['parts']} parts; zip {os.path.getsize(zpath) // 1024} KB; view.bin "
          f"{os.path.getsize(os.path.join(outdir, 'view.bin.gz')) // 1024} KB)")


if __name__ == "__main__":
    main()
