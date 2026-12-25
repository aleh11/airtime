# Review gate 1

Layout has not started and waits for approval. All tuning results are **provisional**: the ferrite coil has not been measured.

| File | What it is |
|---|---|
| `airtime-*.pdf` | Schematics |
| `airtime-*-bom.csv` | BOMs with datasheet links, stock source and price |
| `../../sim/RESULTS.md` | Simulation results against the plan's pass table |
| `airtime-*-erc.json` | ERC reports, all severities: 0 errors, 0 warnings |
| `netlist-check.txt` | Exported netlists against design.py and PLAN.md section 5: 0 differences |

## Where the plan needs a change

| Plan | Finding | Proposal |
|---|---|---|
| 3.4 #4, C1 peaks at 17 to 20 V | That is ANT_F to ground. The voltage across C1 is 13 to 16 V peak. v1's part is confirmed as 16 V, so it has almost no margin | Reword the finding |
| 4, two carrier states | txtempus also has an OFF state: GPIO4 becomes an input. MSF uses on-off keying | Covered by the idle simulation. R11 matters here too |
| 6.1, C1 at 100 V | JLCPCB has no usable 100 V stock of 3.9 nF C0G. 50 V is stocked, about three times the simulated peak | Allow 50 V C0G |
| 6.1, SMD button | v1's button is 7 mm tall. Common SMD buttons are 1.5 mm | Drawn with a 7 mm SMD part |
| 6.1, prefer Basic parts | v1's Yageo resistors are Extended at JLCPCB | Changed to Basic equivalents, same values |
| 8 phase 0, KiCad PPA | Still blocked. The NixOS cache has KiCad 10.0.8 | `scripts/setup.sh` installs from there |
| 9, coil measurement | A capacitor already on the coil costs about 13 dB at 77.5 kHz, and C2 cannot correct it | Check this before approving the far board |

v1's drill file also has eight stray 2.75 mm holes far outside the outline. They are not carried over.

## Notes for layout

- KENTO numbers the LED anode as terminal 1. KiCad's pad 1 is the cathode. Follow the cathode mark and check the fab preview.
- SW2's slider sits at the connected end: FAR at the pin 1/4 end, CLOSE at the pin 3/6 end.
- Positions in `design.py` marked `fixed` come from the plan. The rest are starting points only.
- `airtime.pretty` holds three footprints drawn for this project. The two switches follow the makers' land patterns. The coil pads are our own dimensions, so check them against real coil wire.
