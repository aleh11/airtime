# AirTime HAT v2 hardware

Three boards from one source, `design.py`: **combo** (slide switch for far or close), **far** (ferrite antenna, about 6 m) and **close** (air coil, about 10 cm). For Pi Zero 2 W and Pi 3 only.

## Ordering from PCBWay

Nothing here has been built yet. Order prototypes first and work through [BENCH-TEST.md](BENCH-TEST.md).

Use the files in `fab/<board>/`:

| File | PCBWay field |
|---|---|
| `*-gerbers.zip` | Gerber file |
| `*-bom.csv` | BOM. C2 is listed as "do not fit" on purpose |
| `*-placement.csv` | Centroid / pick-and-place. Origin is the board's bottom-left corner |

Board: 30 x 65 mm, 2 layers, 1.6 mm FR-4, 1 oz copper, white silkscreen on a dark solder mask (the QR codes need the contrast). Smallest track 0.25 mm, gap 0.2 mm, hole 0.3 mm. Ask for a panel with process rails: the board is small and its fiducials sit 2 to 3 mm from the edge. Assembly is top side SMD plus one through-hole socket on the **bottom**.

## Regenerating

```sh
scripts/setup.sh                                 # KiCad 10, ngspice, Python packages
/opt/hw/bin/python sim/run.py                    # simulations -> sim/RESULTS.md
scripts/check_sch.sh OUTDIR                      # schematics, ERC, netlist check
scripts/check_pcb.sh OUTDIR                      # layouts, DRC with schematic parity, renders
/opt/hw/bin/python scripts/fab.py                # PCBWay files -> fab/
/opt/hw/bin/python scripts/check_fab.py          # reads the Gerbers back: opens, shorts, holes, QR codes
```

Running `check_pcb.sh` rebuilds the `.kicad_pcb` files, so it overwrites edits made in KiCad. To keep a manual change, put the position in `design.py`, or stop regenerating that board and run only `fab.py`.

`scripts/gen_qr.py` sets the QR code links. `scripts/capture_v1.py` recovers v1's netlist from its Gerbers. [PLAN.md](PLAN.md) is the original spec; [review/](review) holds the review records.
