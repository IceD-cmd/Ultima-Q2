#!/usr/bin/env python3
"""
hh_flowguard_arming.py - Ultima-Q2 patch H for the BunnyBox fork of Happy Hare 3.4.2 on a QIDI Q2.

FlowGuard (clog/tangle detection from the sync-feedback buffer) starts disarmed and only arms
after the buffer sensor changes state while the extruder moves. The Q2 buffer has a one-sided
tension sensor (sensor type TO). When the sensor is already at its extreme when FlowGuard is
activated and stays there (the extruder pulls filament that nothing feeds), it never changes
state, so FlowGuard never arms and never triggers. On 14/12/2026 a print ran 1.8 m of extruder
motion with the sensor stuck in tension and nothing was detected.

With this patch, one-sided sensors (CO/TO) also arm after flowguard_max_relief mm of extruder
motion without a state change. After arming, detection is unchanged: it triggers when the
relief effort reaches flowguard_max_relief. Two-sided and proportional sensors are unchanged.

Usage on the printer:  python3 hh_flowguard_arming.py [--revert | --restore-backup] [path/to/mmu_sync_controller.py]

Modifies Happy Hare (github.com/moggieuk/Happy-Hare, fork github.com/Wazzup77/Happy-Hare,
GPLv3); this file may be distributed under the terms of the GNU GPLv3 license.
"""
import os, shutil, sys, warnings
warnings.simplefilter("ignore", SyntaxWarning)  # pre-existing escape warnings in Happy Hare

MARK = "# >>> ultima flowguard_onesided_arming (patch H)"
DEFAULT = os.path.expanduser("~/Happy-Hare/extras/mmu/mmu_sync_controller.py")
BACKUP_SUFFIX = ".pre_flowguardarming.bak"
GUARD = "class _FlowguardEngine(object):"  # refuse to patch anything else

EDITS = []

# 1) accumulator, cleared with the rest of the arming state
EDITS.append((
"""        self._arm_last_state = None
""",
"""        self._arm_last_state = None
        self._arm_abs_motion_mm = 0.0 # Extruder motion (either direction) while disarmed @MARK@
"""))

# 2) arming rule
EDITS.append((
"""            if moved and (changed_state or near_neutral):
""",
"""            # One-sided sensors (CO/TO) that start at their extreme and stay there never change state: @MARK@
            # arm them after flowguard_relief_mm of extruder motion without a change
            self._arm_abs_motion_mm += abs(d_ext)
            onesided_still = cfg.sensor_type in ("CO", "TO") and self._arm_abs_motion_mm >= cfg.flowguard_relief_mm
            if moved and (changed_state or near_neutral or onesided_still):
"""))

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else DEFAULT
    backup = path + BACKUP_SUFFIX
    if "--restore-backup" in sys.argv:
        # Last resort: whole-file restore
        if not os.path.exists(backup):
            sys.exit("No backup %s" % backup)
        shutil.copy2(backup, path)
        print("Restored %s from %s" % (path, backup))
        return
    src = open(path).read()
    if "--revert" in sys.argv:
        # Undo only the code this patch wrote
        if MARK not in src:
            print("Not patched (%s)" % path)
            return
        for i, (old, new) in enumerate(EDITS, 1):
            new = new.replace("@MARK@", MARK)
            n = src.count(new)
            if n != 1:
                sys.exit("Revert edit %d: patched code found %d times (expected 1). Nothing written. "
                         "Use --restore-backup to restore %s" % (i, n, backup))
            src = src.replace(new, old)
        if MARK in src:
            sys.exit("Revert left patch markers behind. Nothing written.")
        compile(src, path, "exec")
        with open(path, "w") as f:
            f.write(src)
        print("Reverted %s (%d edits)" % (path, len(EDITS)))
        return
    if MARK in src:
        print("Already patched (%s)" % path) # not an error: install/reapply run this again
        return
    if GUARD not in src:
        sys.exit("FlowGuard engine not found in %s - refusing to patch" % path)
    for i, (old, new) in enumerate(EDITS, 1):
        new = new.replace("@MARK@", MARK)
        n = src.count(old)
        if n != 1:
            sys.exit("Edit %d: anchor found %d times (expected 1). Nothing written." % (i, n))
        src = src.replace(old, new)
    compile(src, path, "exec")
    if not os.path.exists(backup):
        shutil.copy2(path, backup)
    with open(path, "w") as f:
        f.write(src)
    print("Patched %s (%d edits). Backup: %s" % (path, len(EDITS), backup))

if __name__ == "__main__":
    main()
