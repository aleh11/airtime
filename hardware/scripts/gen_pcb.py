#!/usr/bin/env python3
"""Generate one board from its schematic netlist and the positions in design.py.

usage: kipy.sh gen_pcb.py BOARD     (needs KiCad's own Python, see kipy.sh)
Nets, values and symbol links come from the exported schematic netlist, so DRC's schematic
parity test compares the board with the schematic. Tracks come from a small two-layer maze
router; ground is a pour on both sides with stitching vias.
"""
import heapq, json, math, subprocess, sys, tempfile, uuid
import xml.etree.ElementTree as ET
from pathlib import Path

import pcbnew as K

HW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HW))
import design as D

FPDIR = Path("/opt/kicad10-footprints")
DX, DY = 60.0, 130.0                       # v1 Gerber mm (y up) -> KiCad page mm (y down)
CLEAR, EDGE = 0.2, 0.5
VIA_D, VIA_H = 0.6, 0.3
WIDE = {"+5V", "COLL", "ANT_F", "ANT_A"}   # PLAN section 7 rule 5
G = 0.2                                    # router grid
NAMES = {"airtime-combo": "COMBO", "airtime-far": "FAR", "airtime-close": "CLOSE"}
# No pour, tracks or vias here: the coil lies over it (PLAN section 7 rule 4). v1 coordinates.
COIL_AREA = (D.OUTLINE["x"], 13.0, 50.0, 54.0)
QR_SIZE = 0.4                              # mm per module
QR_QUIET = 3                               # white border, modules
QR_HALF = (29 + 2 * QR_QUIET) * QR_SIZE / 2
QR_AT = {"GitHub": (46.6, 42.6), "airtime.diy": (46.6, 26.0)}   # centres, bottom side
FIDUCIALS = [(48.0, 62.2), (60.3, 2.3), (40.6, 9.0)]

mm = K.FromMM
P = lambda x, y: K.VECTOR2I(mm(x + DX), mm(DY - y))
un = lambda v: (K.ToMM(v.x) - DX, DY - K.ToMM(v.y))


def netlist(name):
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "n.xml"
        subprocess.run(["/opt/kicad10/bin/kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", str(f),
                        str(HW / name / f"{name}.kicad_sch")], check=True, capture_output=True)
        return ET.parse(f).getroot()


