#!/usr/bin/env bash
# Ultima-Q2: patch H - FlowGuard also arms when the one-sided buffer sensor starts, and stays,
# at its extreme (see docs/2-instalador/16-flowguard.md).
# Usage: ./scripts/install_flowguard.sh          install
#        ./scripts/install_flowguard.sh --revert undo only this patch's code in mmu_sync_controller.py
set -eu
cd "$(dirname "$0")/.."
python3 flowguard/hh_flowguard_arming.py "$@"
echo
echo "Reinicie o Klipper:  sudo systemctl restart klipper"
