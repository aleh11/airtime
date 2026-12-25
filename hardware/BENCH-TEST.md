# Bench tests, HAT v2

Expected figures are simulated with an **unmeasured** 1.08 mH coil (`sim/RESULTS.md`), so treat them as a guide.

## Before ordering

- [ ] **Look for a small capacitor soldered across the ferrite coil. If there is one, take it off** or tell whoever maintains `design.py`. Left on, it costs about 13 dB at 77.5 kHz, and C2 cannot fix that.
- [ ] Coil inductance near 77.5 kHz: ______ mH (3.9 nF suits 1.08 mH). DC resistance: ______ ohm
- [ ] In PCBWay's assembly preview: all three LED cathodes at the bracket end, socket on the bottom, Q1's single leg towards R8

## Before fitting to a Pi (multimeter, no power)

| Check | Pi pins | Expect |
|---|---|---|
| 5V to GND | 2 to 6 | open |
| 3V3 to GND | 1 to 6 | open |
| 5V to 3V3 | 2 to 1 | open |
| Button | 35 to 39 | open, short when pressed |
| Combo switch at FAR | 7 to BASE | about 680 ohm |
| Combo switch at CLOSE | 7 to ANT_A | about 9.4 kohm, no coil fitted |

## On a Pi Zero 2 W

- [ ] Boots. LEDs sweep heartbeat, NTP, antenna
- [ ] Single press, double press and hold all work
- [ ] HAT sits flat; coil joints clear the HDMI and USB shells
- [ ] No current through R8 while idle: 0 V across it (v1 drops about 1.7 V)
- [ ] Combo: works in both positions, and survives switching while transmitting

## Scope, far and combo at FAR, transmitting

| Point | 77.5 kHz | 60 kHz | 40 kHz |
|---|---|---|---|
| Coil current, simulated, peak to peak | 48 to 56 mA | about 23 mA | 16 to 17 mA |
| `COLL` | ____ | ____ | ____ |
| `ANT_F` (up to about 21 V peak, use a x10 probe) | ____ | ____ | ____ |

- [ ] R8 temperature after 30 minutes of Always On: ______ C (about 0.1 W)

## Range, next to a v1 board

| | 10 cm | 1 m | 3 m | 6 m |
|---|---|---|---|---|
| v1 | | | | |
| Far, and combo at FAR | | | | |
| Close, and combo at CLOSE | | | | |

**Release rule:** far and close must match v1 within normal variation. If far falls short, trim with C2 (C0G, 50 V or more, in parallel with C1) before changing anything else. C2 only adds capacitance, so it helps when the coil is *below* 1.08 mH.
