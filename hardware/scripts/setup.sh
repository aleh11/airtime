#!/usr/bin/env bash
# Phase 0 tools on a cloud session. KiCad comes from the official NixOS cache, because
# ppa.launchpadcontent.net is blocked there. kicad-small has no
# 3D models; the full build is used only for renders and STEP files.
set -euo pipefail
export PATH=/nix/var/nix/profiles/default/bin:$PATH NIX_CONFIG="experimental-features = nix-command flakes"
P=https://releases.nixos.org/nixos/26.11/nixos-26.11.3468.a70507a5bf7d/nixexprs.tar.xz
[ -x /opt/kicad10/bin/kicad-cli ] || nix build "$P#kicad-small" -o /opt/kicad10
[ -x /opt/kicad10-full/bin/kicad-cli ] || nix build "$P#kicad" -o /opt/kicad10-full
command -v ngspice >/dev/null || { apt-get update && apt-get install -y ngspice poppler-utils; }
[ -x /opt/hw/bin/python ] || python3 -m venv /opt/hw
/opt/hw/bin/pip -q install gerbonara==1.6.3 shapely==2.2.0 cairosvg cadquery segno opencv-python-headless zxing-cpp
# A fresh machine has no global library tables, and without them ERC flags every stock part.
C=${KICAD_CONFIG_HOME:-$HOME/.config/kicad/10.0}
mkdir -p "$C"
sym=$(sed -n "s/.*KICAD10_SYMBOL_DIR-'\([^']*\)'.*/\1/p" /opt/kicad10/bin/kicad-cli)
fp=$(sed -n "s/.*KICAD10_FOOTPRINT_DIR-'\([^']*\)'.*/\1/p" /opt/kicad10/bin/kicad-cli)
[ -e "$C/sym-lib-table" ] || install -m644 "$sym/../template/sym-lib-table" "$C/"
[ -e "$C/fp-lib-table" ] || install -m644 "$fp/../template/fp-lib-table" "$C/"
ln -sfn "$sym" /opt/kicad10-symbols
ln -sfn "$fp" /opt/kicad10-footprints
/opt/kicad10/bin/kicad-cli version
