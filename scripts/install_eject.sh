#!/usr/bin/env bash
# Ultima-Q2: patch G - MMU_EJECT of a free gate while another gate is loaded, also mid-print
# (see docs/2-instalador/10-ejetar-gate-livre.md).
# Usage: ./scripts/install_eject.sh          install
#        ./scripts/install_eject.sh --revert undo only this patch's code in mmu.py
set -eu
cd "$(dirname "$0")/.."
python3 eject/hh_eject_free_gate.py "$@"
echo
echo "Reinicie o Klipper:  sudo systemctl restart klipper"
echo "Para ejetar no infill durante o print, o OrcaSlicer precisa de, em Impressora >"
echo "G-code da máquina > Change extrusion role G-code:  _ULTIMA_ROLE ROLE={extrusion_role}"
