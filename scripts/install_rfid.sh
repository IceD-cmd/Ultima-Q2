#!/usr/bin/env bash
# Ultima-Q2: installs the bb_rfid module (see docs/2-instalador/11-rfid.md).
#   rfid/bb_rfid.py, rfid/bb_rfid_formats.py  -> ~/klipper/klippy/extras/
#   rfid/bb_rfid_catalog.json                 -> ~/printer_data/config/
#   rfid/bb_rfid.cfg                          -> ~/printer_data/config/ (kept if it exists)
#   [include bb_rfid.cfg]                     -> first line of printer.cfg (if missing)
set -eu

REPO="$(cd "$(dirname "$0")/.." && pwd)"
KL_DIR="${KL_DIR:-$HOME/klipper/klippy/extras}"
CFG_DIR="${CFG_DIR:-$HOME/printer_data/config}"
STAMP="$(date +%Y%m%d-%H%M%S)"

for f in bb_rfid.py bb_rfid_formats.py bb_rfid_catalog.json bb_rfid.cfg; do
    [ -f "$REPO/rfid/$f" ] || { echo "missing $REPO/rfid/$f"; exit 1; }
done
[ -d "$KL_DIR" ] || { echo "Klipper extras not found: $KL_DIR"; exit 1; }
[ -f "$CFG_DIR/printer.cfg" ] || { echo "printer.cfg not found in $CFG_DIR"; exit 1; }

python3 -m py_compile "$REPO/rfid/bb_rfid.py" "$REPO/rfid/bb_rfid_formats.py"

cp "$REPO/rfid/bb_rfid.py" "$REPO/rfid/bb_rfid_formats.py" "$KL_DIR/"
echo "copied bb_rfid.py and bb_rfid_formats.py to $KL_DIR"

cp "$REPO/rfid/bb_rfid_catalog.json" "$CFG_DIR/"
echo "copied bb_rfid_catalog.json to $CFG_DIR"

if [ -f "$CFG_DIR/bb_rfid.cfg" ]; then
    echo "kept existing $CFG_DIR/bb_rfid.cfg (compare with rfid/bb_rfid.cfg for new options)"
else
    cp "$REPO/rfid/bb_rfid.cfg" "$CFG_DIR/"
    echo "copied bb_rfid.cfg to $CFG_DIR - EDIT spoolman_url for your server"
fi

if grep -q '^\[include bb_rfid.cfg\]' "$CFG_DIR/printer.cfg"; then
    echo "printer.cfg already includes bb_rfid.cfg"
else
    cp -p "$CFG_DIR/printer.cfg" "$CFG_DIR/printer.cfg.$STAMP.pre_bbrfid.bak"
    sed -i '1i [include bb_rfid.cfg]' "$CFG_DIR/printer.cfg"
    echo "added [include bb_rfid.cfg] to printer.cfg (backup: printer.cfg.$STAMP.pre_bbrfid.bak)"
fi

if grep -q "<IP_DO_SPOOLMAN>" "$CFG_DIR/bb_rfid.cfg"; then
    echo
    echo "ATENCAO: troque <IP_DO_SPOOLMAN> em $CFG_DIR/bb_rfid.cfg pelo endereco do seu Spoolman."
fi

echo
echo "Restart Klipper:  sudo systemctl restart klipper"
echo "Then test:        BB_RFID_INFO READER=1   and   BB_RFID_INFO READER=2"
