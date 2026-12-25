#!/usr/bin/env python3
"""Generate the three KiCad schematics from design.py.

usage: gen_sch.py --symbols <KiCad symbols dir>
Connectivity is drawn as wires and labels and is never copied from design.py, so
check_netlist.py is a real comparison. Positions are in grid units of 2.54 mm.
"""
import argparse, json, re, sys, uuid
from pathlib import Path

HW = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HW), str(HW / "scripts")]
import design as D
import gen_lib

U = 2.54
SYMDIR = None
NS = uuid.UUID("6f1b8f0e-0f43-4c51-9d1c-a17713e00002")


def esc(s):
    return str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def raw_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib == "airtime":
        t = gen_lib.symbols()[name]
    else:
        src = (SYMDIR / f"{lib}.kicad_sym").read_text()
        i = src.index(f'(symbol "{name}"')
        depth, j, q = 0, i, False
        while True:
            c = src[j]
            if c == '"' and src[j - 1] != "\\":
                q = not q
            elif not q:
                depth += (c == "(") - (c == ")")
                if depth == 0:
                    break
            j += 1
        t = src[i:j + 1]
        assert "(extends" not in t, f"{lib_id} is derived; use its parent"
    return t.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)


class Sheet:
    def __init__(self, board, paper):
        self.b, self.paper, self.items, self.libs, self.n = board, paper, [], {}, 0
        self.root = str(uuid.uuid5(NS, board.name))
        self.ox = self.oy = 0
        self.placed, self.pwr = set(), 0

    def uid(self):
        self.n += 1
        return uuid.uuid5(NS, f"{self.b.name}/{self.n}")

    def at(self, ox, oy):
        self.ox, self.oy = ox, oy

    def xy(self, x, y):
        return f"{round((self.ox + x) * U, 4)} {round((self.oy + y) * U, 4)}"

    def wire(self, *pts):
        for a, b in zip(pts, pts[1:]):
            self.items.append(f'(wire (pts (xy {self.xy(*a)}) (xy {self.xy(*b)})) (stroke (width 0) (type default)) (uuid "{self.uid()}"))')

    def dot(self, x, y):
        self.items.append(f'(junction (at {self.xy(x, y)}) (diameter 0) (color 0 0 0 0) (uuid "{self.uid()}"))')

    def nc(self, x, y):
        self.items.append(f'(no_connect (at {self.xy(x, y)}) (uuid "{self.uid()}"))')

    def label(self, x, y, net):
        self.items.append(f'(label "{net}" (at {self.xy(x, y)} 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{self.uid()}"))')

    def text(self, x, y, s, size=1.27, bold=False):
        b = " (bold yes)" if bold else ""
        self.items.append(f'(text "{esc(s)}" (exclude_from_sim no) (at {self.xy(x, y)} 0) (effects (font (size {size} {size}){b}) (justify left top)) (uuid "{self.uid()}"))')

    def frame(self, w, h, title):
        self.items.append(f'(rectangle (start {self.xy(0, 0)}) (end {self.xy(w, h)}) (stroke (width 0.2) (type dash) (color 120 120 120 1)) (fill (type none)) (uuid "{self.uid()}"))')
        self.text(0.5, 0.5, title, 1.8, True)

    def _sym(self, lib_id, x, y, rot, unit, props, npins, ref, flags):
        self.libs.setdefault(lib_id, raw_symbol(lib_id))
        # field angles are stored relative to the symbol: 90 on a quarter-turned one reads level
        fa = 90 if rot in (90, 270) else 0
        ps = []
        for name, value, px, py, show in props:
            hide = "" if show else " (hide yes)"
            just = f" (justify {show})" if show in ("left", "right") else ""
            ps.append(f'(property "{name}" "{esc(value)}" (at {self.xy(px, py)} {fa}) (effects (font (size 1.27 1.27)){just}{hide}))')
        pins = " ".join(f'(pin "{i}" (uuid "{self.uid()}"))' for i in npins)
        self.items.append(f'(symbol (lib_id "{lib_id}") (at {self.xy(x, y)} {rot}) (unit {unit}) (exclude_from_sim no) {flags} '
                          f'(uuid "{self.uid()}") {" ".join(ps)} {pins} (instances (project "{self.b.name}" '
                          f'(path "/{self.root}" (reference "{ref}") (unit {unit})))))')

    def power(self, net, x, y, rot=0, dy=None):
        self.pwr += 1
        dx, d = {0: (0, 1.7 if net == "GND" else -1.6), 90: (2.0, 0), 270: (-2.0, 0)}[rot]
        self._sym(f"power:{net}", x, y, rot, 1,
                  [("Reference", f"#PWR{self.pwr:02d}", x, y, False), ("Value", net, x + dx, y + d, "center")],
                  ["1"], f"#PWR{self.pwr:02d}", "(in_bom yes) (on_board yes) (dnp no)")

    def part(self, ref, x, y, rot=0, refat=None, valat=None, unit=1, just="center"):
        p = self.b.part(ref)
        k = p.kind
        rx, ry = refat or ((0, -1.1) if rot in (90, 180) else (1.0, -0.5))
        vx, vy = valat or ((0, 1.1) if rot in (90, 180) else (1.0, 0.5))
        if refat is None and rot == 0:
            just = "left"
        value = k.value + (" DNP" if p.dnp and k.value != "DNP" else "")
        hidden = [("Footprint", k.footprint), ("Datasheet", k.datasheet), ("Description", p.note),
                  ("Manufacturer", k.mfr), ("MPN", k.mpn), ("LCSC", k.lcsc)]
        yn = lambda b: "yes" if b else "no"
        tp = ref.startswith("TP")
        self._sym(k.symbol, x, y, rot, unit,
                  [("Reference", ref, x + rx, y + ry, just), ("Value", value, x + vx, y + vy, False if tp else just)]
                  + [(n, v, x, y, False) for n, v in hidden if v],
                  sorted(p.pins, key=int), ref, f"(in_bom {yn(k.in_bom)}) (on_board yes) (dnp {yn(p.dnp)})")
        self.placed.add(ref)

    def write(self, path, notes):
        title = D.TITLES[self.b.name]
        comments = "".join(f'(comment {i} "{esc(c)}") ' for i, c in enumerate(notes, 1))
        libs = "\n".join(self.libs[k] for k in sorted(self.libs))
        missing = {p.ref for p in self.b.parts} - self.placed
        assert not missing, missing
        path.write_text(f'(kicad_sch (version 20250114) (generator "airtime_gen_sch") (generator_version "9.0") (uuid "{self.root}") (paper "{self.paper}")\n'
                        f'(title_block (title "{esc(title)}") (date "2026-12-25") (rev "{D.REV}") (company "airtime.diy") {comments})\n'
                        f'(lib_symbols\n{libs}\n)\n' + "\n".join(self.items)
                        + '\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no)\n)\n')


