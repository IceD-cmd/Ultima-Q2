#!/usr/bin/env bash
# Ultima-Q2: modulo 'nivelar' - assistente de nivelamento da mesa (see docs/2-instalador/13-nivelar.md).
# Usage: ./scripts/install_nivelar.sh          install / update
#        ./scripts/install_nivelar.sh --revert remove the include and the cfg
set -eu
cd "$(dirname "$0")/.."
python3 nivelar/install_nivelar.py "$@"
