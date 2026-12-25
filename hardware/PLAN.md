# AirTime HAT v2: one optimised board, two single-purpose boards

Execution plan for a coding agent in a cloud session. Written 25 December 2026.

**Repos**

| Repo | Commit reviewed | Role |
|---|---|---|
| `aleh11/airtime` | `9a4ed82` (branch `master`) | All work happens here, on a new branch |
| `aleh11/airtime-website` | `9075e34` (branch `main`) | Read only. Follow-up changes are listed in section 11 |

## 1. Goal

Produce three KiCad projects that share one source of truth:

| Board | Name | What it does |
|---|---|---|
| A | `airtime-combo` | Today's function, cheaper to build. One slide switch replaces three jumper headers |
| B | `airtime-far` | Amplified ferrite path only, about 6 m. No switching |
| C | `airtime-close` | Unamplified air-coil path only, about 10 cm. No switching |

**Done means:** each board has a KiCad 10 project, clean ERC and DRC, a netlist that matches section 5, fab files, renders, and a short bench-test sheet. Nothing gets ordered by the agent.

**Not in scope:** more transmit power, new radio features, firmware changes, website changes, an ID EEPROM.

## 2. Rules for the agent

1. Work on branch `hw/v2-split`. Never push to `master` or `experimental`.
2. Do not edit `VERSION`. A change to it on those branches triggers `.github/workflows/release.yml`.
3. Leave `docs/AirTime-Hat-PCB/` untouched. It is the only record of the v1 board.
4. Do not change GPIO assignments. `internal/gpio/gpio.go` and txtempus depend on them.
5. Take pinouts and footprints from datasheets, never from memory. Record the datasheet link beside each part.
6. Do not invent LCSC numbers, stock or prices. If a lookup is blocked, write `VERIFY` in the BOM.
7. Zero ERC and DRC errors is a gate, not proof the board works.
8. Commit at the end of each phase. Stop at the two review gates in section 8.

## 3. What exists today

### 3.1 File format

The board was drawn in **EasyEDA Standard v6.5.51** (header of every Gerber, dated 2025-09-06). **The editable source is not in the repo.** Only outputs are:

| File, under `docs/AirTime-Hat-PCB/` | Use |
|---|---|
| `PCBWay files/Gerber_Airtime_Hat.zip` | True copper, drills and outline. **Authoritative** |
| `PCBWay files/BOM_Airtime_Hat.csv` | UTF-16, tab separated. Authoritative for values |
| `PCBWay files/PickAndPlace_PCB_Airtime_Hat.csv` | UTF-16, tab separated. Positions |
| `PCBWay files/SCH.pdf` | Out of date, see 3.4 |
| `Schematic - brief.jpg` | Simplified drawing, see 3.4 |

If the owner finds the EasyEDA project, export its JSON and use it as a cross-check. It does not block the work: the circuit is 20 parts, and redrawing it cleanly is better than importing it.

### 3.2 Mechanical data (mm, Gerber coordinates)

| Feature | Value |
|---|---|
| Outline | 30.0 x 65.0, corner radius 2.7, origin corner at (38.575, 0.024) |
| Mounting holes, 4x 2.75 NPTH | (42.164, 3.556) (65.151, 3.556) (42.164, 61.595) (65.151, 61.595) |
| Coil tie holes, 4x 2.03 NPTH | (40.894, 14.732) (48.260, 14.732) (40.894, 52.197) (48.260, 51.943) |
| GPIO socket | 2x20, 2.54 pitch, on the **bottom**. Columns x = 63.754 and 66.294, y = 8.255 to 56.515 |
| Button centre | (52.45, 5.84) |
| Ferrite rod axis | x = about 44.6, along the left edge |
| Copper | 2 layers, 0.45 tracks, ground pour both sides, minimum spacing measured 0.20 |

### 3.3 Current parts

20 parts. **11 are through-hole, with 69 through-hole joints.** The BOM's listed prices add up to about USD 1.05 per board. The dearest lines:

| Part | Listed price | Share |
|---|---|---|
| C1 film capacitor | 0.285 | 27% |
| SW1 button | 0.255 | 24% |
| U2 GPIO socket | 0.216 | 21% |
| Q1 TO-92 transistor | 0.117 | 11% |

### 3.4 Problems found

