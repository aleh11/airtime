#!/usr/bin/env python3
"""AirTime HAT v2 - single source of truth for airtime-combo, -far and -close.

Everything downstream (schematics, BOMs, simulations, later the layouts) is generated
from this file. Shared circuitry is defined once, in common(), far_path() and
close_path(). Pi pins are PHYSICAL header pin numbers.

VERIFY means: not confirmed against the maker's datasheet or the distributor's page.
Positions are v1 Gerber coordinates in mm (y up). fixed=True ones come from PLAN.md
section 3.2 and may not move; all the others are starting points for phase 4.
"""
from dataclasses import dataclass, field

VERIFY = "VERIFY"
REV = "v2.0"
BOARDS = ("airtime-combo", "airtime-far", "airtime-close")
TITLES = {
    "airtime-combo": "AirTime HAT v2 - Combo (far + close, slide switch)",
    "airtime-far": "AirTime HAT v2 - Far (amplified ferrite antenna)",
    "airtime-close": "AirTime HAT v2 - Close (unamplified air coil)",
}

# ---------------------------------------------------------------- mechanical (PLAN 3.2)
OUTLINE = dict(x=38.575, y=0.024, w=30.0, h=65.0, r=2.7)
MOUNTING_HOLES = [(42.164, 3.556), (65.151, 3.556), (42.164, 61.595), (65.151, 61.595)]
MOUNTING_DRILL = 2.75
TIE_HOLES = [(40.894, 14.732), (48.260, 14.732), (40.894, 52.197), (48.260, 51.943)]
TIE_DRILL = 2.03

# ---------------------------------------------------------------- Raspberry Pi header
PI_PINS = {
    1: "3V3", 2: "5V", 3: "GPIO2", 4: "5V", 5: "GPIO3", 6: "GND", 7: "GPIO4", 8: "GPIO14",
    9: "GND", 10: "GPIO15", 11: "GPIO17", 12: "GPIO18", 13: "GPIO27", 14: "GND", 15: "GPIO22",
    16: "GPIO23", 17: "3V3", 18: "GPIO24", 19: "GPIO10", 20: "GND", 21: "GPIO9", 22: "GPIO25",
    23: "GPIO11", 24: "GPIO8", 25: "GND", 26: "GPIO7", 27: "ID_SD", 28: "ID_SC", 29: "GPIO5",
    30: "GND", 31: "GPIO6", 32: "GPIO12", 33: "GPIO13", 34: "GND", 35: "GPIO19", 36: "GPIO16",
    37: "GPIO26", 38: "GPIO20", 39: "GND", 40: "GPIO21",
}
PI_PINOUT_URL = "https://www.raspberrypi.com/documentation/computers/raspberry-pi.html"
GND_PINS = [n for n, s in PI_PINS.items() if s == "GND"]


@dataclass
class Kind:
    """An orderable part. price is the v1 BOM's listed USD price where there is one."""
    value: str
    symbol: str
    footprint: str
    mfr: str = ""
    mpn: str = ""
    lcsc: str = VERIFY
    datasheet: str = ""
    checked: str = VERIFY          # what was checked, and against which source
    rating: str = ""
    price: str = VERIFY
    machine: bool = True
    in_bom: bool = True


R0603 = "Resistor_SMD:R_0603_1608Metric"
YAGEO = "https://www.yageo.com/upload/media/product/products/datasheet/rchip/PYu-RC_Group_51_RoHS_L_12.pdf"
V1 = "same part as v1 (docs/AirTime-Hat-PCB BOM)"


def res(value, mpn, lcsc, price, checked=V1):
    return Kind(value, "Device:R", R0603, "YAGEO", mpn, lcsc, YAGEO, checked, "0.1 W, 1%", price)


R560 = res("560", "RC0603FR-07560RL", "C114629", "0.001")
R4K7 = res("4.7k", "RC0603FR-074K7L", "C99782", "0.001")
R680 = res("680", "RC0603FR-07680RL", "C112310", "0.001")
R120 = res("120", "RC0603FR-07120RL", "C114640", "0.001")
R10K = res("10k", "RC0603FR-0710KL", VERIFY, VERIFY, "same series as the v1 resistors; LCSC number not checked")
R200 = Kind("200", "Device:R", "Resistor_SMD:R_1206_3216Metric", "UNI-ROYAL", "1206W4F2000T5E", "C18002",
            "https://www.lcsc.com/product-detail/C18002.html",
            "search listing only: 200R 1% 250 mW 1206", "0.25 W, 1%, 1206")
C3N9 = Kind("3.9nF", "Device:C", "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM2165C2A392JA01D", VERIFY,
            "https://search.murata.co.jp/Ceramy/image/img/A01X/G101/ENG/GRM2165C2A392JA01-01.pdf",
            "search listing only: 3900 pF 5% 100 V C0G 0805", "100 V, C0G, 5%")
