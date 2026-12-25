#!/usr/bin/env python3
"""Write reference/qr.json: the two QR codes on the back of every board."""
import json
from pathlib import Path
import segno

URLS = {"GitHub": "https://github.com/aleh11/airtime", "airtime.diy": "https://airtime.diy"}
out = {}
for k, u in URLS.items():
    q = segno.make(u, version=3, error="m", micro=False)      # version 3 = 29 modules; error level is raised if it fits
    out[k] = {"url": u, "error": q.error, "rows": ["".join("#" if v else "." for v in r) for r in q.matrix]}
    print(k, u, q.designator)
(Path(__file__).resolve().parents[1] / "reference/qr.json").write_text(json.dumps(out, indent=1) + "\n")
