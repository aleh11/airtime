#!/usr/bin/env python3
"""Recover the v1 netlist from the Gerber copper (plan phase 1).

Nothing here reads the plan's appendix until the final comparison: pads come
from the drill files, the solder-mask openings and the pick-and-place file, and
two pads share a net only if copper physically joins them.

usage: capture_v1.py            writes hardware/reference/
"""
import csv, io, json, math, re, sys, tempfile, zipfile
from pathlib import Path

from gerbonara import GerberFile, ExcellonFile
from gerbonara.utils import MM
from shapely.geometry import Point, Polygon, LineString, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

HW = Path(__file__).resolve().parents[1]
SRC = HW.parent / "docs/AirTime-Hat-PCB/PCBWay files"
OUT = HW / "reference"


def prim_shape(p):
    """One gerbonara primitive -> shapely, arcs flattened to <2 um error."""
    kind = type(p).__name__
    if kind == "Circle":
        return Point(p.x, p.y).buffer(p.r, 64)
    if kind == "Line":
        return LineString([(p.x1, p.y1), (p.x2, p.y2)]).buffer(p.width / 2, 32)
    if kind == "Rectangle":
        r = box(-p.w / 2, -p.h / 2, p.w / 2, p.h / 2)
        from shapely import affinity
        return affinity.translate(affinity.rotate(r, math.degrees(p.rotation), (0, 0)), p.x, p.y)
    if kind == "Arc":
        pts = arc_pts((p.x1, p.y1), (p.x2, p.y2), (p.cx, p.cy), p.clockwise)
        return LineString(pts).buffer(p.width / 2, 32)
    if kind == "ArcPoly":
        pts = []
        n = len(p.outline)
        arcs = list(p.arc_centers or []) + [None] * n
        for i, a in enumerate(p.outline):
            b = p.outline[(i + 1) % n]
            pts.append(a)
            if arcs[i]:
                cw, (cx, cy) = arcs[i]
                pts += arc_pts(a, b, (cx, cy), cw)[1:-1]
        return Polygon(pts).buffer(0)
    raise TypeError(kind)


def arc_pts(a, b, c, cw):
    r = math.dist(a, c)
    t0, t1 = (math.atan2(q[1] - c[1], q[0] - c[0]) for q in (a, b))
    if cw and t1 >= t0:
        t1 -= 2 * math.pi
    if not cw and t1 <= t0:
        t1 += 2 * math.pi
    n = max(4, int(abs(t1 - t0) / 0.05))
    return [(c[0] + r * math.cos(t0 + (t1 - t0) * i / n),
             c[1] + r * math.sin(t0 + (t1 - t0) * i / n)) for i in range(n + 1)]


def layer(path):
    """Paint objects in file order, honouring dark/clear polarity."""
    acc, run, dark = Polygon(), [], True
    def flush():
        nonlocal acc, run
        if run:
            u = unary_union(run)
            acc = acc.union(u) if dark else acc.difference(u)
        run = []
    for o in GerberFile.open(path).objects:
        for p in o.to_primitives(unit=MM):
            if p.polarity_dark != dark:
                flush()
                dark = p.polarity_dark
            run.append(prim_shape(p))
    flush()
    return list(acc.geoms) if hasattr(acc, "geoms") else [acc]


def drills(path):
    """EasyEDA writes METRIC,LZ,000.000 : six digits, 3 integer 3 decimal."""
    tools, cur, out = {}, None, []
    for ln in path.read_text().splitlines():
        if m := re.match(r"T(\d+)C([\d.]+)", ln):
            tools[m[1]] = float(m[2])
        elif m := re.match(r"T(\d+)$", ln):
            cur = tools[m[1]]
        elif m := re.match(r"X(-?\d+)Y(-?\d+)", ln):
            out.append((int(m[1]) / 1000, int(m[2]) / 1000, cur))
    return out


def tsv(path):
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-16")), delimiter="\t"))


def mm(s):
    return float(s.replace("mm", ""))


