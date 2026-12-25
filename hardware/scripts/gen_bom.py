#!/usr/bin/env python3
"""Write one BOM CSV per board from design.py. usage: gen_bom.py OUTDIR"""
import csv, sys
from collections import OrderedDict
from pathlib import Path

HW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HW))
import design as D

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
for name in D.BOARDS:
    rows = OrderedDict()
    for p in D.build(name).parts:
        if p.kind.in_bom:
            rows.setdefault((id(p.kind), p.dnp), []).append(p)
    total = 0.0
    with open(out / f"{name}-bom.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Qty", "Value", "Footprint", "Manufacturer", "MPN", "LCSC", "JLCPCB library",
                    "Rating", "Unit price USD (JLCPCB, 2026-12-25)", "Fit", "Datasheet", "Checked against"])
        for (_, dnp), ps in rows.items():
            k = ps[0].kind
            if not dnp:
                total += float(k.price) * len(ps)
            w.writerow([" ".join(p.ref for p in ps), 0 if dnp else len(ps), k.value, k.footprint.split(":")[1], k.mfr,
                        k.mpn, k.lcsc, k.library, k.rating, "" if dnp else k.price, "DO NOT FIT" if dnp else "fit", k.datasheet, k.checked])
    lines = [ps[0].kind for (_, d), ps in rows.items() if not d]
    print(f"{name}: parts USD {total:.2f}, {len(lines)} distinct, {sum(k.library == 'Extended' for k in lines)} Extended")
