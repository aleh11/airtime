#!/usr/bin/env python3
"""Render the v1 Gerbers to PNG for side-by-side comparison with v2."""
from pathlib import Path
import cairosvg
from gerbonara import LayerStack
from gerbonara.utils import MM

HW = Path(__file__).resolve().parents[1]
stack = LayerStack.open(HW.parent / "docs/AirTime-Hat-PCB/PCBWay files/Gerber_Airtime_Hat.zip")
for side in ("top", "bottom"):
    # Bounds are forced: v1's NPTH file has eight stray holes far outside the board.
    svg = str(stack.to_pretty_svg(side=side, force_bounds=((38.0, -0.6), (69.2, 65.7)), arg_unit=MM))
    cairosvg.svg2png(svg.encode(), write_to=str(HW / f"reference/v1-{side}.png"), output_width=900)
