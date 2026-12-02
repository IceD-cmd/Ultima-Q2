#!/usr/bin/env bash
# Ultima-Q2: patch E - print start (see docs/2-instalador/07-print-start.md).
# Usage: ./scripts/install_printstart.sh          install / update
#        ./scripts/install_printstart.sh --revert remove the include and the cfg
set -eu
cd "$(dirname "$0")/.."
python3 printstart/install_printstart.py "$@"
