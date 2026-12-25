# Layout review

| Check | Result |
|---|---|
| `airtime-*-drc.json` | DRC with schematic parity, all severities: 0 errors, 0 warnings, 0 unconnected |
| `fab-check.txt` | The PCBWay zips read back without KiCad: no opens or shorts, holes match v1, QR codes decode |
| `combo-with-rod.png` | Combo with a nominal 8 mm ferrite rod. LEDs stay visible, nothing tall sits under it |

Phase 5's independent review found no blockers. It worked from the outputs and datasheets only. Fixed from it: J1's placement position is now the body centre, C2 is listed as "do not fit", the QR codes have a wider border.

## Known and accepted

- The green LEDs (2.3 mA through the plan's 560 ohm) will look dimmer than the blue one.
- QR border is 3 modules; the standard asks for 4. There is no room for more beside the board edge.
- C1's voltage: 100 V part chosen. A 50 V one is an acceptable substitute (15.7 V peak in simulation).

## Not verified

- Clearance against Raspberry Pi's own drawing (its site is blocked here). The coil joints are near the microSD end, under an 8.5 mm socket gap.
- PCBWay's rotation convention. Check Q1, the LEDs and SW2 in their preview.
- SW2's contact positions come from the maker's drawing only. Check the first unit with a multimeter.
- The real ferrite coil: size, inductance, and whether it carries its own capacitor.