# ------------------------------------------------------------------ blocks
def header(s):
    s.frame(31, 28, "RASPBERRY PI HEADER (bottom side)")
    s.part("J1", 15, 14, refat=(0, -12), valat=(0, 11.2))
    s.text(1, 26.3, "Pin numbers are real Pi pins, not v1's mirrored EasyEDA numbers.")
    nets = {7: "IO4", 11: "IO17", 21: "LED_HB", 23: "LED_NTP", 29: "LED_ANT", 35: "BTN"}
    for n, name in D.PI_PINS.items():
        y = 14 - 9.5 + (n - 1) // 2
        side = -1 if n % 2 else 1
        x = 15 + side * 7
        if name == "GND":
            s.wire((x, y), (x + side * 1, y))
            s.power("GND", x + side * 1, y, 270 if side < 0 else 90)
        elif n in nets:
            s.wire((x, y), (x - 7, y))
            s.label(x - 7, y, nets[n])
        elif n == 2 and s.b.part("J1").pins["2"]:
            s.wire((x, y), (x + 3, y))
            s.power("+5V", x + 3, y)
        else:
            s.nc(x, y)


def far(s, a="IO4", b="IO17"):
    s.frame(43, 28, "AMPLIFIED FERRITE DRIVE (FAR, about 6 m)")
    s.wire((1, 12), (6.5, 12)); s.label(1, 12, a)
    s.part("R9", 8, 12, 90)
    s.wire((9.5, 12), (12, 12), (14, 12), (17, 12)); s.label(14.2, 12, "BASE")
    s.wire((1, 16), (6.5, 16)); s.label(1, 16, b)
    s.part("R10", 8, 16, 90)
    s.wire((9.5, 16), (12, 16), (12, 12)); s.dot(12, 12)
    s.part("R11", 14, 13.5); s.dot(14, 12)
    s.power("GND", 14, 15)
    s.part("Q1", 19, 12, refat=(2, -0.5), valat=(2, 0.5), just="left")
    s.power("GND", 20, 14)
    s.power("+5V", 20, 4)
    s.wire((20, 4), (20, 4.5))
    s.part("R8", 20, 6, refat=(-1, -0.5), valat=(-1, 0.5), just="right")
    s.wire((20, 7.5), (20, 9), (20, 10)); s.dot(20, 9)
    s.wire((20, 9), (24, 9), (25.5, 9)); s.label(20.6, 9, "COLL")
    s.part("C1", 27, 9, 90, refat=(0, 1.6), valat=(0, 2.6)); s.dot(24, 9)
    s.wire((24, 9), (24, 5), (25.5, 5))
    s.part("C2", 27, 5, 90, refat=(0, -2.4), valat=(0, -1.5))
    s.wire((28.5, 5), (30, 5), (30, 9)); s.dot(30, 9)
    s.wire((28.5, 9), (30, 9), (34, 9)); s.label(30.4, 9, "ANT_F")
    s.part("J2", 36, 10, refat=(1.7, -0.5), valat=(1.7, 0.5), just="left")
    s.wire((34, 11), (33, 11), (33, 12)); s.power("GND", 33, 12)
    s.text(1, 19.5, "Carrier high: GPIO4 = clock, GPIO17 = high-Z. Q1 switches and C1 resonates with the coil.\n"
                    "Carrier low: GPIO17 = low. R9/R10 hold the base near 0.5 V, so the carrier stops completely.\n"
                    "Off: GPIO4 = input with pull-up. R11 keeps Q1 off (v1 simulates at about 8 mA here).\n"
                    "R8: 1206, at least 0.25 W. C1: C0G, never X7R. C2 is an empty tuning position.")


