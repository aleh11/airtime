#!/usr/bin/env python3
"""Write hardware/lib: header and coil symbols, and the coil-pad and switch footprints."""
import sys
from pathlib import Path

HW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HW))
import design as D

F = "(effects (font (size 1.27 1.27)))"
H = "(effects (font (size 1.27 1.27)) (hide yes))"


def props(ref, val, x, y):
    return (f'(property "Reference" "{ref}" (at {x} {y} 0) {F}) (property "Value" "{val}" (at {x} {y-2.54} 0) {F}) '
            f'(property "Footprint" "" (at 0 0 0) {H}) (property "Datasheet" "" (at 0 0 0) {H}) '
            f'(property "Description" "" (at 0 0 0) {H})')


def pin(kind, x, y, rot, name, num, ln=2.54):
    return f'(pin {kind} line (at {x} {y} {rot}) (length {ln}) (name "{name}" {F}) (number "{num}" {F}))'


def header():
    """Drawn like the real header: odd pins left, even right, pin 1 at the top.

    KiCad's stock Pi symbol stacks both 5V pins (and both 3V3 pins) on one point, which
    would tie Pi pin 4 to +5V. v1 and the plan use pin 2 only.
    """
    pins = []
    for n, name in D.PI_PINS.items():
        y = 24.13 - 2.54 * ((n - 1) // 2)
        # One supply and one ground pin are typed as outputs, so ERC sees both rails driven.
        kind = "power_out" if n in (2, 6) else "passive" if name in ("3V3", "5V", "GND") else "bidirectional"
        pins.append(pin(kind, -17.78 if n % 2 else 17.78, round(y, 2), 0 if n % 2 else 180, name, n, 5.08))
    return (f'(symbol "RPi_GPIO" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes) '
            f'{props("J", "RPi_GPIO", 0, 30.48)} (symbol "RPi_GPIO_0_1" (rectangle (start -12.7 26.67) (end 12.7 -26.67) '
            f'(stroke (width 0.254) (type default)) (fill (type background)))) (symbol "RPi_GPIO_1_1" {" ".join(pins)}))')


def coil(name, core):
    arcs = "".join(f'(arc (start 0 {y+1.27:.2f}) (mid 1.27 {y:.2f}) (end 0 {y-1.27:.2f}) (stroke (width 0.254) (type default)) (fill (type none))) '
                   for y in (2.54, 0, -2.54))
    leads = "".join(f'(polyline (pts (xy -2.54 {s*2.54}) (xy -2.54 {s*3.81}) (xy 0 {s*3.81})) (stroke (width 0) (type default)) (fill (type none))) '
                    for s in (1, -1))
    lines = "".join(f'(polyline (pts (xy {x} 3.81) (xy {x} -3.81)) (stroke (width 0.254) (type default)) (fill (type none))) '
                    for x in ((2.032, 2.794) if core else ()))
    return (f'(symbol "{name}" (pin_names (offset 0) (hide yes)) (exclude_from_sim no) (in_bom no) (on_board yes) '
            f'{props("J", name, 6.35, 2.54)} (symbol "{name}_0_1" {arcs}{leads}{lines}) '
            f'(symbol "{name}_1_1" {pin("passive", -5.08, 2.54, 0, "A", 1)} {pin("passive", -5.08, -2.54, 0, "B", 2)}))')


def coil_pads():
    """Two large plated pads with a bare strain-relief hole behind each. Dimensions are ours."""
    line = lambda a, b, c, d, l, w: f'(fp_line (start {a} {b}) (end {c} {d}) (stroke (width {w}) (type solid)) (layer "{l}"))'
    box = lambda x, y, l, w: "\n  ".join(line(*p, l, w) for p in ((-x, -y, x, -y), (x, -y, x, y), (x, y, -x, y), (-x, y, -x, -y)))
    return f'''(footprint "CoilPads_StrainRelief" (version 20241229) (generator "airtime_gen_lib") (layer "F.Cu")
  (descr "Coil solder pads: 2 plated holes 1.1 mm, 2.2 mm pads, 3.0 mm pitch, 1.5 mm strain-relief holes")
  (attr through_hole exclude_from_pos_files exclude_from_bom)
  (property "Reference" "REF**" (at 0 -2.6 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (property "Value" "CoilPads" (at 0 5.4 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
  {box(2.85, 1.35, "F.SilkS", 0.12)}
  (fp_rect (start -3.1 -1.6) (end 3.1 4.2) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
  {box(2.6, 1.1, "F.Fab", 0.1)}
  (pad "1" thru_hole roundrect (at -1.5 0) (size 2.2 2.2) (drill 1.1) (layers "*.Cu" "*.Mask") (roundrect_rratio 0.1))
  (pad "2" thru_hole circle (at 1.5 0) (size 2.2 2.2) (drill 1.1) (layers "*.Cu" "*.Mask"))
  (pad "" np_thru_hole circle (at -1.5 2.9) (size 1.5 1.5) (drill 1.5) (layers "*.Cu" "*.Mask"))
  (pad "" np_thru_hole circle (at 1.5 2.9) (size 1.5 1.5) (drill 1.5) (layers "*.Cu" "*.Mask"))
)
'''


def switch(name, descr, pads, body, court, extra="", model=None):
    pd = "\n  ".join(f'(pad "{n}" smd rect (at {x} {y}) (size {w} {h}) (layers "F.Cu" "F.Mask" "F.Paste"))' for n, x, y, w, h in pads)
    rect = lambda x, y, l, w: f'(fp_rect (start {-x} {-y}) (end {x} {y}) (stroke (width {w}) (type solid)) (fill no) (layer "{l}"))'
    fx = lambda y, ref, l: f'(property "{ref}" "{"REF**" if ref == "Reference" else name}" (at 0 {y} 0) (layer "{l}") (effects (font (size 0.8 0.8) (thickness 0.12))))'
    return f'''(footprint "{name}" (version 20241229) (generator "airtime_gen_lib") (layer "F.Cu")
  (descr "{descr}")
  (attr smd)
  {fx(-court[1] - 0.8, "Reference", "F.SilkS")}
  {fx(court[1] + 0.8, "Value", "F.Fab")}
  {rect(*body, "F.Fab", 0.1)}
  {rect(*court, "F.CrtYd", 0.05)}
  {extra}
  {pd}
  (model "${{KIPRJMOD}}/../lib/airtime.3dshapes/{model}.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
)
'''


def button():
    """TE drawing 2-1437565-7, turned so the leads run along x. Terminals 1-2 are joined, and 3-4."""
    pads = [(n, sx * 4.55, y, 2.1, 1.4) for n, y in (("1", -2.23), ("2", 2.23)) for sx in (-1, 1)]
    silk = "\n  ".join(f'(fp_line (start -3.1 {y}) (end 3.1 {y}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))' for y in (-3.12, 3.12))
    return switch("SW_Push_TE_FSMxJSM", "TE FSMxJSM 6x6 mm gull-wing tactile switch, TE drawing 2-1437565-7", pads, (3, 3), (5.85, 3.3), silk, "SW_Push_TE_FSM6JSMA")


def slide():
    """SHOU HAN MST22D18G2 drawing: 2.5 mm pitch, pads 1 mm wide, 4 mm inside and 8 mm outside."""
    pads = [(str(i + 1 + 3 * r), 2.5 * (i - 1), 3.0 * (2 * r - 1), 1.0, 2.0) for r in (0, 1) for i in range(3)]
    silk = "\n  ".join(f'(fp_line (start {x} -1.9) (end {x} 1.9) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))' for x in (-4.65, 4.65))
    silk += '\n  (fp_circle (center -3.6 -3.6) (end -3.45 -3.6) (stroke (width 0.2) (type solid)) (fill yes) (layer "F.SilkS"))'
    return switch("SW_DPDT_MST22D18G2", "SHOU HAN MST22D18G2 DPDT slide switch, gull wing, maker's drawing", pads, (4.5, 1.8), (4.9, 4.25), silk, "SW_DPDT_MST22D18G2")


def symbols():
    return {"RPi_GPIO": header(), "Coil_Ferrite": coil("Coil_Ferrite", True), "Coil_Air": coil("Coil_Air", False)}


def main():
    lib = HW / "lib"
    (lib / "airtime.pretty").mkdir(parents=True, exist_ok=True)
    (lib / "airtime.kicad_sym").write_text('(kicad_symbol_lib (version 20241209) (generator "airtime_gen_lib")\n'
                                           + "\n".join(symbols().values()) + "\n)\n")
    (lib / "airtime.pretty/CoilPads_StrainRelief.kicad_mod").write_text(coil_pads())
    (lib / "airtime.pretty/SW_Push_TE_FSMxJSM.kicad_mod").write_text(button())
    (lib / "airtime.pretty/SW_DPDT_MST22D18G2.kicad_mod").write_text(slide())


if __name__ == "__main__":
    main()
