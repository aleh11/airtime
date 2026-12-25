#!/usr/bin/env bash
# Run a script with KiCad's own Python, which has the pcbnew module. usage: kipy.sh SCRIPT [ARGS]
set -euo pipefail
w=$(readlink -f /opt/kicad10/bin/pcbnew)
export PYTHONPATH=$(grep -ao "/nix/store/[^:' ]*kicad-base[^:' ]*/site-packages" "$w" | head -1)
py=$(ls -d /nix/store/*python3-3.14*-env/bin/python3 | head -1)
s=$1; shift
case $s in /*|*/*) ;; *) s=$(dirname "$0")/$s;; esac
exec "$py" "$s" "$@"