def close(s, a="IO4", b="IO17"):
    s.frame(43, 20, "UNAMPLIFIED AIR-COIL DRIVE (CLOSE, about 10 cm)")
    s.wire((1, 6), (6.5, 6)); s.label(1, 6, a)
    s.part("R6", 8, 6, 90)
    s.wire((9.5, 6), (14, 6), (18.5, 6)); s.label(14.6, 6, "MID"); s.dot(14, 6)
    s.part("R2", 14, 8.5)
    s.wire((14, 6), (14, 7))
    s.wire((14, 10), (14, 12), (1, 12)); s.label(1, 12, b)
    s.part("R7", 20, 6, 90)
    s.wire((21.5, 6), (30, 6)); s.label(23.5, 6, "ANT_A")
    s.part("J3", 32, 7, refat=(1.7, -0.5), valat=(1.7, 0.5), just="left")
    s.wire((30, 8), (29, 8), (29, 9)); s.power("GND", 29, 9)
    s.text(1, 14.5, "Carrier high: GPIO17 = high-Z. Carrier low: GPIO17 = low, about 14 dB less coil current.\n"
                    "This path does not use 5 V. The coil return is wired straight to ground.")


def mode(s):
    s.frame(21, 28, "MODE SWITCH")
    for unit, y, net in ((1, 8, "IO4"), (2, 16, "IO17")):
        s.wire((2, y), (7, y)); s.label(2, y, net)
        s.part("SW2", 9, y, refat=(0, -2.4), valat=(0, 2.4), unit=unit)
        s.wire((11, y - 1), (12, y - 1)); s.label(12, y - 1, net + "_FAR")
        s.wire((11, y + 1), (12, y + 1)); s.label(12, y + 1, net + "_CLOSE")
    s.text(1, 20.5, "One slider moves both poles.\nContacts 1 and 4: FAR.  3 and 6: CLOSE.\n"
                    "The slider sits at the connected end\n(maker's drawing).")


def leds(s):
    s.frame(31, 19, "STATUS LEDs")
    rows = (("R3", "LED2", "LED_HB", "Heartbeat"), ("R4", "LED3", "LED_NTP", "NTP"), ("R5", "LED4", "LED_ANT", "Antenna"))
    for i, (r, l, net, what) in enumerate(rows):
        y = 5 + 4.5 * i
        s.wire((1, y), (6.5, y)); s.label(1, y, net)
        s.part(r, 8, y, 90)
        s.wire((9.5, y), (15.5, y)); s.label(10.2, y, net + "_A")
        s.part(l, 17, y, 180, refat=(0, -1.8), valat=(0, 1.4))
        s.wire((18.5, y), (22, y))
        s.text(23, y - 0.4, what)
        if i:
            s.wire((22, y - 4.5), (22, y))
            s.dot(22, y) if i < 2 else None
    s.wire((22, 14), (22, 15.5)); s.dot(22, 14)
    s.power("GND", 22, 15.5)