def pad_table(place, pth):
    """(component, pad) -> (x, y, layers). Pad 1 is the 'Pad X/Y' column."""
    pads = {}
    def add(ref, n, x, y, layers):
        pads[(ref, str(n))] = (x, y, layers)
    P = {r["Designator"]: r for r in place}
    for ref, r in P.items():
        cx, cy, px, py = (mm(r[k]) for k in ("Mid X", "Mid Y", "Pad X", "Pad Y"))
        if re.match(r"(R(?!8)|C|LED)\d*", ref) or ref == "R8":      # two-pad parts
            tht = ref.startswith("LED") or ref == "R8"
            add(ref, 1, px, py, "TB" if tht else "T")
            add(ref, 2, 2 * cx - px, 2 * cy - py, "TB" if tht else "T")
        elif ref in ("U7", "U8", "U9", "H1", "Q1"):                  # single rows
            n = 4 if ref == "H1" else 3
            for i in range(n):
                f = 1 - 2 * i / (n - 1)
                add(ref, i + 1, cx + (px - cx) * f, cy + (py - cy) * f, "TB")
        elif ref == "SW1":
            for n, (x, y) in enumerate([(49.201, 9.017), (55.701, 9.017), (49.201, 4.517),
                                        (55.701, 4.517), (52.452, 2.667)], 1):
                add(ref, n, x, y, "TB")
    # GPIO socket. Real Pi pin numbers from geometry, not from v1's pad numbers.
    # Seen from the top with the header on the right-hand edge, a Pi has pin 1 at the
    # top of the INNER column and pin 2 beside it in the outer (board-edge) column.
    ys = sorted({y for x, y, d in pth if x in (63.754, 66.294)}, reverse=True)
    assert len(ys) == 20
    for i, y in enumerate(ys):
        add("PI", 2 * i + 1, 63.754, y, "TB")
        add("PI", 2 * i + 2, 66.294, y, "TB")
    # every through-hole pad must land on a real plated drill
    for (ref, n), (x, y, l) in pads.items():
        if l == "TB":
            assert min(math.dist((x, y), h[:2]) for h in pth) < 0.02, (ref, n, x, y)
    return pads