| # | Finding | Action |
|---|---|---|
| 1 | C1 is **3.9 nF** in the BOM, pick-and-place file and `SCH.pdf`, but **3.3 nF** in `Schematic - brief.jpg` | Use 3.9 nF. Fix the drawing |
| 2 | `SCH.pdf` shows slide switches SW2 to SW4 and single pins U3 to U6. The manufactured board has headers U7 to U9 and H1 | Treat the PDF as an old revision |
| 3 | The three jumper caps are needed but **missing from the BOM** | Removed by design on all boards |
| 4 | C1's part number `ECHU1C392GX5` reads as a **16 V** part. Simulation puts its peak near 17 to 20 V when tuned | Check the datasheet. Use a 100 V C0G part |
| 5 | Q1's base has no pull-down. GPIO4 has a pull-up when idle, and txtempus sets it back to an input on exit. Simulation shows about 8 mA flowing while idle | Add 10 kΩ base to ground |
| 6 | U9 only grounds the air coil. In the other position it connects ground to an unconnected pin | Hard-wire the ground, drop the part |
| 7 | In amplified mode the "low" level turns the carrier fully off rather than reducing it, because R9 and R10 hold the base near 0.5 V | Keep. It works with watches today. Record it in the docs |
| 8 | C1 is only right for 77.5 kHz. See 6.3 | Default unchanged, trim footprint added |

## 4. How the signals behave

From `hzeller/txtempus`, `src/rpi-control.cc`:

| State | GPIO4 (Pi pin 7) | GPIO17 (Pi pin 11) |
|---|---|---|
| Carrier high | Clock output, 3.3 V square wave | Input, high impedance |
| Carrier low | Clock output | Output, driven low |
| Off or exited | Input | Unchanged |

**Why the combo board still needs a switch on GPIO17:** joining R2 and R10 permanently ties Q1's base to the middle of the air-coil divider, which weakens the air-coil signal. Both GPIO4 and GPIO17 must be switched, so use a two-pole switch.

## 5. Target circuits

### 5.1 Shared by all three boards

Pi numbers are physical header pins. LED mapping comes from `DefaultPins` in `internal/gpio/gpio.go`.

| Net | Connects |
|---|---|
| `GND` | Pi 6, 9, 14, 20, 25, 30, 34, 39, LED cathodes, button |
| `LED_HB` | Pi 21 (GPIO9), 560 Ω, green LED2 |
| `LED_NTP` | Pi 23 (GPIO11), 560 Ω, green LED3 |
| `LED_ANT` | Pi 29 (GPIO5), 560 Ω, blue LED4 |
| `BTN` | Pi 35 (GPIO19), SW1 to GND |

> **Header numbering trap.** v1's EasyEDA part numbers the socket mirrored, because it is on the bottom. Its pad 8 is Pi pin 7. The mapping is: even pad *n* is Pi pin *n* - 1, odd pad *n* is Pi pin *n* + 1. In v2, number the footprint with real Pi pin numbers and check it in 3D against a Pi Zero 2 W.

### 5.2 Board B, far range

| Net | Connects |
|---|---|
| `+5V` | Pi 2, R8.1 |
| `IO4` | Pi 7, R9.1 |
| `IO17` | Pi 11, R10.1 |
| `BASE` | R9.2 (680 Ω), R10.2 (120 Ω), R11.1 (10 kΩ, new), Q1 base |
| `COLL` | Q1 collector, R8.2 (200 Ω), C1.1, C2.1 |
| `ANT_F` | C1.2 (3.9 nF), C2.2 (not fitted), ferrite pad 1 |
| `GND` | Q1 emitter, R11.2, ferrite pad 2 |

Removed from v1: R2, R6, R7, U7, U8, U9 and the air-coil pins.

### 5.3 Board C, close range

| Net | Connects |
|---|---|
| `IO4` | Pi 7, R6.1 (4.7 kΩ) |
| `MID` | R6.2, R7.1 (4.7 kΩ), R2.1 (560 Ω) |
| `IO17` | Pi 11, R2.2 |
| `ANT_A` | R7.2, air-coil pad 1 |
| `GND` | Air-coil pad 2 |

Removed from v1: Q1, R8, R9, R10, C1, U7, U8, U9 and the ferrite pins. This board does not use 5 V.

### 5.4 Board A, combo

Both circuits above, plus one **DPDT slide switch**:

| Pole | Common | FAR | CLOSE |
|---|---|---|---|
| 1 | `IO4` | R9.1 | R6.1 |
| 2 | `IO17` | R10.1 | R2.2 |

Label the positions **FAR** and **CLOSE** on the silkscreen, not GA and GB. Label the coil pads **FERRITE** and **AIR**.

