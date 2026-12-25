#!/usr/bin/env python3
"""Export everything PCBWay needs into fab/<board>/. usage: fab.py [BOARD...]
Coordinates use the board's bottom-left corner as origin, in the Gerbers, drills and placement file alike."""
import csv, os, shutil, subprocess, sys, tempfile, zipfile
from collections import OrderedDict
from pathlib import Path

HW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HW))
import design as D

KC = "/opt/kicad10-full/bin/kicad-cli"
LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts"
TMP = tempfile.mkdtemp()
VIEWS = {"top": ["--side", "top"], "bottom": ["--side", "bottom"],
         "angled": ["--side", "top", "--rotate", "-45,0,35", "--perspective"]}


def run(*a):
    # KiCad unpacks 3D models to fixed names in the temp folder, so parallel jobs each need their own
    env = dict(os.environ, TMPDIR=tempfile.mkdtemp(dir=TMP))
    return subprocess.Popen([KC, *map(str, a)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)


def bom(name, out):
    rows = OrderedDict()
    for p in D.build(name).parts:
        if p.kind.in_bom:
            rows.setdefault(id(p.kind), []).append(p)
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Line #", "Qty", "Designator", "Manufacturer", "Mfg Part #", "Description / Value", "Package/Footprint",
                    "Type", "LCSC Part #", "Your Instructions / Notes"])
        for i, ps in enumerate(rows.values(), 1):
            k, note = ps[0].kind, ""
            if k is D.SOCKET:
                note = "Fit on the BOTTOM side, soldered from the top"
            elif k in (D.LED_G, D.LED_B):
                note = "Cathode at the silkscreen bracket end (pad 1). The maker's drawing calls the ANODE terminal 1"
            elif ps[0].dnp:
                w.writerow([i, 0, ps[0].ref, "", "", "DNP", k.footprint.split(":")[1], "SMD", "", "DO NOT FIT. Leave the pads empty"])
                continue
            elif k is D.C3N9:
                note = "C0G/NP0 only, never X7R. 100 V preferred. Substitute: 3.9 nF 5% C0G 1206, 50 V minimum, e.g. Yageo CC1206JRNPO9BN392"
            w.writerow([i, len(ps), ", ".join(p.ref for p in ps), k.mfr, k.mpn, f"{k.value}; {k.rating}", k.footprint.split(":")[1],
                        "SMD" if k.machine else "THT", k.lcsc, note])


def centre_socket(path):
    """KiCad gives a through-hole socket's position as pin 1. Assemblers expect the body centre."""
    x0, y0, *_ = D.build("airtime-far").part("J1").pos
    x, y = x0 + 1.27 - D.OUTLINE["x"], y0 - 19 * 1.27 - D.OUTLINE["y"]
    rows = list(csv.reader(open(path)))
    for r in rows:
        if r[0] == "J1":
            r[3:5] = [f"{x:.6f}", f"{y:.6f}"]
    with open(path, "w", newline="") as f:
        csv.writer(f).writerows(rows)


def main():
    names = sys.argv[1:] or D.BOARDS
    jobs = []
    for n in names:
        o, pcb = HW / "fab" / n, HW / n / f"{n}.kicad_pcb"
        shutil.rmtree(o, ignore_errors=True)
        (o / "gerbers").mkdir(parents=True)
        bom(n, o / f"{n}-bom.csv")
        jobs += [
            run("pcb", "export", "gerbers", "-l", LAYERS, "--use-drill-file-origin", "--subtract-soldermask", "-o", o / "gerbers", pcb),
            run("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot", "--excellon-units", "mm",
                "--excellon-separate-th", "-o", f"{o}/gerbers/", pcb),
            run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--use-drill-file-origin",
                "--exclude-dnp", "-o", o / f"{n}-placement.csv", pcb),
            run("pcb", "export", "step", "--subst-models", "--drill-origin", "-o", o / f"{n}.step", pcb),
            run("sch", "export", "pdf", "-o", o / f"{n}-schematic.pdf", HW / n / f"{n}.kicad_sch")]
    for j in jobs:
        err = j.communicate()[1]
        if j.returncode:
            raise SystemExit(f"{j.args}: {err}")
    for n in names:
        o = HW / "fab" / n
        centre_socket(o / f"{n}-placement.csv")
        js = [run("pcb", "render", *v, "--quality", "basic", "--background", "opaque", "-w", 1400, "--height", 1800 if k == "angled" else 2500,
                  "-o", o / f"{n}-{k}.png", HW / n / f"{n}.kicad_pcb") for k, v in VIEWS.items()]
        for j in js:
            assert j.wait() == 0
        with zipfile.ZipFile(o / f"{n}-gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for g in sorted((o / "gerbers").iterdir()):
                if g.suffix != ".gbrjob":
                    z.write(g, g.name)
        shutil.rmtree(o / "gerbers")
        print(n, sorted(p.name for p in o.iterdir()))


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