C_TRIM = Kind("DNP", "Device:C", "Capacitor_SMD:C_0805_2012Metric", checked="not fitted", lcsc="",
              rating="100 V, C0G if ever fitted", price="0")
MMBT3904 = Kind("MMBT3904", "Transistor_BJT:Q_NPN_BEC", "Package_TO_SOT_SMD:SOT-23",
                "Jiangsu Changjing (CJ)", "MMBT3904", "C20526",
                "https://www.onsemi.com/pdf/datasheet/mmbt3904lt1-d.pdf",
                "search listing only: 1=B 2=E 3=C, 40 V, 200 mA", "40 V, 200 mA")
LED_G = Kind("GREEN", "Device:LED", "LED_SMD:LED_0805_2012Metric", "Hubei KENTO", "KT-0805YG", "C2292",
             "https://www.lcsc.com/product-detail/C2292.html",
             "search listing only: yellow-green 568-574 nm, Vf 1.8-2.4 V", "20 mA")
LED_B = Kind("BLUE", "Device:LED", "LED_SMD:LED_0805_2012Metric", "Hubei KENTO", "KT-0805B", "C2293",
             "https://www.lcsc.com/product-detail/C2293.html",
             "search listing only: 469 nm, Vf 3.1 V at 5 mA", VERIFY)
BUTTON = Kind("TS-1187A", "Switch:SW_Push", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", "XKB Connection",
              "TS-1187A-B-A-B", VERIFY, "http://www.helloxkb.com/public/images/pdf/TS-1187A-X-X-X.pdf",
              "footprint from the KiCad library; height and pin pairs not checked", VERIFY)
SLIDE = Kind("JS202011JCQN", "Switch:SW_DPDT_x2", "Button_Switch_SMD:SW_DPDT_CK_JS202011JCQN", "C&K",
             "JS202011JCQN", "C221665",
             "https://dznh3ojzb2azq.cloudfront.net/products/Slide/JS/documents/datasheet.pdf",
             "search listing only: DPDT on-on, 0.3 A 6 V; commons 2 and 5 not checked", "0.3 A at 6 V DC")
SOCKET = Kind("2x20 socket", "airtime:RPi_GPIO", "Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical",
              "ZHOURI", "2.54-2*20", "C2977589", PI_PINOUT_URL, V1, "2.54 mm, through-hole, bottom side",
              "0.216", machine=False)
FERRITE = Kind("FERRITE", "airtime:Coil_Ferrite", "airtime:CoilPads_StrainRelief", checked="board feature",
               lcsc="", in_bom=False, machine=False)
AIR = Kind("AIR", "airtime:Coil_Air", "airtime:CoilPads_StrainRelief", checked="board feature",
           lcsc="", in_bom=False, machine=False)
TP = Kind("TP", "Connector:TestPoint", "TestPoint:TestPoint_Pad_D1.0mm", checked="board feature", lcsc="",
          in_bom=False, machine=False)


@dataclass
class Part:
    ref: str
    kind: Kind
    pins: dict                     # pad number (str) -> net name, None = no connect
    block: str
    pos: tuple = None              # (x, y, rotation, side)
    fixed: bool = False
    dnp: bool = False
    note: str = ""


@dataclass
class Board:
    name: str
    parts: list = field(default_factory=list)

    def nets(self):
        out = {}
        for p in self.parts:
            for pin, net in p.pins.items():
                if net:
                    out.setdefault(net, set()).add((p.ref, pin))
        return out

    def part(self, ref):
        return next(p for p in self.parts if p.ref == ref)


def two(a, b):
    return {"1": a, "2": b}


def common(uses_5v):
    """PLAN 5.1: header, three LEDs, button. Identical on every board."""
    used = {7: "IO4", 11: "IO17", 21: "LED_HB", 23: "LED_NTP", 29: "LED_ANT", 35: "BTN"}
    used.update({n: "GND" for n in GND_PINS})
    if uses_5v:
        used[2] = "+5V"
    parts = [
        Part("J1", SOCKET, {str(n): used.get(n) for n in PI_PINS}, "header", (63.754, 56.515, 0, "B"), True,
             note="Real Pi pin numbers. Pin 1 on the inner column, at the ferrite-pad end."),
    ]
    for led, r, net, kind, what, y in (("LED2", "R3", "LED_HB", LED_G, "HEARTBEAT", 15.37),
                                       ("LED3", "R4", "LED_NTP", LED_G, "NTP", 20.57),
                                       ("LED4", "R5", "LED_ANT", LED_B, "ANTENNA", 25.65)):
        parts += [Part(r, R560, two(net, net + "_A"), "leds", (58.29, y, 180, "T")),
                  # KiCad's LED symbol and footprint: pad 1 = cathode, pad 2 = anode
                  Part(led, kind, two("GND", net + "_A"), "leds", (52.71, y, 0, "T"), note=what)]
    parts += [Part("SW1", BUTTON, two("BTN", "GND"), "button", (52.45, 5.84, 0, "T"), True),
              Part("TP1", TP, {"1": "IO4"}, "tp", (61.0, 40.0, 0, "T")),
              Part("TP2", TP, {"1": "IO17"}, "tp", (61.0, 37.5, 0, "T")),
              Part("TP3", TP, {"1": "GND"}, "tp", (61.0, 35.0, 0, "T"))]
    return parts