## 6. Making it easier to produce

### 6.1 Part changes

| v1 | v2 | Why |
|---|---|---|
| Q1 2N3904, TO-92 | MMBT3904, SOT-23 | Machine placed. Same transistor family. Check the pinout |
| R8 200 Ω axial | 200 Ω, **1206**, at least 0.25 W | Sits flat under the coil. Worst case is 125 mW, so 0805 has no margin |
| C1 3.9 nF film | 3.9 nF, 5% or better, C0G, 100 V, 0805 or 1206 | Cheaper and higher voltage. **Not X7R** |
| 3 mm through-hole LEDs | 0805 LEDs, same colours | Machine placed |
| SW1 through-hole | SMD tactile, same centre position | Machine placed |
| U7, U8, U9 and jumper caps | Gone (B, C), or one SMD DPDT switch (A) | Fewer parts, no user error |
| H1 right-angle pins | Two large plated coil pads per antenna, with strain-relief holes | Coil wires already get soldered on by hand |
| U2 through-hole socket | Keep | Strong, cheap, and the only remaining through-hole part |

Prefer JLCPCB Basic parts where they fit. Use as few distinct values as possible.

### 6.2 Expected result

| | v1 | A combo | B far | C close |
|---|---|---|---|---|
| Machine-placed parts | 9 | 17 | 13 | 10 |
| Through-hole parts | 11 | 1 | 1 | 1 |
| Factory through-hole joints | 69 | 40 | 40 | 40 |
| User jumpers | 3 | 0 | 0 | 0 |

C2 is not fitted, so it is not counted. JLCPCB's published rate in October 2026 was about USD 0.0164 per through-hole joint plus USD 3.58 per order, so the joint saving is small. The bigger wins are fewer hand-placed parts and fewer mistakes. Get real quotes before claiming a saving.

### 6.3 Tuning, measured in simulation

These figures assume a coil of **1.08 mH**, which is what 3.9 nF tunes to 77.5 kHz. **The real coil has not been measured.**

| Signal | Coil current loss with 3.9 nF | Capacitor that would tune it |
|---|---|---|
| DCF77, 77.5 kHz | none | 3.9 nF |
| WWVB, MSF, JJY60, 60 kHz | about 6.5 to 8 dB | about 6.5 nF |
| JJY40, 40 kHz | about 9.5 to 10.5 dB | about 14.6 nF |

**Decision:** ship 3.9 nF, matching v1. Add C2 in parallel with C1, not fitted, for trimming or a later 60 kHz build. Retuning increases radiated signal, so it needs the owner's decision and a check of local limits.

## 7. Layout rules

1. Keep the outline, mounting holes, header, coil tie holes and button centre from 3.2. Existing standoffs and coil positions must still fit.
2. Put all SMD parts on the top. The only bottom-side part is the socket.
3. Keep Q1, R8, C1 and C2 close together with a short loop to the ferrite pads.
4. Board A and B: nothing taller than 1.2 mm under the ferrite rod. No copper pour under its winding, since nearby copper can change tuning. Confirm on the prototype.
5. Tracks: 0.25 signal, 0.5 for +5V, collector and antenna. Clearance at least 0.2. Vias 0.3 drill, 0.6 pad.
6. Ground pour elsewhere on both sides, stitched. No isolated islands.
7. Test points: `IO4`, `IO17`, `GND` on all. Add `BASE`, `COLL`, `ANT_F` on A and B, and `ANT_A` on A and C.
8. Add fiducials. Mark LED polarity, pin 1, board name, `v2.0` and `airtime.diy`.
9. Keep the two QR codes only if they fit at a scannable size. Source image: `PCBWay files/airtime.jpg`. Decode the render to check.
10. Print "Pi Zero 2 W / Pi 3 only" on the back. The README says Pi 4 and 5 are unsupported.

## 8. Work phases

### Phase 0: environment

Install KiCad 10, ngspice, and Python packages `gerbonara` and `shapely`.

A default cloud session was tested on 25 December 2026:

- `apt install kicad` gives **7.0.11**, whose `kicad-cli` has no `erc` or `drc`.
- The KiCad 10 PPA was blocked. The owner needs to allow `ppa.launchpadcontent.net`. The signing key may also need `keyserver.ubuntu.com`.
- `ngspice` 42 installs. Java is present. The Freerouting 1.9.0 jar on GitHub is reachable.

**If KiCad 10 is unavailable:** do phases 1 and 2, then stop and say so. Do not hand over boards without ERC and DRC.

