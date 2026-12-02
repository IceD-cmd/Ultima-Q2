#!/usr/bin/env bash
# Ultima-Q2: patch F - Happy Hare heats with OrcaSlicer's temperature, never Spoolman's
# (see docs/2-instalador/08-temperatura-orca.md).
# Usage: ./scripts/install_orcatemp.sh          install
#        ./scripts/install_orcatemp.sh --revert restore mmu.py and mmu_parameters.cfg
set -eu
cd "$(dirname "$0")/.."
python3 orcatemp/install_orcatemp.py "$@"