def button(s):
    s.frame(21, 11, "BUTTON")
    s.wire((1, 5), (6, 5)); s.label(1, 5, "BTN")
    s.part("SW1", 8, 5, refat=(0, -2), valat=(0, 1))
    s.wire((10, 5), (13, 5), (13, 6)); s.power("GND", 13, 6)
    s.text(1, 8.4, "Relies on the Pi's internal pull-up\non GPIO19 (set by the AirTime daemon).")


def tps(s):
    pts = [p for p in s.b.parts if p.ref.startswith("TP")]
    s.frame(31, 14, "TEST POINTS")
    for i, p in enumerate(pts):
        x, y = 4 + 9 * (i // 3), 4 + 3 * (i % 3)
        net = p.pins["1"]
        s.part(p.ref, x, y, 90, refat=(-0.6, -1.2))
        s.wire((x, y), (x + 1, y))
        if net == "GND":
            s.power("GND", x + 1, y, 90)
        else:
            s.label(x + 1, y, net)


def sheet(name):
    b = D.build(name)
    combo = name == "airtime-combo"
    s = Sheet(b, "A4")
    s.at(6, 6); header(s)
    if combo:
        s.at(39, 6); mode(s)
        s.at(62, 6); far(s, "IO4_FAR", "IO17_FAR")
        s.at(62, 35); close(s, "IO4_CLOSE", "IO17_CLOSE")
        s.at(6, 35); leds(s)
        s.at(39, 35); button(s)
        s.at(6, 56); tps(s)
    else:
        s.at(39, 6); (far if name.endswith("far") else close)(s)
        if name.endswith("far"):
            s.at(39, 35); leds(s)
            s.at(6, 35); tps(s)
            s.at(6, 51); button(s)
        else:
            s.at(39, 28); leds(s)
            s.at(6, 35); tps(s)
            s.at(6, 51); button(s)
    out = HW / name
    out.mkdir(exist_ok=True)
    s.write(out / f"{name}.kicad_sch", ["Generated by hardware/scripts/gen_sch.py from hardware/design.py",
                                      "Mounting holes, coil tie holes and fiducials are board-only items"])
    (out / f"{name}.kicad_pro").write_text(json.dumps(project(name), indent=2) + "\n")
    (out / "sym-lib-table").write_text('(sym_lib_table\n  (version 7)\n  (lib (name "airtime")(type "KiCad")(uri "${KIPRJMOD}/../lib/airtime.kicad_sym")(options "")(descr ""))\n)\n')
    (out / "fp-lib-table").write_text('(fp_lib_table\n  (version 7)\n  (lib (name "airtime")(type "KiCad")(uri "${KIPRJMOD}/../lib/airtime.pretty")(options "")(descr ""))\n)\n')


def project(name):
    """Net classes and board rules, PLAN.md section 7. PCBWay's standard process goes finer than all of these."""
    cls = dict(clearance=0.2, via_diameter=0.6, via_drill=0.3, microvia_diameter=0.3, microvia_drill=0.1,
               diff_pair_gap=0.25, diff_pair_width=0.2, diff_pair_via_gap=0.25, line_style=0, wire_width=6, bus_width=12,
               pcb_color="rgba(0, 0, 0, 0.000)", schematic_color="rgba(0, 0, 0, 0.000)")
    return {
        "board": {"design_settings": {"rules": {
            "min_clearance": 0.2, "min_copper_edge_clearance": 0.4, "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25,
            "min_track_width": 0.2, "min_via_diameter": 0.5, "min_via_annular_width": 0.13, "min_through_hole_diameter": 0.3,
            "min_text_height": 0.8, "min_text_thickness": 0.12, "min_silk_clearance": 0.0, "solder_mask_to_copper_clearance": 0.0,
            "min_resolved_spokes": 2}}},
        "meta": {"filename": f"{name}.kicad_pro", "version": 3},
        "net_settings": {
            "classes": [dict(cls, name="Default", track_width=0.25, priority=2147483647),
                        dict(cls, name="Wide", track_width=0.5, priority=0)],
            "meta": {"version": 4},
            "netclass_patterns": [{"netclass": "Wide", "pattern": n} for n in ("+5V", "*COLL", "*ANT_F", "*ANT_A")]},
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--symbols", required=True, type=Path)
    SYMDIR = a.parse_args().symbols
    D.check()
    gen_lib.main()
    for n in D.BOARDS:
        sheet(n)
