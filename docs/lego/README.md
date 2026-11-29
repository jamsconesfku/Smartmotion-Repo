# LEGO design (BrickLink Studio sets)

Claude designs LEGO sets in code; Sam opens them in **BrickLink Studio** to check them, make the building instructions and buy the parts. Everything lives in the **LEGO Design** workspace of the SmartMotion Dashboard (switch at the top of the menu, or add `#lego` to the dashboard link).

## How it works
1. Sam asks for a set in a Claude Code chat (what it is, scale or size, style, colours) and sends what he has: a CAD file, photos, drawings.
2. Claude writes the set as Python in `lego/<slug>/model.py` using the kit in `scripts/lego/` and builds it with `python3 scripts/build_lego.py <slug>`.
3. The build makes the Studio file (LDraw `.mpd` with sub-models and steps), a parts list, a BrickLink wanted list, pictures, build-stage pictures and a light 3D view, checks the model, and adds or updates the set in `data/lego.json`.
4. Sam imports the `.mpd` into Studio (File › Import › Import LDraw file), runs Studio's stability check, makes the instructions, and reports back. Changes become a new version (v2, v3…) that replaces the old one: only the newest version's files are kept, and each earlier version is one line in the set's `history`.

## Files
- `lego/<slug>/model.py`: the design. `META` (title, category, summary, purpose, scale, source, steps, learning, assumptions), `PARAMS` (things Sam can ask to change, e.g. colours) and `build(p)` returning a `kit.Model`. The build also reads `build.info` (a dict of design numbers worth showing) if `build()` sets it.
- `lego/<slug>/<version>/`: the output of the newest version (older folders are deleted): `<slug>-<v>.mpd`, `parts.csv`, `bricklink.xml`, `preview.png`, `view-front|side|back|top.png`, `stage-N.png`, `view.bin.gz`, the ZIP, `model.py`, `README.txt`.
- `data/lego.json`: the library the dashboard reads. `status` is one of `idea`, `designing`, `ready_for_studio`, `in_studio`, `instructions_done`, `built`, `needs_changes`, `archived`, plus `notes` and `build_log` entries (`{date, version, note}`).
- `scripts/lego/ldraw.py`: reads the official LDraw parts library (downloaded to `~/ldraw` on first use, about 600 MB; not in the repo).
- `scripts/lego/kit.py`: the authoring kit. Frame: x right, y back (away from you), z up, in LDU (1 stud = 20, 1 plate = 8, 1 brick = 24). `Model.add(part, colour, pos, rot)`, `place(submodel, pos, rot)`, `step(note)`, helpers `beam()`, `pin()`, `axes()`, `rx/ry/rz`.
- `scripts/lego/check.py`: `run()` checks part numbers and overlapping parts; `connections()` checks every connection like a builder would: every brick, plate and tile sits squarely on studs (nothing off the grid or at an angle it can't hold), every pin and axle goes into real holes of two parts (no round pin in a cross-shaped axle hole), no part is doubled, and, following real connections only, the whole model holds together as one piece. Studs and holes come from the parts library's own drawings (plus a small table in `ldraw.py` for holes the library draws as plain cylinders). `build_lego.py` refuses to publish a set that fails.
- `scripts/lego/rigidity.py`: the stiffness check (run by every build, reported, not blocking). It treats one stud or one round pin as a hinge, an axle in a round hole as a sliding hinge (unless the part is sandwiched between two others on the axle), and an axle in a cross-shaped hole as locked; parts locked together become rigid blocks, and a small linear-algebra model of the blocks and hinges counts every way the model can still move and names the parts. Round pieces and 1x1s on a single stud that can only spin in place are counted separately. Aim for 0 ways to move unless the set is meant to move.
- `scripts/lego/render.js`: pictures with three.js in headless Chromium.
- `scripts/lego/template_model.py`: a small starter set to copy for a new one.

## Making a new set quickly
1. `mkdir lego/<slug> && cp scripts/lego/template_model.py lego/<slug>/model.py`, then edit `META`, `PARAMS` and `build()`.
2. Iterate with `python3 scripts/build_lego.py <slug> --check` (no files written) until it reports 0 overlaps, 0 loose parts and 1 piece. Look at the pictures: build once, open `lego/<slug>/v1/preview.png` and the views. Use `--same` to rebuild the current version in place while still working on it.
3. Build sub-models for anything repeated (legs, corners, wheels): Studio explains each once.
4. Put a `step()` after every logical stage; the main model's steps become the dashboard's build-stage pictures.
5. Check part numbers with `ldraw.header("<part>.dat")`: avoid titles starting `~Moved` (use the new number) and check where a part's holes are (render it with a pin through each hole) before relying on it.

## Kit tips learned so far
- **Never let a part turned to a different angle rest on another part's studs.** Where two grids meet (120° joins, crossing hub plates), leave a one-plate gap and join them only by a pin through both (LG-002 corner nodes and hub).
- Plates laid end to end don't hold each other: every row needs a layer above or below that crosses its joints, and 1-wide rows side by side need 2-wide pieces somewhere to tie them together.
- An axle has to reach into the far face of a cross block (the hole is checked at the block's face), so give it a stud more than you think.
- A rod (axle) sliding through cross blocks gives any leg length, so a model can sit at the real height (LG-002).
- Technic beams in LDraw lie flat with holes vertical and length along the kit's y axis; pins and axles lie along x. Thick straight beams only come in odd lengths (1, 3, 5 … 15) plus 2.
- Bricks and plates have their origin at the top face; studs (4 LDU) are ignored by the overlap check.
- Technic bricks (1xN with holes) have their holes 10 LDU below the top, between the studs.
- **120° symmetry on a square grid:** 15 studs along one grid is 12.99 studs across the other after turning 120° (15 × 0.866). Joins between modules turned 120° go at those points; a triangle of hinged sides (one pin or stud at each corner) is exact for any side length.
- **Bent liftarms at 53.13°** (3-4-5 triangle) keep every hole on the grid: 3 across, 4 up per 5 holes.
- Use common parts with plain LDraw numbers. LDraw "shortcut" assemblies such as the linear actuator `40918-f1` did **not** open in Studio (Sam, 28 Nov 2026: the six legs were missing) and the half bush `32123b` showed as "?". v2 legs are beams and pins only.
- Round parts can sit at any angle on one stud; square parts at 60° to each other need about 28 LDU between centres.
- **One stud or one pin is a hinge.** A joint only locks with two studs, two pins on different lines, or an axle in a cross-shaped hole. A 2-hole thick liftarm `60483` (one cross-shaped hole) or a round plate `4032a` puts a cross-shaped hole wherever you need one (LG-002 v4: frame corners, tower tops, hoop).
- A part on an axle in a round hole can turn and slide; sandwich it between two other parts on the axle so it can't slide.
- A frame of "tubes": `member()` in LG-002's model makes each tube from two Technic beams pinned together; it picks the beam lengths so every beam overlaps the other layer by two holes or more (a one-hole overlap takes one pin and folds) and puts two pins in every overlap. Beams at any angle join a flat frame or a deck through a cross block (`6536`) on an upright axle: its sideways pin hole takes the beam's pin.
- Flat beam frames hinged on one axle at each corner close exactly whatever the angles (LG-002's hexagon); a 5-12-13 or 3-4-5 triangle keeps both ends of a sloping beam on the grid so it can be pinned at both ends.
- Build the sub-model's own frame as a proper turn (x along the part, y to its left); a frame with y to the right comes out mirrored.
- Curved slopes (2x1 `11477`, 2x2 `15068`, 4x1 `61678`) are high at their local +y end and curve down towards -y; `11477` and `15068` have their origin at the bottom face, `61678` at the top. `curved()` in LG-002's model lays them along an edge.
- `cap()` in LG-002's model tiles the bare studs a sub-model leaves showing (the review found about 300). Check the pictures for studs before publishing: a smooth model looks far more like the real thing.

## Sections
The LEGO sets page has two sections: **Simulator models** (models of our rigs) and **Other sets** (anything not for the business). A set's `META["section"]` is `"sim"` or `"other"`; sets without one go by their category.

## Big brick-built models (voxel.py)
For large shapes made of ordinary bricks (ships, buildings), describe the shape as cells (one stud square, one plate high) and let `scripts/lego/voxel.py` choose the parts:
- `cells[(x, y, z)] = (colour, kind)`: kind `"s"` (wall: brick or plate), `"p"` (plate only: floors, decks, roofs), `"t"` (tile on top).
- `voxel.pack(cells)` lays the largest plates first on floors and decks (alternate layers turned 90° so they cross), then fills walls with the longest bricks that sit across two parts below (staggered joints), and finally lifts out and re-packs any small group that isn't joined to the rest.
- `voxel.ring(set, width)` gives the outer wall of a layer; `voxel.add_parts(model, parts, origin)` adds the result to a kit Model.
- `pack(cells, brick_z=...)` fixes the layers where bricks may start, so every course of a wall lines up; without it the courses drift and the gaps fill with 1 x 1 bricks and plates. The packer penalises a brick end that sits over a joint below (a straight joint) and `voxel.joints(parts, cells)` reports how many are left; only the joints at a brick's ends count, not the seam between the two rows of a two-stud wall.
- `pack(..., allow=fn)` limits the parts to a list you choose (`fn(kind, (short, long), colour)`): use it to keep a set cheap. Studio's Model › Model Info shows each part's BrickLink price; an 8 x 16 plate or a rare colour can cost pounds where 2 x 4 bricks and medium plates cost pennies.
- A set can add pictures of its own with `extra_views(model)` in its model.py, returning `[(name, model, view), ...]`; the build renders them and lists them with the standard views (LG-003's "Split in two" and "The break, close up"; add a caption for a new name in `viewNames` in the dashboard).
- A model that comes apart (LG-003): give each piece its own group, keep the join the same at every height so no stud holds one piece to the other, and lock it with an axle through alternating Technic holes from both pieces, like a hinge pin. `pack(brick_z=fn)` can take a function when brick courses start at different heights in different places.
- `voxel.HIDDEN` cells (nobody sees them) join a part of any colour, and parts made only of them get one colour (`add_parts(hidden=...)`, light bluish grey), so Sam can select every unseen part in Studio. LG-003 works out what's seen by flooding the open air round the model (with the boat deck lifted off) and counting the break faces.
- A colour can be a `(colour, group)` pair: parts never join cells of different groups. Use it for sections that lift off (LG-003's boat deck): they only sit on the studs below and nothing crosses their edges.
- To lean a part (LG-003's funnels), pin it through Technic bricks with holes (`6541`) to a mount beside it, with a gap below so it can turn; never rest it on studs at an angle.
- Lessons from LG-003: decks must be plates that reach over the wall tops (two layers thick so they stay flat over a hollow hull); put a cross wall (bulkhead) under every step in the deck line; where the outline steps outwards every course (a ship's bow and stern below the waterline), make the wall two studs thick or the steps end up joined only to each other.

## Map pictures (LG-004)
- Flat pictures are not voxel models: one 16 x 16 plate per panel and the picture packed on top, biggest pieces first, inside each panel (no piece crosses a panel edge, so each panel can be built on its own like a LEGO Art panel). Panels are joined by 4 x 4 plates under the corners where four meet, and by a frame base four studs wide under the outside edge.
- Map data: OS OpenMap Local (roads with their class, buildings, woods, water) from `~/ukdata/oml` (the download `scripts/build_roads.py` uses), OpenStreetMap from `api.openstreetmap.org/api/0.6/map?bbox=...` (Overpass is blocked here), Sentinel-2 from earth-search (`make_map.py --fetch-s2`). All are free for commercial use with credit (LIC-10, LIC-16, OpenStreetMap ODbL).
- Plates (studs) for things that grow and tiles for things made or wet reads like a map and costs less than tiling everything.
- 3D buildings on a map (v2): each stud goes to the building that covers most of it; the ground under a building is a plate so its bricks have studs; a road wins over a building that touches it; each building is packed on its own (`voxel.pack(building_cells(b))`), so buildings never join each other.
- Satellite dark green is a hedge only where it's thin (survives no 3 x 3 erosion); a wide dark patch is a dark crop.

## Sets
| ID | Set | Notes |
|---|---|---|
| LG-004 | Colne Engaine in 3D (`lego/colne-map`) | Other sets. v2 (Sam, 29 Nov 2026): just Colne Engaine, the village with Pebmarsh Road and Station Road, 112 x 176 studs at 8.4 m per stud (about 93 x 144 cm with the frame), with every building as a little block (brick walls, tile roof; church two bricks with a three-brick tower; pub and shop roofs in their key colours). `make_map.py` turns OS OpenMap Local, OpenStreetMap and a Sentinel-2 summer picture into `map.json` (ground colour per stud plus the buildings); `model.py` builds 77 panels of 16 x 16 joined by 4 x 4 plates under the corners, the buildings (each packed on its own by `voxel.pack`) and a dark blue frame. v3: roads grey (dark grey roads, light grey side streets). v1 was a flat map of the whole valley with close-ups of Colne Engaine and Earls Colne. |
| LG-003 | RMS Titanic, 1:200 (`lego/titanic`) | Other sets. 1.35 m long, 5,118 pieces, cheap common parts only (`CHEAP` in its model.py). Boat-shaped hull (red below the waterline, round bilge, cut-up stern), open inside underneath; two cradle stands shaped to the hull. Splits between funnels 3 and 4 along a jagged break, locked by two 16-long Technic axles through alternating Technic 1 x 1 bricks of both halves. Unseen parts all light bluish grey (`voxel.HIDDEN`). Three minifigure cabins under a lift-off boat deck; yellow funnels leaning back 5° on friction pins. v5 (Sam, 28 Nov 2026). |
| LG-002 | SmartMotion 6-DOF simulator, large model (`lego/sim-6dof-xl`) | About 1:3, 4,197 pieces, about 77 x 66 x 60 cm, laid out tube by tube from the CAD. Base with the real proportions (box-section ducts, round corner nodes, centre box, gussets); platform frame of light grey Technic beams (two beams per tube): hexagon bottom frame, six legs leaning out to three tower tops, front hoop, navy cowls, floor in the CAD's shape; round actuators; bucket seat. v3: frame redone after Sam's review of v2. v4: every joint locked; the stiffness check finds nothing that can fold. |
| LG-001 | SmartMotion 6-DOF motion simulator (`lego/sim-6dof`) | About 1:9, 561 pieces, from Sam's CAD (DOC-10). Six beam-built actuator legs on swivel blocks; platform pose solved from the leg lengths. v3: smooth grey tower tops and mounts after Sam's Studio check of v2. |

## The simulator set (LG-001): measurements from the CAD (DOC-10)
| Item | Real (mm) | Model |
|---|---|---|
| Base: long ducts | 120 × 120, 1,700 long, centre line 779 from the middle | 2-layer Technic beams, 22 studs between joins |
| Base: short sides / spokes ("T ducts") | short side 604 long at 1,096 out; spoke from 340 to 1,046 | T-shaped corner modules, 15 studs out |
| Centre box | hexagon, long faces 573 at 289 out, 410 high | panels and brick walls carried by the hub tongues |
| Actuator pivots | base (±637, 783, 255) and turned 120°; platform (±50, 702, 1,143) | base pivots on long-side holes 2 and 20; platform pivots under the tower mounts |
| Leg, pivot to pivot | 1,068 | 15L beam: 280 LDU (1,008 mm at 1:9), tube and motor beams alongside |
| Platform floor | 802–860 high | floor triangle of 19 studs, deck plates and tiles |
| Towers (act mounts) | tops 1,245, mounts 1,150–1,205 | navy walls with rounded corner posts and light grey tops; Technic plate mounts with a 2x3 tile on top and a pin-down plate underneath for the swivel block |
| Front hoop | rises 328 from the front tower tops, top bar 613 wide | 53° bent liftarms and a 5L top bar |

Not in the CAD and added from the rig specification: seat, stick (on the front column from the CAD), throttle, pedals.

Ideas for later: belt covers on the actuators, the seventh motor (belt tensioner) on the back tower, gussets under the base mounts, a display stand with a nameplate.
