"""Starter LEGO set: copy to lego/<slug>/model.py and change it.

Build it with:  python3 scripts/build_lego.py <slug> --check   (checks only)
                python3 scripts/build_lego.py <slug>           (makes the next version)

Kit frame: x right, y back (away from you), z up, in LDU: 1 stud = 20, plate = 8, brick = 24.
"""
from lego.kit import Model, rz, axes, I3, STUD, PLATE, BRICK

META = {
    "title": "Example set",
    "category": "Examples",
    "summary": "A one-line description shown on the set's card.",
    "purpose": "Why we want it.",
    "scale": "Minifigure scale",
    "steps": ["What was done, in plain English, one line per design step."],
    "learning": ["Anything this set taught that will help the next one."],
    "assumptions": ["Anything Sam should check before building."],
}

PARAMS = {
    "colour": {"value": "dark_blue", "unit": "", "label": "Main colour"},
}


def build(p):
    main = Model("example-set", META["title"])

    # a sub-model: built once, placed twice (Studio explains it once)
    pillar = Model("pillar", "Pillar")
    for c in range(3):
        pillar.add("3003", p["colour"], (0, 0, BRICK * (c + 1)))      # 2x2 brick, top face at z
    pillar.step("Pillar")

    main.add("3958", "lbg", (0, 0, PLATE))                            # 6x6 plate, top at z = 8
    main.step("Base plate")
    for x in (-40, 40):
        main.place(pillar, (x, 0, PLATE))
    main.step("Two pillars")
    main.add("3034", "orange", (0, 0, PLATE + 3 * BRICK + PLATE))      # 2x8 plate across the top
    main.step("Top")
    return main