### Phase 1: capture v1

- Unzip the Gerbers. Parse copper and drills with `gerbonara`, and find connected copper with `shapely`.
- Confirm the v1 netlist in the appendix. Save it as `hardware/reference/v1-netlist.json`.
- Render v1 top and bottom to PNG for comparison.

**Pass:** every net in the appendix matches the copper.

### Phase 2: source of truth and simulation

- Write `hardware/design.py`: parts, values, footprints, datasheet links, positions and nets for the three boards. Shared circuitry is defined once.
- Simulate boards A and B in ngspice at 77.5, 60 and 40 kHz, starting from the deck in the appendix.
- Cover: carrier high, carrier low, idle with the 50 kΩ GPIO4 pull-up, C1 at ±5%, coil at ±10%, coil resistance of 10 and 30 Ω.
- Calculate board C's coil current for both levels.

**Pass, using the 1.08 mH coil:**

| Check | Expected |
|---|---|
| Far, coil current at 77.5 kHz | about 48 to 56 mA peak to peak |
| Far, R8 average power | about 90 to 100 mW |
| Far, idle supply current with R11 | under 0.1 mA |
| Far, adding R11 | under 2% change in coil current |
| Close, high to low ratio | about 14 dB |

> **Review gate 1.** Post the three schematics as PDFs, the BOMs and the simulation table. Wait for approval.

### Phase 3: schematics

- Generate three `.kicad_sch` files from `design.py`. They must be readable by a person: left-to-right flow and labelled blocks.
- Run `kicad-cli sch erc`. Export the netlist and compare it pin by pin with `design.py`.

**Pass:** zero ERC errors, every warning explained, no netlist differences.

### Phase 4: layout

- Order: **B, then C, then A.** B proves the critical circuit, C is trivial, and A combines them.
- Place by block, render, look at the image, then route. Script the short nets. Use Freerouting only if it helps.
- Run `kicad-cli pcb drc --schematic-parity --severity-all --format json`.
- Render top, bottom and an angled 3D view. Inspect each image.

**Pass:** zero DRC errors, zero unconnected items, schematic parity clean, section 7 met.

> **Review gate 2.** Post renders and DRC reports. The owner opens the boards in KiCad on a Mac and adjusts placement. Wait for approval.

### Phase 5: independent review

Start a fresh session that has not seen the build reasoning. Give it only the outputs, datasheets and this plan. Ask it to check:

- Socket orientation and pin 1 against the Raspberry Pi drawing
- SOT-23 pinout, LED polarity, switch pin mapping
- Every net in section 5
- C1 voltage rating and dielectric, R8 power rating
- Clearance above the Pi Zero 2 W, including its HDMI and USB connectors

Fix every confirmed finding and rerun phases 3 and 4 checks.

### Phase 6: fab files and docs

For each board, export Gerbers, drills, BOM, placement file, STEP, schematic PDF and renders. Check part rotations against the fab's preview. Write the bench sheet from section 9. Open a **draft** pull request into `master`.

### Folder layout

```text
hardware/
  PLAN.md         this file
  README.md
  design.py
  scripts/        gen_sch.py  gen_pcb.py  check_netlist.py  fab.py
  sim/            decks and results
  reference/      v1-netlist.json  v1 renders
  airtime-combo/  airtime-far/  airtime-close/     KiCad projects
  fab/<board>/    outputs, regenerated by fab.py
  BENCH-TEST.md
```

## 9. Bench tests, done by the owner

**Before layout approval, ideally before phase 2:** measure the ferrite coil you actually ship.

- [ ] Inductance at or near 77.5 kHz, off the board and on it
- [ ] DC resistance
- [ ] Whether a capacitor is already soldered across it. If so, tell the agent, because the tuning maths changes

**On prototypes, order 5 of each before any volume run:**

- [ ] No short between 5V and GND, or 3V3 and GND, before fitting to a Pi
- [ ] Boots on a Pi Zero 2 W. LEDs sweep heartbeat, NTP, antenna
- [ ] Single press, double press and hold all work
- [ ] Idle 5 V current, compared with v1
- [ ] Scope on `COLL` and `ANT_F` at 77.5, 60 and 40 kHz
- [ ] R8 temperature after 30 minutes of Always On
- [ ] Watch sync at 10 cm (C), and at 1, 3 and 6 m (B), side by side with a v1 board
- [ ] Combo board: both switch positions, including switching while transmitting

