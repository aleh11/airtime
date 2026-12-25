#!/usr/bin/env python3
"""Simple STEP bodies for parts KiCad has no model for. Outlines only, from the makers' drawings.
The slide switch height and the ferrite rod are nominal: they are for looking at, not for measuring."""
from pathlib import Path
import cadquery as cq

OUT = Path(__file__).resolve().parents[1] / "lib/airtime.3dshapes"
OUT.mkdir(parents=True, exist_ok=True)
C = cq.Color


def box(w, d, h, z=0, x=0, y=0):
    return cq.Workplane("XY").box(w, d, h, centered=(True, True, False)).translate((x, y, z))


def save(name, parts):
    a = cq.Assembly(name=name)
    for shape, col in parts:
        a.add(shape, color=C(*col))
    a.export(str(OUT / f"{name}.step"))


BLACK, METAL, WHITE = (.12, .12, .12), (.75, .75, .75), (.9, .9, .88)
legs = [(box(1.9, .7, .2, 0, sx * 3.9, sy * 2.23), METAL) for sx in (-1, 1) for sy in (-1, 1)]
save("SW_Push_TE_FSM6JSMA", legs + [(box(6, 6, 3.5), BLACK),
     (cq.Workplane("XY").circle(1.75).extrude(3.51).translate((0, 0, 3.5)), BLACK)])
legs = [(box(.5, 1.4, .2, 0, x, sy * 2.6), METAL) for x in (-2.5, 0, 2.5) for sy in (-1, 1)]
save("SW_DPDT_MST22D18G2", legs + [(box(9, 3.6, 3.5), METAL), (box(1.8, 1.6, 2, 3.5, -1.2), BLACK)])
# Review only: 8 mm rod lying across the tie holes, with a winding. Not part of any fab output.
rod = lambda d, l: cq.Workplane("XZ").circle(d / 2).extrude(l / 2, both=True).translate((0, 0, 5))
save("review_ferrite_rod", [(rod(8, 50), (.2, .2, .2)), (rod(9.4, 18), (.72, .4, .15))])
