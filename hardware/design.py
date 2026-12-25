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
    """An orderable part. """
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
    library: str = ""             # JLCPCB Basic or Extended
    machine: bool = True
    in_bom: bool = True


# Stock, price and Basic/Extended status: JLCPCB parts search on 2026-12-25, one-off price in USD.
R0603 = "Resistor_SMD:R_0603_1608Metric"
LCSC_PDF = "https://datasheet.lcsc.com/datasheet/pdf/"
UNIROYAL = LCSC_PDF + "0a975aaa49b7c97f38a963127be4a823.pdf"
V1 = "same part as v1 (docs/AirTime-Hat-PCB BOM)"


def res(value, mpn, lcsc, price):
    # v1's Yageo resistors are Extended at JLCPCB; these are the Basic equivalents.
    return Kind(value, "Device:R", R0603, "UNI-ROYAL", mpn, lcsc, UNIROYAL,
                "datasheet + JLCPCB page", "0.1 W, 1%", price, library="Basic")


R560 = res("560", "0603WAF5600T5E", "C23204", "0.0032")
R4K7 = res("4.7k", "0603WAF4701T5E", "C23162", "0.0014")
R680 = res("680", "0603WAF6800T5E", "C23228", "0.0018")
R120 = res("120", "0603WAF1200T5E", "C22787", "0.0017")
R10K = res("10k", "0603WAF1002T5E", "C25804", "0.0014")
R200 = Kind("200", "Device:R", "Resistor_SMD:R_1206_3216Metric", "UNI-ROYAL", "1206W4F2000T5E", "C18002",
            UNIROYAL, "datasheet + JLCPCB page: 1206 size, W4 = 1/4 W", "0.25 W, 1%, 1206", "0.0047",
            library="Extended")
C3N9 = Kind("3.9nF", "Device:C", "Capacitor_SMD:C_1206_3216Metric", "TDK", "C3216NP02A392J060AA", "C2172438",
            LCSC_PDF + "12f931fe8b43f7eb0f1ba1c4e78c1437.pdf",
            "JLCPCB page. NOT IN STOCK. Stocked alternative is only 50 V: Yageo CC1206JRNPO9BN392, C541503, USD 0.0576, "
            "2206 in stock. Owner to choose", "100 V, C0G/NP0, 5%", "0.0666", library="Extended")
C_TRIM = Kind("DNP", "Device:C", "Capacitor_SMD:C_1206_3216Metric", checked="not fitted", lcsc="",
              rating="C0G, same voltage as C1, if ever fitted", price="0")
MMBT3904 = Kind("MMBT3904", "Transistor_BJT:Q_NPN_BEC", "Package_TO_SOT_SMD:SOT-23",
                "Jiangsu Changjing (JSCJ)", "MMBT3904(RANGE:100-300)", "C20526",
                LCSC_PDF + "9335632bcfa83df8351353eab379720e.pdf",
                "maker's datasheet: 1=B 2=E 3=C, 40 V, 200 mA, 200 mW. onsemi's agrees on the pinout",
                "40 V, 200 mA, 200 mW", "0.0103", library="Basic")
# KENTO calls the anode terminal 1. KiCad's symbol and footprint use pad 1 = cathode, and so do we:
# assembly must follow the cathode mark, not the maker's terminal number.
LED_G = Kind("GREEN", "Device:LED", "LED_SMD:LED_0805_2012Metric", "Hubei KENTO", "KT-0805YG", "C2292",
             LCSC_PDF + "19f6675a4d9f44a93a5d80acb1d1ab12.pdf",
             "datasheet: yellow-green 568-574 nm, Vf 1.8-2.4 V. Its terminal 1 is the ANODE", "25 mA", "0.0157",
             library="Extended")
LED_B = Kind("BLUE", "Device:LED", "LED_SMD:LED_0805_2012Metric", "Hubei KENTO", "KT-0805B", "C2293",
             LCSC_PDF + "9a7fc33381ae4e77b7c41ed47946c877.pdf",
             "datasheet: 460-475 nm, Vf 2.6-3.1 V at 5 mA. Its terminal 1 is the ANODE", "30 mA", "0.0126",
             library="Extended")
BUTTON = Kind("FSM6JSMA", "Switch:SW_Push", "airtime:SW_Push_TE_FSMxJSM", "TE Connectivity",
              "FSM6JSMA", "C178262", LCSC_PDF + "cac5214d41497d2279b462e5ad78ee08.pdf",
              "TE drawing 2-1437565-7: land pattern, pairs 1-2 and 3-4. 7 mm tall like v1's button",
              "50 mA at 24 V DC", "0.3827", library="Extended")
SLIDE = Kind("MST22D18G2", "Switch:SW_DPDT_x2", "airtime:SW_DPDT_MST22D18G2", "SHOU HAN",
             "MST22D18G2", "C431544", LCSC_PDF + "ebfba18577793b36855326f8843bcd45.pdf",
             "maker's drawing: land pattern; commons 2 and 5; slider at the 1/4 end closes 1-2 and 4-5",
             "0.1 A at 12 V DC", "0.0989", library="Extended")
SOCKET = Kind("2x20 socket", "airtime:RPi_GPIO", "Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical",
              "ZHOURI", "2.54-2*20", "C2977589", LCSC_PDF + "3b14debf07a36a1891d4e7bca44d0f5d.pdf", V1,
              "2.54 mm, through-hole, bottom side", "0.3196", library="Extended", machine=False)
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
                      note="Contacts 1/4 = FAR, 3/6 = CLOSE. The slider sits at the end that is connected")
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