class Router:
    """Dijkstra/A* on a grid. Obstacles are kept as shapes and tested by distance."""

    def __init__(self):
        o = D.OUTLINE
        self.x0, self.y0 = o["x"], o["y"]
        self.nx, self.ny = int(o["w"] / G) + 1, int(o["h"] / G) + 1
        self.shapes = []                   # (net, layers, kind, data, extra clearance)

    def add(self, net, layers, kind, data, clear=CLEAR, smd=False):
        self.shapes.append((net, layers, kind, data, clear, smd))

    def pt(self, i, j):
        return self.x0 + i * G, self.y0 + j * G

    def cell(self, x, y):
        return round((x - self.x0) / G), round((y - self.y0) / G)

    @staticmethod
    def dist(kind, d, x, y):
        if kind == "box":
            return math.hypot(max(d[0] - x, 0, x - d[2]), max(d[1] - y, 0, y - d[3]))
        if kind == "circle":
            return math.hypot(x - d[0], y - d[1]) - d[2]
        ax, ay, bx, by, r = d
        L = (bx - ax) ** 2 + (by - ay) ** 2
        t = 0 if L == 0 else max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L))
        return math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)) - r

    def blocked(self, net, half, layer, vias=False):
        b = bytearray(self.nx * self.ny)
        o = D.OUTLINE
        for j in range(self.ny):
            for i in range(self.nx):
                x, y = self.pt(i, j)
                m = min(x - o["x"], y - o["y"], o["x"] + o["w"] - x, o["y"] + o["h"] - y)
                if m < EDGE + half:
                    b[j * self.nx + i] = 1
        for n, layers, kind, d, c, smd in self.shapes:
            own = n == net and n is not None
            if layer not in layers or (own and not (vias and smd)):   # no vias in SMD pads
                continue
            r = half + (0.1 if own else c + 0.005)
            if kind == "seg":
                bx = (min(d[0], d[2]) - d[4], min(d[1], d[3]) - d[4], max(d[0], d[2]) + d[4], max(d[1], d[3]) + d[4])
            else:
                bx = d if kind == "box" else (d[0] - d[2], d[1] - d[2], d[0] + d[2], d[1] + d[2])
            i0, j0 = self.cell(bx[0] - r - G, bx[1] - r - G)
            i1, j1 = self.cell(bx[2] + r + G, bx[3] + r + G)
            for j in range(max(0, j0), min(self.ny, j1 + 1)):
                for i in range(max(0, i0), min(self.nx, i1 + 1)):
                    if self.dist(kind, d, *self.pt(i, j)) < r:
                        b[j * self.nx + i] = 1
        return b

    def route(self, net, width, terms):
        """terms: list of (x, y, layers). Returns tracks and vias, or None."""
        nx = self.nx
        free = [self.blocked(net, width / 2, l) for l in (0, 1)]
        v0, v1 = (self.blocked(net, VIA_D / 2, l, True) for l in (0, 1))
        segs, vias = [], []
        tree = {(*self.cell(terms[0][0], terms[0][1]), l) for l in terms[0][2]}
        todo = list(terms[1:])
        dirs = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
        todo.sort(key=lambda t: math.dist(t[:2], terms[0][:2]))
        for tx, ty, tl in todo:
            goal = self.cell(tx, ty)
            pq, best, prev = [], {}, {}
            h = lambda i, j: (max(abs(i - goal[0]), abs(j - goal[1])) + .414 * min(abs(i - goal[0]), abs(j - goal[1])))
            for i, j, l in tree:
                best[(i, j, l, -1)] = 0
                heapq.heappush(pq, (h(i, j), 0, (i, j, l, -1)))
            end = None
            while pq:
                _, c, s = heapq.heappop(pq)
                if c > best[s]:
                    continue
                i, j, l, d = s
                if (i, j) == goal and l in tl:
                    end = s
                    break
                nxt = []
                for k, (di, dj) in enumerate(dirs):
                    turn = 0 if d < 0 else min((k - d) % 8, (d - k) % 8)
                    if turn > 2:
                        continue
                    a, b = i + di, j + dj
                    if 0 <= a < nx and 0 <= b < self.ny and not free[l][b * nx + a]:
                        # The bottom costs more, which keeps the ground pour there whole
                        nxt.append(((a, b, l, k), (1.414 if di and dj else 1) * (1.25 if l else 1) + turn * 1.0))
                q = j * nx + i
                if not v0[q] and not v1[q]:
                    nxt.append(((i, j, 1 - l, -1), 18))
                for t, dc in nxt:
                    if c + dc < best.get(t, 1e9) - 1e-9:
                        best[t] = c + dc
                        prev[t] = s
                        heapq.heappush(pq, (c + dc + h(t[0], t[1]), c + dc, t))
            if end is None:
                return None
            path = [end]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            tree |= {p[:3] for p in path}
            run = [path[0]]
            for a, b in zip(path, path[1:]):
                if a[2] != b[2]:
                    vias.append(self.pt(*a[:2]))
                    segs += self.simplify(run)
                    run = [b]
                else:
                    run.append(b)
            segs += self.simplify(run)
        for x, y, ls in terms:             # stub from the grid to the exact pad centre
            c = self.pt(*self.cell(x, y))
            for l in ls:
                if (*self.cell(x, y), l) in tree and math.dist(c, (x, y)) > 0.001 and \
                        any(s[4] == l and (s[:2] == c or s[2:4] == c) for s in segs):
                    segs.append((*c, x, y, l))
        return segs, vias

    def simplify(self, run):
        out, k = [], 0
        while k < len(run) - 1:
            d = (run[k + 1][0] - run[k][0], run[k + 1][1] - run[k][1])
            m = k + 1
            while m < len(run) - 1 and (run[m + 1][0] - run[m][0], run[m + 1][1] - run[m][1]) == d:
                m += 1
            out.append((*self.pt(*run[k][:2]), *self.pt(*run[m][:2]), run[k][2]))
            k = m
        return out