**Release rule:** B and C must match v1's range within normal variation. If B falls short, trim with C2 before changing anything else.

## 10. Risks

| Risk | Handling |
|---|---|
| Real coil differs from 1.08 mH | Measure first. C2 allows trimming |
| Socket mirrored | Real Pi numbering, 3D check, independent review |
| SMD LEDs hidden by the coil | Check in the 3D render with the rod modelled |
| Coil wires pull off pads | Plated holes plus strain relief, not bare surface pads |
| Emission rules | No increase in drive. The owner stays responsible for local limits |
| Three products to stock | If volume is low, order B and C only and keep A for DIY builders |

## 11. Follow-up in `aleh11/airtime-website`

Do this in a separate pull request after prototypes pass. **Pushing to `main` deploys the live site.**

| File | Change |
|---|---|
| `index.html`, lines 178 to 207 | Parts list, jumper row, antenna modes table |
| `index.html`, lines 352 to 357 | FAQ on versions and range |
| `shop/index.html`, line 72 | Version description |
| `hardware.js`, `PARTS` | `modeHeaders`, `transistor` and `antennaHeader` no longer match |
| `animation/hat.js`, `animation/index.html` | v1 parts, the 200 Ω resistor and the jumper scene |
| `scripts/hat-textures/layers.py` | Hard-coded EasyEDA file names and board origin |
| Products, in the site's admin | Match listings to B and C. They live in the database, not the repo |

Also in `aleh11/airtime`: `README.md` (remove "3x Jumpers" for v2), `docs/Airtime3.pdf` (jumper instructions, section 3.2), and `Schematic - brief.jpg` (3.3 nF).

## 12. Defaults chosen, change before kickoff if wrong

1. Combo uses a slide switch, not jumpers.
2. LEDs become surface-mount.
3. Coil connects by soldering, with no connector.
4. C1 stays at 3.9 nF, so 77.5 kHz remains the best-performing signal.
5. Same outline and transmit drive as v1.
6. Target fab is JLCPCB, with files that PCBWay can also use.

## Appendix A: v1 netlist, recovered from the copper

Pi pin numbers, not EasyEDA pad numbers.

| Net | Pins |
|---|---|
| GND | Pi 6, 9, 14, 20, 25, 30, 34, 39, Q1 emitter, U9.2, H1.4, LED cathodes, SW1.3, SW1.4, SW1.5 |
| +5V | Pi 2, R8.2 |
| IO4 | Pi 7, U7.2 |
| IO17 | Pi 11, U8.2 |
| Amp drive | U7.1, R9.1 |
| Amp keying | U8.1, R10.1 |
| Base | R9.2, R10.2, Q1 base |
| Collector | Q1 collector, R8.1, C1.2 |
| Ferrite | C1.1, H1.3 |
| Air drive | U7.3, R6.1 |
| Air keying | U8.3, R2.1 |
| Air middle | R6.2, R2.2, R7.1 |
| Air coil | R7.2, H1.1 |
| Air return | U9.3, H1.2 |
| Unconnected | U9.1 |
| LED2 | Pi 21, R3, LED2 |
| LED3 | Pi 23, R4, LED3 |
| LED4 | Pi 29, R5, LED4 |
| Button | Pi 35, SW1.1, SW1.2 |

## Appendix B: ngspice starting deck, far range at 77.5 kHz

```spice
* AirTime far-range path, carrier high
Vcc vcc 0 5
Vg  g   0 PULSE(0 3.3 0 20n 20n 6.4316u 12.9032u)
Rg  g   io4 25
R9  io4 b 680
R10 b   io17 120
Ra  io17 0 10meg      ; use 25 for carrier low
R11 b   0 10k
R8  vcc c 200
Q1  c b 0 QN
C1  c x 3.9n
L1  x y 1.0814m       ; assumed, replace with the measured value
Rs  y 0 10            ; assumed coil resistance, also try 30
.model QN NPN(IS=6.734f VAF=74.03 BF=416.4 NE=1.259 ISE=6.734f IKF=66.78m
+ BR=.7371 NC=2 RC=1 CJC=3.638p CJE=4.493p TR=239.5n TF=301.2p RB=10)
.tran 64n 5.16m 4.64m 64n
.meas tran ipp PP i(L1)
.meas tran pr8 AVG par('(v(vcc)-v(c))*(v(vcc)-v(c))/200')
.meas tran vant PP v(x)
.end
```

For the idle case, replace `Vg` with a 3.3 V DC source and `Rg` with 50 kΩ.
