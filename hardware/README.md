# AirTime HAT v2 hardware

`design.py` is the source of truth. Do not edit the generated schematics by hand.

```sh
hardware/scripts/setup.sh                      # KiCad 10, ngspice, Python packages
/opt/hw/bin/python -I hardware/scripts/capture_v1.py   # v1 netlist from the Gerbers
/opt/hw/bin/python hardware/sim/run.py         # simulations -> sim/RESULTS.md
hardware/scripts/check_sch.sh OUTDIR           # schematics, ERC, netlist check, PDFs
/opt/hw/bin/python hardware/scripts/gen_bom.py OUTDIR  # BOMs
```

See [PLAN.md](PLAN.md) for the spec and [review/gate1](review/gate1/README.md) for the current status.
