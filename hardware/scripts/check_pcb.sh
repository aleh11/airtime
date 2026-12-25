#!/usr/bin/env bash
# Generate the boards, run DRC with schematic parity, and render. usage: check_pcb.sh OUTDIR [BOARD...]
set -euo pipefail
H=$(cd "$(dirname "$0")/.." && pwd); O=$(mkdir -p "$1" && cd "$1" && pwd); shift
[ $# -gt 0 ] || set -- airtime-far airtime-close airtime-combo
K=/opt/kicad10-full/bin/kicad-cli
one() {
  local n=$1 p=$H/$1/$1.kicad_pcb
  # KiCad unpacks 3D models to fixed names in the temp folder, so parallel jobs each need their own
  local t; t=$(mktemp -d)
  "$H/scripts/kipy.sh" gen_pcb.py "$n"
  $K pcb drc --schematic-parity --severity-all --format json -o "$O/$n-drc.json" "$p" >/dev/null
  python3 - "$O/$n-drc.json" <<'PY'
import collections, json, sys
d = json.load(open(sys.argv[1]))
for k in ("violations", "unconnected_items", "schematic_parity"):
    v = d[k]
    print(f"  {k}: {len(v)}", dict(collections.Counter((x['severity'], x['type']) for x in v)) or "")
    for x in v[:8]:
        print("     ", x["description"], [(i["description"][:70], i["pos"]) for i in x["items"]])
PY
  for s in top bottom; do
    mkdir "$t/$s"; TMPDIR=$t/$s $K pcb render --side $s --background opaque --quality basic -w 1100 --height 2000 --zoom 1.0 -o "$O/$n-$s.png" "$p" >/dev/null &
  done
  wait; rm -rf "$t"
}
pids=()
for n in "$@"; do one "$n" > "$O/$n.log" 2>&1 & pids+=($!); done
rc=0; for j in "${pids[@]}"; do wait "$j" || rc=1; done
for n in "$@"; do cat "$O/$n.log"; done
exit $rc
