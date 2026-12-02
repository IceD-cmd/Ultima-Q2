#!/usr/bin/env bash
# Ultima-Q2: patch D - runout_use_remaining (see docs/2-instalador/09-fim-de-spool.md).
# Patches Happy Hare, copies the macros, adds the include and the [mmu] parameters.
# Idempotent, backs up every file it changes (*.pre_runoutremain.bak).
set -eu
cd "$(dirname "$0")/.."
python3 runout/install_runout.py