class Layout:
    def __init__(self, name):
        self.name, self.design = name, D.build(name)
        self.b = K.CreateEmptyBoard()
        self.b.SetCopperLayerCount(2)
        self.r = Router()
        self.taken = {"T": [], "B": []}    # silkscreen: boxes that text must avoid
        self.fps, self.texts = {}, []      # texts: boxes that vias must avoid

    # ------------------------------------------------------------ board furniture
    def outline(self):
        o = D.OUTLINE
        x0, y0, x1, y1, r = o["x"], o["y"], o["x"] + o["w"], o["y"] + o["h"], o["r"]
        k = r * (1 - math.sqrt(.5))
        for a, b in (((x0 + r, y0), (x1 - r, y0)), ((x1, y0 + r), (x1, y1 - r)), ((x1 - r, y1), (x0 + r, y1)), ((x0, y1 - r), (x0, y0 + r))):
            s = K.PCB_SHAPE(self.b, K.SHAPE_T_SEGMENT)
            s.SetStart(P(*a)); s.SetEnd(P(*b)); self.edge(s)
        for a, m, b in (((x1 - r, y0), (x1 - k, y0 + k), (x1, y0 + r)), ((x1, y1 - r), (x1 - k, y1 - k), (x1 - r, y1)),
                        ((x0 + r, y1), (x0 + k, y1 - k), (x0, y1 - r)), ((x0, y0 + r), (x0 + k, y0 + k), (x0 + r, y0))):
            s = K.PCB_SHAPE(self.b, K.SHAPE_T_ARC)
            s.SetArcGeometry(P(*a), P(*m), P(*b)); self.edge(s)
        self.b.GetDesignSettings().SetAuxOrigin(P(x0, y0))
        self.b.GetDesignSettings().SetGridOrigin(P(x0, y0))

    def edge(self, s):
        s.SetLayer(K.Edge_Cuts); s.SetWidth(mm(0.1)); self.b.Add(s)

    def hole(self, ref, x, y, drill):
        f = K.FOOTPRINT(self.b)
        f.SetReference(ref); f.SetValue(f"NPTH {drill}")
        f.SetAttributes(K.FP_BOARD_ONLY | K.FP_EXCLUDE_FROM_BOM | K.FP_EXCLUDE_FROM_POS_FILES)
        for t in (f.Reference(), f.Value()):
            t.SetVisible(False)
        p = K.PAD(f)
        p.SetAttribute(K.PAD_ATTRIB_NPTH); p.SetShape(K.PAD_SHAPE_CIRCLE)
        p.SetSize(K.VECTOR2I(mm(drill), mm(drill))); p.SetDrillSize(K.VECTOR2I(mm(drill), mm(drill)))
        p.SetLayerSet(K.PAD.UnplatedHoleMask())
        f.Add(p); f.SetPosition(P(x, y)); self.b.Add(f)
        self.r.add(None, (0, 1), "circle", (x, y, drill / 2), 0.3)
        for s in "TB":
            self.taken[s].append((x - drill / 2, y - drill / 2, x + drill / 2, y + drill / 2))

    def furniture(self):
        self.outline()
        for i, (x, y) in enumerate(D.MOUNTING_HOLES):
            self.hole(f"H{i+1}", x, y, D.MOUNTING_DRILL)
        for i, (x, y) in enumerate(D.TIE_HOLES):
            self.hole(f"H{i+5}", x, y, D.TIE_DRILL)
        for i, (x, y) in enumerate(FIDUCIALS):
            f = K.FootprintLoad(str(FPDIR / "Fiducial.pretty"), "Fiducial_1mm_Mask2mm")
            f.SetFPID(K.LIB_ID("Fiducial", "Fiducial_1mm_Mask2mm"))
            f.SetReference(f"FID{i+1}"); f.Reference().SetVisible(False)
            f.SetAttributes(K.FP_SMD | K.FP_BOARD_ONLY | K.FP_EXCLUDE_FROM_BOM | K.FP_EXCLUDE_FROM_POS_FILES)
            f.SetPosition(P(x, y)); self.b.Add(f)
            self.r.add(None, (0,), "circle", (x, y, 1.0), 0.1)
            self.taken["T"].append((x - 1.1, y - 1.1, x + 1.1, y + 1.1))
        x0, y0, x1, y1 = COIL_AREA
        self.r.add(None, (0, 1), "box", COIL_AREA, 0)
        z = K.ZONE(self.b)
        z.SetIsRuleArea(True); z.SetZoneName("coil: no pour, tracks or vias")
        ls = K.LSET(); ls.AddLayer(K.F_Cu); ls.AddLayer(K.B_Cu); z.SetLayerSet(ls)
        z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        self.poly(z, [(x0 - 1, y0), (x1, y0), (x1, y1), (x0 - 1, y1)]); self.b.Add(z)

    def poly(self, z, pts):
        z.Outline().NewOutline()
        for p in pts:
            z.Outline().Append(P(*p))

    # ------------------------------------------------------------ parts and nets
    def parts(self):
        root = netlist(self.name)
        nets = {}
        for n in root.find("nets"):
            item = K.NETINFO_ITEM(self.b, n.get("name"))
            self.b.Add(item)
            for pin in n:
                nets[(pin.get("ref"), pin.get("pin"))] = item
        comps = {c.get("ref"): c for c in root.find("components")}
        assert set(comps) == {p.ref for p in self.design.parts}
        self.terms, self.padlist = {}, []
        for part in self.design.parts:
            c = comps[part.ref]
            lib, fpn = c.findtext("footprint").split(":")
            path = HW / "lib/airtime.pretty" if lib == "airtime" else FPDIR / f"{lib}.pretty"
            f = K.FootprintLoad(str(path), fpn)
            f.SetFPID(K.LIB_ID(lib, fpn))
            f.SetReference(part.ref); f.SetValue(c.findtext("value"))
            for fld in c.find("fields") if c.find("fields") is not None else []:
                if fld.get("name") not in ("Footprint", "Datasheet", "Description"):
                    f.SetField(fld.get("name"), fld.text or "")
                    f.GetField(fld.get("name")).SetVisible(False)
            f.GetField(K.FIELD_T_DATASHEET).SetText(c.findtext("datasheet") or "")
            f.GetField(K.FIELD_T_DESCRIPTION).SetText(c.findtext("description") or "")
            f.SetPath(K.KIID_PATH("/" + c.findtext("tstamps").split()[0]))
            f.SetSheetname("/"); f.SetSheetfile(f"{self.name}.kicad_sch")
            a = f.GetAttributes()
            if not part.kind.in_bom:
                a |= K.FP_EXCLUDE_FROM_BOM | K.FP_EXCLUDE_FROM_POS_FILES
            f.SetAttributes(a); f.SetDNP(part.dnp)
            x, y, rot, side = part.pos
            self.b.Add(f)
            f.SetPosition(P(x, y))
            if side == "B":
                f.Flip(P(x, y), K.FLIP_DIRECTION_LEFT_RIGHT)
            else:
                f.SetOrientationDegrees(rot)
            f.Value().SetVisible(False)
            self.fps[part.ref] = f
            for pad in f.Pads():
                px, py = un(pad.GetPosition())
                key = (part.ref, pad.GetNumber())
                net = nets.get(key)
                if net is not None:
                    pad.SetNet(net)
                nm = net.GetNetname() if net is not None else None
                want = part.pins.get(pad.GetNumber()) if pad.GetNumber() else None
                if want:
                    assert nm.lstrip("/") == want, (key, nm, want)
                bb = pad.GetBoundingBox()
                (ax, ay), (bx, by) = un(bb.GetOrigin()), un(bb.GetEnd())
                box = (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))
                th = pad.GetAttribute() in (K.PAD_ATTRIB_PTH, K.PAD_ATTRIB_NPTH)
                layers = (0, 1) if th else (0,)
                if pad.GetShape() == K.PAD_SHAPE_CIRCLE:
                    self.r.add(nm, layers, "circle", (px, py, (box[2] - box[0]) / 2), CLEAR if nm else 0.3, not th)
                else:
                    self.r.add(nm, layers, "box", box, CLEAR, not th)
                for s in ("TB" if th else "T"):
                    self.taken[s].append((box[0] - .1, box[1] - .1, box[2] + .1, box[3] + .1))
                if pad.GetNumber():
                    self.padlist += [[part.ref, pad.GetNumber(), round(px, 3), round(py, 3), l] for l in layers]
                if want:
                    self.terms.setdefault(want, []).append((px, py, layers))
            for g in f.GraphicalItems():
                if g.GetLayer() in (K.F_SilkS, K.B_SilkS) and g.GetClass() != "PCB_TEXT":
                    self.taken["T" if g.GetLayer() == K.F_SilkS else "B"].append(self.box(g))
        self.net = {n.GetNetname().lstrip("/"): n for n in nets.values()}

    def box(self, item):
        # KiCad pads a text's bounding box with line spacing, so measure the strokes instead
        bb = item.GetEffectiveTextShape().BBox() if hasattr(item, "GetEffectiveTextShape") else item.GetBoundingBox()
        (ax, ay), (bx, by) = un(bb.GetOrigin()), un(bb.GetEnd())
        return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)

    # ------------------------------------------------------------ copper
    def route(self):
        nets = [n for n in self.terms if n != "GND"]
        span = lambda n: max(math.dist(a[:2], b[:2]) for a in self.terms[n] for b in self.terms[n])
        order = sorted(nets, key=lambda n: (n not in WIDE, span(n)))
        base = len(self.r.shapes)
        for attempt in range(25):
            del self.r.shapes[base:]
            done = {}
            for n in order:
                w = 0.5 if n in WIDE else 0.25
                full = self.net[n].GetNetname()
                res = self.r.route(full, w, self.terms[n])
                if res is None:
                    print(f"  retry: {n} was boxed in, routing it earlier")
                    i = order.index(n)
                    order.insert(max(0, i - 4), order.pop(i))
                    break
                done[n] = res
                for x0, y0, x1, y1, l in res[0]:
                    self.r.add(full, (l,), "seg", (x0, y0, x1, y1, w / 2))
                for x, y in res[1]:
                    self.r.add(full, (0, 1), "circle", (x, y, VIA_D / 2))
            else:
                break
        else:
            raise SystemExit("could not route")
        length = 0
        for n, (segs, vias) in done.items():
            for x0, y0, x1, y1, l in segs:
                t = K.PCB_TRACK(self.b)
                t.SetStart(P(x0, y0)); t.SetEnd(P(x1, y1)); t.SetWidth(mm(0.5 if n in WIDE else 0.25))
                t.SetLayer(K.B_Cu if l else K.F_Cu); t.SetNet(self.net[n]); self.b.Add(t)
                length += math.dist((x0, y0), (x1, y1))
            for v in vias:
                self.via(*v, self.net[n])
        print(f"  {len(done)} nets routed, {length:.0f} mm, {sum(len(v) for _, v in done.values())} signal vias")

    def via(self, x, y, net):
        v = K.PCB_VIA(self.b)
        v.SetPosition(P(x, y)); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(VIA_H)); v.SetNet(net)
        self.b.Add(v)
        return v

    def ground(self):
        o, zones = D.OUTLINE, []
        e = EDGE
        x0, y0, x1, y1 = o["x"] + e, o["y"] + e, o["x"] + o["w"] - e, o["y"] + o["h"] - e
        for layer in (K.F_Cu, K.B_Cu):
            z = K.ZONE(self.b)
            z.SetLayer(layer); z.SetNet(self.net["GND"]); z.SetZoneName("GND")
            self.poly(z, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
            z.SetCornerSmoothingType(K.ZONE_SETTINGS.CORNER_SMOOTHING_FILLET); z.SetCornerRadius(mm(o["r"] - e))
            z.SetLocalClearance(mm(0.25)); z.SetMinThickness(mm(0.25))
            z.SetPadConnection(K.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefGap(mm(0.25)); z.SetThermalReliefSpokeWidth(mm(0.4))
            z.SetIslandRemovalMode(K.ISLAND_REMOVAL_MODE_ALWAYS)
            self.b.Add(z); zones.append(z)
        fill = lambda: K.ZONE_FILLER(self.b).Fill(self.b.Zones())
        self.b.BuildConnectivity()          # without it the first fill drops everything as an island
        fill()
        gnd = self.net["GND"].GetNetname()
        blocked = [self.r.blocked(gnd, VIA_D / 2 + 0.06, l, True) for l in (0, 1)]
        polys = [z.GetFilledPolysList(z.GetLayer()) for z in zones]
        whole = lambda f, x, y: all(f.Contains(P(x + a, y + b))
                                    for a in (-.35, 0, .35) for b in (-.35, 0, .35))
        spots = [self.r.pt(i, j) for j in range(self.r.ny) for i in range(self.r.nx)
                 if not blocked[0][j * self.r.nx + i] and not blocked[1][j * self.r.nx + i]]
        under = lambda x, y: any(t[0] - .3 < x < t[2] + .3 and t[1] - .3 < y < t[3] + .3 for t in self.texts)
        legal = [s for s in spots if not self.in_qr(*s) and all(f.Contains(P(*s)) for f in polys)]
        usable = [s for s in legal if all(whole(f, *s) for f in polys)]
        spots = [s for s in usable if not under(*s)]
        pads = [t for t in self.terms["GND"] if len(t[2]) == 1]
        placed = []
        # One next to every surface-mount ground pad, then an even spread
        for px, py, _ in pads:
            near = sorted(spots, key=lambda s: math.dist(s, (px, py)))[:1]
            if near and math.dist(near[0], (px, py)) < 3 and all(math.dist(near[0], q) > 1 for q in placed):
                placed += near
        for s in spots:
            if all(math.dist(s, q) > 4.5 for q in placed):
                placed.append(s)
        for f in polys:                    # every separate patch of pour gets a via, even under text if it must
            for k in range(f.OutlineCount()):
                if not any(f.Contains(P(*s), k) for s in placed):
                    placed += [s for s in spots + usable + legal if f.Contains(P(*s), k) and all(math.dist(s, q) > 1 for q in placed)][:1]
        for s in placed:
            self.via(*s, self.net["GND"])
        for s in placed:
            for side in "TB":
                self.r.add(gnd, (0, 1), "circle", (*s, VIA_D / 2))
        fill()
        print(f"  {len(placed)} stitching vias, pour areas " +
              ", ".join(f"{z.GetFilledArea() / 1e12:.0f} mm2" for z in zones))

    def in_qr(self, x, y):
        h = QR_HALF + .4
        return any(abs(x - a) < h and abs(y - b) < h for a, b in QR_AT.values())

    # ------------------------------------------------------------ silkscreen
    def text(self, s, x, y, size=0.8, side="T", rot=0, just=0, thick=None):
        t = K.PCB_TEXT(self.b)
        t.SetText(s); t.SetTextSize(K.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(thick or max(.15, size * .16)))
        t.SetLayer(K.B_SilkS if side == "B" else K.F_SilkS); t.SetMirrored(side == "B")
        t.SetPosition(P(x, y)); t.SetTextAngleDegrees(rot)
        self.b.Add(t)
        self.taken[side].append(self.box(t)); self.texts.append(self.box(t))
        return t

    def clash(self, bx, side, gap=0.08):
        o = D.OUTLINE
        if bx[0] < o["x"] + .5 or bx[1] < o["y"] + .5 or bx[2] > o["x"] + o["w"] - .5 or bx[3] > o["y"] + o["h"] - .5:
            return True
        return any(bx[0] < t[2] + gap and t[0] < bx[2] + gap and bx[1] < t[3] + gap and t[1] < bx[3] + gap for t in self.taken[side])

    def label(self, item, ref):
        """Move a text to the nearest free spot around its part. False if there is none."""
        f = self.fps[ref]
        pts = [self.box(p) for p in f.Pads()] + [self.box(g) for g in f.GraphicalItems()
                                                if g.GetLayer() == K.F_SilkS and g.GetClass() != "PCB_TEXT"]
        x0, y0, x1, y1 = min(p[0] for p in pts), min(p[1] for p in pts), max(p[2] for p in pts), max(p[3] for p in pts)
        for rot in (0, 90):
            item.SetTextAngleDegrees(rot)
            item.SetPosition(P(0, 0))
            b = self.box(item)
            w, h = b[2] - b[0], b[3] - b[1]
            ox, oy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            for g in (.12, .3, .5, .8):
                for sx, sy in ((cx, y1 + h / 2 + g), (cx, y0 - h / 2 - g), (x0 - w / 2 - g, cy), (x1 + w / 2 + g, cy),
                               (x0 + w / 2, y1 + h / 2 + g), (x1 - w / 2, y1 + h / 2 + g), (x0 + w / 2, y0 - h / 2 - g), (x1 - w / 2, y0 - h / 2 - g)):
                    bx = (sx - w / 2, sy - h / 2, sx + w / 2, sy + h / 2)
                    if not self.clash(bx, "T"):
                        item.SetPosition(P(sx - ox, sy - oy))
                        self.taken["T"].append(self.box(item)); self.texts.append(self.box(item))
                        return True
        return False

    def silk(self):
        title = NAMES[self.name]
        self.text("AirTime", 55.4, 62.4, 1.8)
        self.text(f"{title} {D.REV}", 55.4, 59.9, 1.1)
        self.text("airtime.diy", 55.4, 11.4, 1.0)
        for part in self.design.parts:
            if part.block == "leds" and part.ref.startswith("LED"):
                self.text(part.note, 55.6, part.pos[1] - 1.75, 0.8)
        for ref, lab in (("J2", "FERRITE"), ("J3", "AIR")):
            if ref in self.fps:
                x, y, *_ = self.design.part(ref).pos
                self.text(lab, x, y + 2.05, 0.9)
        if "SW2" in self.fps:
            x, y, *_ = self.design.part("SW2").pos
            self.text("FAR", x - 2.9, y - 5.1, 1.0); self.text("CLOSE", x + 2.6, y - 5.1, 1.0)
        hidden = []
        tps_first = sorted(self.design.parts, key=lambda p: (p.ref != "R11", p.kind is not D.TP))   # tightest first
        for part in tps_first:
            f, r = self.fps[part.ref], self.fps[part.ref].Reference()
            r.SetTextSize(K.VECTOR2I(mm(.8), mm(.8))); r.SetTextThickness(mm(.15)); r.SetKeepUpright(True)
            if part.kind is D.TP:
                r.SetVisible(False)
                t = K.PCB_TEXT(self.b)
                t.SetText(part.pins["1"]); t.SetTextSize(K.VECTOR2I(mm(.8), mm(.8))); t.SetTextThickness(mm(.15)); t.SetLayer(K.F_SilkS)
                self.b.Add(t)
                if not self.label(t, part.ref):
                    self.b.Delete(t); hidden.append(part.ref)
            elif part.ref in ("J1", "J2", "J3"):
                r.SetVisible(False)
            elif not self.label(r, part.ref):
                r.SetVisible(False); hidden.append(part.ref)
        print("  no room on the silkscreen for:", " ".join(hidden) or "none")
        # Bottom, in the strip between the QR codes and the socket
        self.text("Pi Zero 2 W / Pi 3 only", 59.6, 33.0, 1.1, "B", 90)
        self.text(f"AirTime {title} {D.REV}", 56.6, 33.0, 1.1, "B", 90)
        qr = json.loads((HW / "reference/qr.json").read_text())
        for k, (cx, cy) in QR_AT.items():
            self.qr(qr[k]["rows"], cx, cy)
            self.text(k, cx, cy - QR_HALF - .9, 0.9, "B")

    def qr(self, rows, cx, cy):
        """White ink is the light modules plus the quiet zone. The dark ones stay bare."""
        q, n = QR_QUIET, len(rows)
        full = n + 2 * q
        light = lambda r, c: not (q <= r < q + n and q <= c < q + n and rows[r - q][c - q] == "#")
        group = K.PCB_GROUP(self.b)
        self.b.Add(group)
        for r in range(full):
            c = 0
            while c < full:
                e = c
                while e < full and light(r, e):
                    e += 1
                if e > c:                  # x runs right to left: this side is read from below
                    s = K.PCB_SHAPE(self.b, K.SHAPE_T_RECTANGLE)
                    s.SetStart(P(cx + (full / 2 - c) * QR_SIZE, cy + (full / 2 - r) * QR_SIZE))
                    s.SetEnd(P(cx + (full / 2 - e) * QR_SIZE, cy + (full / 2 - r - 1) * QR_SIZE))
                    s.SetFilled(True); s.SetWidth(0); s.SetLayer(K.B_SilkS)
                    self.b.Add(s); group.AddItem(s)
                c = e + 1 if e == c else e

    def save(self):
        tb = self.b.GetTitleBlock()
        tb.SetTitle(D.TITLES[self.name]); tb.SetRevision(D.REV); tb.SetDate("2026-12-25"); tb.SetCompany("airtime.diy")
        out = HW / self.name / f"{self.name}.kicad_pcb"
        pro = out.with_suffix(".kicad_pro")
        keep = pro.read_text()
        K.SaveBoard(str(out), self.b)
        (HW / self.name / "pads.json").write_text(json.dumps(self.padlist) + "\n")   # for check_fab.py
        pro.write_text(keep)               # project settings belong to gen_sch.py
        out.with_suffix(".kicad_prl").unlink(missing_ok=True)


def main():
    name = sys.argv[1]
    L = Layout(name)
    print(name)
    L.furniture(); L.parts(); L.route(); L.silk(); L.ground(); L.save()


if __name__ == "__main__":
    main()
