#!/usr/bin/env bash
# Ultima-Q2: applies patches A, B and C (see docs/2-instalador/04-patches-obrigatorios.md).
# Idempotent: skips patches already applied, backs up before changing,
# and changes nothing when the expected code is not found exactly once.
set -u

HH_DIR="${HH_DIR:-$HOME/Happy-Hare/extras/mmu}"
KL_DIR="${KL_DIR:-$HOME/klipper/klippy/extras}"
STAMP="$(date +%Y%m%d-%H%M%S)"
CHANGED=0
FAILED=0

ok()   { echo "  [ok]   $*"; }
skip() { echo "  [skip] $*"; }
fail() { echo "  [FAIL] $*"; FAILED=1; }

backup() { cp -p "$1" "$1.$STAMP.bak" && echo "         backup: $1.$STAMP.bak"; }

compile_check() {
    python3 -m py_compile "$1" 2>/dev/null
}

# --- Patch A: MMU_SENSORS ---------------------------------------------------
echo "Patch A - MMU_SENSORS ($HH_DIR/mmu_sensor_manager.py)"
f="$HH_DIR/mmu_sensor_manager.py"
if [ ! -f "$f" ]; then
    fail "file not found"
elif grep -q 'self\.get_all_sensors(inactive=True)' "$f" && ! grep -q 'self\._get_all_sensors(inactive=True)' "$f"; then
    skip "already applied"
else
    n=$(grep -c 'self\._get_all_sensors(inactive=True)' "$f")
    if [ "$n" -ge 1 ]; then
        backup "$f"
        sed -i 's/self\._get_all_sensors(inactive=True)/self.get_all_sensors(inactive=True)/' "$f"
        if compile_check "$f"; then ok "applied ($n line(s))"; CHANGED=1; else fail "syntax check failed, restore the backup"; fi
    else
        fail "expected code not found (different Happy Hare version?)"
    fi
fi

# --- Patch B: lane_data -------------------------------------------------------
echo "Patch B - lane_data ($HH_DIR/mmu.py)"
f="$HH_DIR/mmu.py"
if [ ! -f "$f" ]; then
    fail "file not found"
elif grep -q '_moonraker_push_lane_data(gate_ids or None)$' "$f"; then
    skip "already applied"
else
    n=$(grep -c '_moonraker_push_lane_data(gate_ids)$' "$f")
    if [ "$n" -eq 1 ]; then
        backup "$f"
        sed -i 's/self\._moonraker_push_lane_data(gate_ids)$/self._moonraker_push_lane_data(gate_ids or None)/' "$f"
        if compile_check "$f"; then ok "applied"; CHANGED=1; else fail "syntax check failed, restore the backup"; fi
    else
        fail "expected exactly 1 occurrence, found $n (different Happy Hare version?)"
    fi
fi

# --- Patch C: virtual_sdcard ---------------------------------------------------
echo "Patch C - virtual_sdcard ($KL_DIR/virtual_sdcard.py)"
f="$KL_DIR/virtual_sdcard.py"
if [ ! -f "$f" ]; then
    fail "file not found"
elif grep -q 'direct = os.path.join(self.sdcard_dirname, filename)' "$f"; then
    skip "already applied"
elif ! grep -q 'self.sdcard_dirname = os.path.normpath(os.path.expanduser' "$f"; then
    fail "sdcard_dirname not found (not the QIDI virtual_sdcard?)"
else
    backup "$f"
    if python3 - "$f" <<'EOF'
import sys
p = sys.argv[1]
s = open(p).read()
old = '            fname = os.path.join("/home/mks/printer_data/.temp/", fname)\n'
new = ('            temp_fname = os.path.join("/home/mks/printer_data/.temp/", fname)\n'
       '            fname = temp_fname\n'
       '            if ext != \'.3mf\':\n'
       '                direct = os.path.join(self.sdcard_dirname, filename)\n'
       '                if os.path.isfile(direct) and (not os.path.isfile(temp_fname) or os.path.getmtime(direct) > os.path.getmtime(temp_fname)):\n'
       '                    fname = direct\n')
n = s.count(old)
if n != 1:
    print("         expected exactly 1 occurrence, found %d" % n)
    sys.exit(1)
open(p, "w").write(s.replace(old, new))
EOF
    then
        if compile_check "$f"; then ok "applied"; CHANGED=1; else fail "syntax check failed, restore the backup"; fi
    else
        fail "not applied (file unchanged)"
    fi
fi

echo
if [ "$FAILED" -ne 0 ]; then
    echo "Some patches failed. Nothing was changed in those files; check the messages above."
fi
if [ "$CHANGED" -ne 0 ]; then
    echo "Restart Klipper to load the changes:  sudo systemctl restart klipper"
fi
exit "$FAILED"
