#!/usr/bin/env python3
"""Read the finished PCBWay zips back and test them without KiCad.

- outline, mounting, tie and GPIO holes against PLAN.md 3.2 and v1's own drill file
- copper connectivity from the Gerbers (as in capture_v1.py) against design.py: opens and shorts
- both QR codes in the back render decode to the right address
usage: check_fab.py [BOARD...]
"""
import json, math, sys, tempfile, warnings, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HW))
import cv2
import design as D
import gerbonara as gn
import zxingcpp
from gerbonara.utils import MM
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

warnings.filterwarnings("ignore", category=SyntaxWarning)
OX, OY = D.OUTLINE["x"], D.OUTLINE["y"]


def shape(prim):
    p = prim.to_arc_poly()
    pts = []
    for a, b, (cw, c) in p.segments:
        pts.append(a)
        if c is not None and c[0] is not None:
            r, a0, a1 = math.dist(a, c), math.atan2(a[1] - c[1], a[0] - c[0]), math.atan2(b[1] - c[1], b[0] - c[0])
            d = (a1 - a0) % (2 * math.pi)
            if cw:
                d = d - 2 * math.pi if d else -2 * math.pi
            elif not d:
                d = 2 * math.pi
            n = max(4, int(abs(d) * 8))
            pts += [(c[0] + r * math.cos(a0 + d * i / n), c[1] + r * math.sin(a0 + d * i / n)) for i in range(1, n)]
    return Polygon(pts).buffer(0)


def copper(f):
    dark, out = [], None
    for obj in f.objects:
        for pr in obj.to_primitives(MM):
            s = shape(pr)
            if pr.polarity_dark:
                dark.append(s)
            else:
                out = unary_union(dark).difference(s); dark = [out]
    g = unary_union(dark)
    return list(getattr(g, "geoms", [g]))


def board(name):
    bad, o = [], HW / "fab" / name
    with tempfile.TemporaryDirectory() as t:
        zipfile.ZipFile(o / f"{name}-gerbers.zip").extractall(t)
        T = Path(t)
        one = lambda pat: next(T.glob(pat))
        top, bot, edge = (gn.GerberFile.open(one(p)) for p in ("*F_Cu*", "*B_Cu*", "*Edge_Cuts*"))
        drills = lambda f: [(h.x + OX, h.y + OY, h.aperture.diameter) for h in gn.ExcellonFile.open(one(f)).drills()]
        pth, npth = drills("*-PTH.drl"), drills("*-NPTH.drl")
        (x0, y0), (x1, y1) = edge.bounding_box(MM)
        size = (x1 - x0 - .1, y1 - y0 - .1)
        if max(abs(size[0] - D.OUTLINE["w"]), abs(size[1] - D.OUTLINE["h"]), abs(x0 + .05), abs(y0 + .05)) > .02:
            bad.append(f"outline {size} at {x0, y0}")
        want = [(*h, D.MOUNTING_DRILL) for h in D.MOUNTING_HOLES] + [(*h, D.TIE_DRILL) for h in D.TIE_HOLES]
        want_p = [(63.754 if n % 2 else 66.294, 56.515 - 2.54 * ((n - 1) // 2), None) for n in D.PI_PINS]
        for ws, hs, what in ((want, npth, "NPTH"), (want_p, pth, "GPIO")):
            for w in ws:
                if not any(math.dist(w[:2], h[:2]) < .02 and (w[2] is None or abs(w[2] - h[2]) < .02) for h in hs):
                    bad.append(f"{what} hole missing at {w}")
        # copper graph
        isl = [(l, g) for l, f in ((0, top), (1, bot)) for g in copper(f)]
        tree, par = STRtree([g for _, g in isl]), list(range(len(isl)))

        def find(i):
            while par[i] != i:
                i = par[i]
            return i
        near = lambda x, y, l, r=.05: [int(i) for i in tree.query(Point(x, y).buffer(r)) if isl[i][0] == l and isl[i][1].intersects(Point(x, y).buffer(r))]
        for x, y, d in pth:
            ids = [i for l in (0, 1) for i in near(x - OX, y - OY, l, d / 2 + .06)]
            for i in ids[1:]:
                par[find(i)] = find(ids[0])
        pads = json.loads((HW / name / "pads.json").read_text())
        nets = {}
        for ref, pad, x, y, l in pads:
            ids = near(x - OX, y - OY, l)
            if not ids:
                r = 0.7 if ref[0] == "J" else .05
                ids = near(x - OX, y - OY, l, r)
            assert ids, (name, ref, pad)
            nets.setdefault((ref, pad), set()).update(find(i) for i in ids)
        where, seen = {}, {}
        for p in D.build(name).parts:
            for pin, net in p.pins.items():
                got = nets[(p.ref, pin)]
                if len(got) > 1:
                    bad.append(f"{p.ref}.{pin} sits on {len(got)} separate pieces of copper")
                key = net or f"NC {p.ref}.{pin}"
                where.setdefault(key, set()).update(got)
        for net, g in where.items():
            if len(g) != 1:
                bad.append(f"open: {net} is in {len(g)} pieces")
            for i in g:
                if i in seen:
                    bad.append(f"short: {net} and {seen[i]}")
                seen[i] = net
        gap = min(a.distance(b) for k, (l, a) in enumerate(isl) for m, b in isl[k + 1:] if m == l and a.distance(b) < 1)
        edge_gap = min(box(0, 0, 30, 65).exterior.distance(g) for _, g in isl)
    im = cv2.imread(str(o / f"{name}-bottom.png"), 0)
    h, w = im.shape
    urls, reads = set(), 0
    for scale in (.8, .4, .25):            # as a phone might see it: smaller, turned, blurred
        for angle in (0, 17, 90):
            for blur in (0, 1.2):
                m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, scale)
                v = cv2.warpAffine(im, m, (w, h), borderValue=90, flags=cv2.INTER_AREA)
                got = {r.text for r in zxingcpp.read_barcodes(cv2.GaussianBlur(v, (0, 0), blur) if blur else v)}
                urls |= got; reads += len(got)
    need = {v["url"] for v in json.loads((HW / "reference/qr.json").read_text()).values()}
    if urls != need or reads < 30:
        bad.append(f"QR codes read {urls}, {reads} of 36 tries")
    return name, bad, (f"{len(where)} nets traced through Gerber copper, {len(isl)} islands, smallest gap {gap:.3f} mm, "
                       f"copper to edge {edge_gap:.2f} mm, {len(pth)} plated + {len(npth)} unplated holes, QR {sorted(urls)} read in {reads} of 36 tries")


if __name__ == "__main__":
    rc = 0
    with ProcessPoolExecutor(3) as ex:
        for name, bad, msg in ex.map(board, sys.argv[1:] or D.BOARDS):
            print(f"{name}: {len(bad)} problems. {msg}")
            for b in bad:
                print("   ", b); rc = 1
    sys.exit(rc)