def nets_from_copper(tmp):
    top, bot = layer(tmp / "Gerber_TopLayer.GTL"), layer(tmp / "Gerber_BottomLayer.GBL")
    pth = drills(tmp / "Drill_PTH_Through.DRL")
    shapes = [("T", s) for s in top] + [("B", s) for s in bot]
    parent = list(range(len(shapes)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    trees = {l: ([i for i, s in enumerate(shapes) if s[0] == l]) for l in "TB"}
    def at(l, geom):
        return [i for i in trees[l] if shapes[i][1].intersects(geom)]
    for x, y, d in pth:                       # plated barrel joins both layers
        hit = at("T", Point(x, y).buffer(d / 2)) + at("B", Point(x, y).buffer(d / 2))
        assert hit, f"plated hole at {x},{y} touches no copper"
        for h in hit[1:]:
            parent[find(h)] = find(hit[0])
    pads = pad_table(tsv(next(SRC.glob("PickAndPlace*.csv"))), pth)
    mask = {l: unary_union(layer(tmp / f"Gerber_{n}SolderMaskLayer.{e}"))
            for l, n, e in (("T", "Top", "GTS"), ("B", "Bottom", "GBS"))}
    groups = {}
    for key, (x, y, ls) in pads.items():
        assert any(mask[l].intersects(Point(x, y)) for l in ls), f"no mask opening at {key}"
        ids = {find(i) for l in ls for i in at(l, Point(x, y).buffer(0.2))}
        # annulus around THT hole: the drill centre may be void in copper, buffer handles it
        assert len(ids) == 1, f"{key} touches {len(ids)} copper groups"
        groups.setdefault(ids.pop(), []).append(".".join(key))
    islands = {}
    for i, (l, s) in enumerate(shapes):
        r = find(i)
        if r not in groups and s.area > 0.05:
            islands.setdefault(r, []).append((l, round(s.area, 3), [round(v, 2) for v in s.bounds]))
    top_all, bot_all = unary_union(top), unary_union(bot)
    # clearance between copper of different nets
    clear = 9e9
    for l in "TB":
        for a in trees[l]:
            for b in trees[l]:
                if a < b and find(a) != find(b):
                    clear = min(clear, shapes[a][1].distance(shapes[b][1]))
    return groups, islands, clear, pads, pth


# The plan's appendix A, rewritten with this script's pad names. Only used to compare.
PLAN = {
    "GND": "PI.6 PI.9 PI.14 PI.20 PI.25 PI.30 PI.34 PI.39 Q1.E U9.2 H1.4 LED2.K LED3.K LED4.K SW1.3 SW1.4 SW1.5",
    "+5V": "PI.2 R8.2", "IO4": "PI.7 U7.2", "IO17": "PI.11 U8.2",
    "AMP_DRIVE": "U7.1 R9.1", "AMP_KEYING": "U8.1 R10.1", "BASE": "R9.2 R10.2 Q1.B",
    "COLLECTOR": "Q1.C R8.1 C1.2", "FERRITE": "C1.1 H1.3", "AIR_DRIVE": "U7.3 R6.1",
    "AIR_KEYING": "U8.3 R2.1", "AIR_MIDDLE": "R6.2 R2.2 R7.1", "AIR_COIL": "R7.2 H1.1",
    "AIR_RETURN": "U9.3 H1.2", "NC_U9": "U9.1", "LED2_A": "R3.? LED2.A", "LED3_A": "R4.? LED3.A",
    "LED4_A": "R5.? LED4.A", "LED2_IO": "PI.21 R3.?", "LED3_IO": "PI.23 R4.?", "LED4_IO": "PI.29 R5.?",
    "BTN": "PI.35 SW1.1 SW1.2",
}
# 2N3904BU (onsemi TO-92): 1 = emitter, 2 = base, 3 = collector.
ALIAS = {"Q1.1": "Q1.E", "Q1.2": "Q1.B", "Q1.3": "Q1.C"}


def main():
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        zipfile.ZipFile(SRC / "Gerber_Airtime_Hat.zip").extractall(t)
        groups, islands, clear, pads, pth = nets_from_copper(t)
        npth = drills(t / "Drill_NPTH_Through.DRL")
    nets = sorted((sorted(g) for g in groups.values()), key=lambda g: (-len(g), g))
    out, used = {}, []
    # LED polarity is not in the copper; the pad tied to GND is the cathode in v1.
    gnd = next(g for g in nets if "PI.6" in g)
    for led in ("LED2", "LED3", "LED4"):
        k = [n for n in ("1", "2") if f"{led}.{n}" in gnd]
        assert len(k) == 1
        ALIAS[f"{led}.{k[0]}"] = f"{led}.K"
        ALIAS[f"{led}.{'2' if k[0] == '1' else '1'}"] = f"{led}.A"
    named = [sorted(ALIAS.get(p, p) for p in g) for g in nets]
    ok = True
    def norm(s):
        return {re.sub(r"^(R[345])\.\d$", r"\1.?", p) for p in s}
    for name, want in PLAN.items():
        w = set(want.split())
        hit = [g for g in named if norm(g) == w]
        if hit:
            out[name] = hit[0]
            used.append(hit[0])
        else:
            ok = False
            print("MISMATCH", name, "plan:", sorted(w), "copper:", [g for g in named if norm(g) & w])
    rest = [g for g in named if g not in used]
    unc = [g[0] for g in rest if len(g) == 1 and g[0].startswith("PI.")]
    extra = [g for g in rest if not (len(g) == 1 and g[0].startswith("PI."))]
    if extra:
        ok = False
    print(f"{len(out)}/{len(PLAN)} plan nets match the copper; unlisted nets: {extra or 'none'}")
    print(f"unconnected Pi pins ({len(unc)}):", " ".join(sorted(unc, key=lambda s: int(s[3:]))))
    print("floating copper islands > 0.05 mm2:", list(islands.values()) or "none")
    print(f"minimum copper clearance between nets: {clear:.3f} mm")
    print(f"plated holes: {len(pth)}, of which vias: {sum(d < .4 for *_, d in pth)}")
    stray = [h for h in npth if not (38 < h[0] < 69 and 0 < h[1] < 66)]
    print(f"non-plated holes outside the outline: {len(stray)}", stray)
    (OUT / "v1-netlist.json").write_text(json.dumps({
        "source": "docs/AirTime-Hat-PCB/PCBWay files/Gerber_Airtime_Hat.zip",
        "method": "hardware/scripts/capture_v1.py",
        "pin_note": "PI.n is the physical Raspberry Pi pin. Q1/LED pins use E/B/C and K/A.",
        "matches_plan_appendix_a": ok, "nets": out,
        "unconnected_pi_pins": sorted(int(s[3:]) for s in unc),
        "min_clearance_mm": round(clear, 3),
        "npth_outside_outline": stray}, indent=1) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
