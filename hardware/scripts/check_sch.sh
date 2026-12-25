#!/usr/bin/env bash
# Regenerate the schematics, run ERC, compare netlists, export PDFs and PNGs.
# usage: check_sch.sh OUTDIR
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH=/opt/kicad10/bin:$PATH
O=${1:?output directory}; mkdir -p "$O"
/opt/hw/bin/python hardware/scripts/gen_sch.py --symbols /opt/kicad10-symbols
one() {
  local n=$1 s
  s=hardware/$n/$n.kicad_sch
  kicad-cli sch erc --severity-all --format json -o "$O/$n-erc.json" "$s" >/dev/null
  kicad-cli sch export pdf -o "$O/$n.pdf" "$s" >/dev/null
  pdftoppm -r 130 -png -singlefile "$O/$n.pdf" "$O/$n"
  /opt/hw/bin/python - "$O/$n-erc.json" "$n" <<'PY'
import collections, json, sys
v = [x for s in json.load(open(sys.argv[1]))["sheets"] for x in s["violations"]]
print(f"{sys.argv[2]}: ERC errors {sum(x['severity']=='error' for x in v)}, warnings {sum(x['severity']=='warning' for x in v)}",
      dict(collections.Counter(x["type"] for x in v)) or "")
for x in v[:12]:
    print("   ", x["severity"], x["description"], [i["description"] for i in x["items"]])
PY
}
for n in airtime-combo airtime-far airtime-close; do one $n > "$O/$n.log" 2>&1 & done
for j in $(jobs -p); do wait "$j"; done
cat "$O"/airtime-*.log
/opt/hw/bin/python hardware/scripts/check_netlist.py