def far_path(io4, io17):
    """PLAN 5.2: amplified ferrite path. Drive values are v1's and must not change."""
    return [
        Part("R9", R680, two(io4, "BASE"), "far", (57.0, 41.5, 90, "T")),
        Part("R10", R120, two(io17, "BASE"), "far", (59.0, 41.5, 90, "T")),
        Part("R11", R10K, two("BASE", "GND"), "far", (57.0, 45.0, 90, "T"),
             note="New in v2: holds Q1 off while GPIO4 idles as an input"),
        Part("Q1", MMBT3904, {"1": "BASE", "2": "GND", "3": "COLL"}, "far", (59.56, 45.6, 0, "T")),
        Part("R8", R200, two("+5V", "COLL"), "far", (59.3, 49.0, 0, "T")),
        Part("C1", C3N9, two("COLL", "ANT_F"), "far", (54.4, 49.0, 0, "T")),
        Part("C2", C_TRIM, two("COLL", "ANT_F"), "far", (54.4, 47.0, 0, "T"), dnp=True,
             note="Tuning trim, in parallel with C1. Not fitted"),
        Part("J2", FERRITE, two("ANT_F", "GND"), "far", (52.0, 55.5, 0, "T")),
        Part("TP4", TP, {"1": "BASE"}, "tp", (54.6, 44.5, 0, "T")),
        Part("TP5", TP, {"1": "COLL"}, "tp", (54.6, 42.0, 0, "T")),
        Part("TP6", TP, {"1": "ANT_F"}, "tp", (51.6, 47.0, 0, "T")),
    ]


def close_path(io4, io17):
    """PLAN 5.3: unamplified air-coil path, txtempus's own resistor network."""
    return [
        Part("R6", R4K7, two(io4, "MID"), "close", (52.0, 41.0, 90, "T")),
        Part("R7", R4K7, two("MID", "ANT_A"), "close", (52.0, 44.0, 90, "T")),
        Part("R2", R560, two("MID", io17), "close", (52.0, 38.0, 90, "T")),
        Part("J3", AIR, two("ANT_A", "GND"), "close", (58.5, 55.5, 0, "T")),
        Part("TP7", TP, {"1": "ANT_A"}, "tp", (55.0, 52.3, 0, "T")),
    ]


def build(name):
    if name == "airtime-far":
        return Board(name, common(True) + far_path("IO4", "IO17"))
    if name == "airtime-close":
        return Board(name, common(False) + close_path("IO4", "IO17"))
    if name == "airtime-combo":
        switch = Part("SW2", SLIDE, {"1": "IO4_FAR", "2": "IO4", "3": "IO4_CLOSE",
                                     "4": "IO17_FAR", "5": "IO17", "6": "IO17_CLOSE"},
                      "mode", (55.5, 32.0, 0, "T"),
                      note="Contacts 1/4 = FAR, 3/6 = CLOSE. Slider side for each: VERIFY before silkscreen")
        return Board(name, common(True) + [switch] + far_path("IO4_FAR", "IO17_FAR")
                     + close_path("IO4_CLOSE", "IO17_CLOSE"))
    raise KeyError(name)


# ---------------------------------------------------------------- simulation inputs
# The ferrite coil has NOT been measured. 1.0814 mH is what 3.9 nF tunes to 77.5 kHz.
COIL = dict(L=1.0814e-3, Rs=10.0, Cp=0.0, measured=False)
SIGNALS = {"DCF77": 77.5e3, "WWVB/MSF/JJY60": 60e3, "JJY40": 40e3}


def check():
    """Internal consistency, plus the plan's part counts in table 6.2."""
    want = {"airtime-combo": 17, "airtime-far": 13, "airtime-close": 10}
    for n in BOARDS:
        b = build(n)
        refs = [p.ref for p in b.parts]
        assert len(refs) == len(set(refs)), n
        for net, pins in b.nets().items():
            assert len(pins) > 1, (n, net, pins)
        assert sum(p.kind.machine and not p.dnp for p in b.parts) == want[n], n
        far = "R8" in refs
        assert (b.part("J1").pins["2"] == "+5V") == far, "close must not use 5 V"
        assert b.part("J1").pins["4"] is None
    return True


if __name__ == "__main__":
    check()
    for n in BOARDS:
        b = build(n)
        print(f"\n{n}: {len(b.parts)} parts, {len(b.nets())} nets")
        for net, pins in b.nets().items():
            print(f"  {net:12s}", " ".join(".".join(p) for p in sorted(pins)))
