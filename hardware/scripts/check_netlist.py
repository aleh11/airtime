#!/usr/bin/env python3
"""Export each schematic's netlist and compare it with design.py, pin by pin.

Also checks design.py against PLAN.md section 5 (transcribed below by hand) and the
flipped GPIO socket against the v1 drill positions. Exit code 1 on any difference.
usage: check_netlist.py [--footprints DIR]
"""
import argparse, json, math, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HW))
import design as D

COMMON = """GND: J1.6 J1.9 J1.14 J1.20 J1.25 J1.30 J1.34 J1.39 LED2.K LED3.K LED4.K SW1.2
LED_HB: J1.21 R3.1 | LED_HB_A: R3.2 LED2.A | LED_NTP: J1.23 R4.1 | LED_NTP_A: R4.2 LED3.A
LED_ANT: J1.29 R5.1 | LED_ANT_A: R5.2 LED4.A | BTN: J1.35 SW1.1"""
FAR = """+5V: J1.2 R8.1 | BASE: R9.2 R10.2 R11.1 Q1.B | COLL: Q1.C R8.2 C1.1 C2.1
ANT_F: C1.2 C2.2 J2.1 | GND: Q1.E R11.2 J2.2"""
CLOSE = "MID: R6.2 R7.1 R2.1 | ANT_A: R7.2 J3.1 | GND: J3.2"
PLAN5 = {
    "airtime-far": [COMMON, FAR, "IO4: J1.7 R9.1 | IO17: J1.11 R10.1"],
    "airtime-close": [COMMON, CLOSE, "IO4: J1.7 R6.1 | IO17: J1.11 R2.2"],
    "airtime-combo": [COMMON, FAR, CLOSE, "IO4: J1.7 SW2.2 | IO4_FAR: SW2.1 R9.1 | IO4_CLOSE: SW2.3 R6.1",
                      "IO17: J1.11 SW2.5 | IO17_FAR: SW2.4 R10.1 | IO17_CLOSE: SW2.6 R2.2"],
}
PADNAME = {"Q1.B": "Q1.1", "Q1.E": "Q1.2", "Q1.C": "Q1.3"}


def plan_nets(name):
    nets = {}
    for chunk in re.split(r"[|\n]", "\n".join(PLAN5[name])):
        net, pins = chunk.split(":")
        for p in pins.split():
            p = PADNAME.get(p, p)
            p = re.sub(r"^(LED\d)\.K", r"\1.1", re.sub(r"^(LED\d)\.A", r"\1.2", p))
            nets.setdefault(net.strip(), set()).add(tuple(p.split(".")))
    return nets


def export(name):
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "n.xml"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", str(f),
                        str(HW / name / f"{name}.kicad_sch")], check=True, capture_output=True)
        root = ET.parse(f).getroot()
    nets, nc = {}, set()
    for n in root.find("nets"):
        nm = n.get("name").lstrip("/")
        pins = {(p.get("ref"), p.get("pin")) for p in n}
        if nm.startswith("unconnected-"):
            nc |= pins
        else:
            nets[nm] = pins
    comps = {c.get("ref"): (c.findtext("value"), c.findtext("footprint")) for c in root.find("components")}
    return nets, nc, comps


def header_geometry(fpdir):
    """A socket on the bottom is mirrored left to right when seen from the top."""
    t = (fpdir / "Connector_PinSocket_2.54mm.pretty/PinSocket_2x20_P2.54mm_Vertical.kicad_mod").read_text()
    pads = {int(a): (float(x), float(y)) for a, x, y in
            re.findall(r'\(pad "(\d+)" thru_hole \w+\s*\(at (-?[\d.]+) (-?[\d.]+)', t)}
    assert len(pads) == 40
    x0, y0, *_ = D.build("airtime-far").part("J1").pos
    # v1 drills: inner column 63.754 = odd Pi pins, outer 66.294 = even, pin 1 at y 56.515
    for n, (x, y) in pads.items():
        want = (63.754 if n % 2 else 66.294, 56.515 - 2.54 * ((n - 1) // 2))
        assert math.dist((x0 - x, y0 - y), want) < 0.01, (n, (x0 - x, y0 - y), want)
    v1 = json.loads((HW / "reference/v1-netlist.json").read_text())["nets"]
    used = {net: {int(p[3:]) for p in v1[net] if p.startswith("PI.")} for net in v1}
    far = D.build("airtime-far").nets()
    for a, b in (("GND", "GND"), ("+5V", "+5V"), ("IO4", "IO4"), ("IO17", "IO17"), ("BTN", "BTN"),
                 ("LED2_IO", "LED_HB"), ("LED3_IO", "LED_NTP"), ("LED4_IO", "LED_ANT")):
        assert used[a] == {int(p) for r, p in far[b] if r == "J1"}, (a, b)
    return 40


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--footprints", type=Path, default=Path("/opt/kicad10-footprints"))
    fpdir = ap.parse_args().footprints
    bad = 0
    D.check()
    for name in D.BOARDS:
        b = D.build(name)
        want = b.nets()
        got, nc, comps = export(name)
        diffs = [f"net {n}: design {sorted(want.get(n, []))} schematic {sorted(got.get(n, []))}"
                 for n in sorted(set(want) | set(got)) if want.get(n) != got.get(n)]
        want_nc = {(p.ref, pin) for p in b.parts for pin, net in p.pins.items() if net is None}
        if nc != want_nc:
            diffs.append(f"no-connects differ: {sorted(nc ^ want_nc)}")
        for p in b.parts:
            v, f = comps.pop(p.ref, (None, None))
            if (v or "").replace(" DNP", "") != p.kind.value.replace(" DNP", "") or f != p.kind.footprint:
                diffs.append(f"{p.ref}: {v} {f}")
        diffs += [f"extra component {c}" for c in comps]
        no_tp = {n: {x for x in pins if not x[0].startswith("TP")} for n, pins in want.items()}
        plan = plan_nets(name)
        pd = [f"plan section 5, {n}: plan {sorted(plan.get(n, []))} design {sorted(no_tp.get(n, []))}"
              for n in sorted(set(plan) | set(no_tp)) if plan.get(n) != no_tp.get(n)]
        pins = sum(map(len, want.values()))
        print(f"{name}: {len(want)} nets, {pins} connected pins, {len(want_nc)} no-connects: "
              f"schematic vs design.py {len(diffs)} differences, design.py vs plan {len(pd)} differences")
        for d in diffs + pd:
            print("   ", d)
        bad += len(diffs) + len(pd)
    print(f"GPIO socket on the bottom: {header_geometry(fpdir)}/40 pads land on the v1 hole for the same Pi pin")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
