#!/usr/bin/env python3
"""
hh_eject_free_gate.py - Ultima-Q2 patch G for the BunnyBox fork of Happy Hare 3.4.2 on a QIDI Q2.

MMU_EJECT GATE=n (also HelixScreen's Eject button) of a gate that is NOT the one loaded in the
toolhead. The QIDI Box is multigear (one gear stepper per gate) but has no per-gate post-gear
sensor, so Happy Hare refuses ("Operation not possible. Filament is loaded"), and its crossload
path would unload the toolhead filament and set the global filament position to "unloaded".
With this patch only gate n's gear moves, backwards, homing off gate n's pre-gate sensor; the
selected gate, the filament position and the sync state are restored. It works while printing
(the print waits a few seconds while the gear moves), except for gates the print uses
(MMU_START_SETUP REFERENCED_TOOLS through the tool-to-gate map), which are refused. A gate
that is an EndlessSpool backup of a print gate is ejected with a warning.
Nothing loaded in the toolhead, the selected gate, or an MMU with per-gate gear sensors:
Happy Hare's own MMU_EJECT runs unchanged.

Usage on the printer:  python3 hh_eject_free_gate.py [--revert | --restore-backup] [path/to/mmu.py]

Modifies Happy Hare (github.com/moggieuk/Happy-Hare, fork github.com/Wazzup77/Happy-Hare,
GPLv3); this file may be distributed under the terms of the GNU GPLv3 license.
"""
import os, shutil, sys, warnings
warnings.simplefilter("ignore", SyntaxWarning)  # pre-existing escape warnings in Happy Hare

MARK = "# >>> ultima eject_free_gate (patch G)"
DEFAULT = os.path.expanduser("~/Happy-Hare/extras/mmu/mmu.py")
BACKUP_SUFFIX = ".pre_ejectfree.bak"

EDITS = []

# 1) MMU_EJECT: a free gate while another one is loaded goes to the new path
EDITS.append((
"""        if self.check_if_not_calibrated(self.CALIBRATED_ESSENTIAL, check_gates=[gate]): return
        self._fix_started_state()

        can_crossload = (self.mmu_machine.can_crossload or self.mmu_machine.multigear) and self.sensor_manager.has_gate_sensor(self.SENSOR_GEAR_PREFIX, gate)
""",
"""        if self.check_if_not_calibrated(self.CALIBRATED_ESSENTIAL, check_gates=[gate]): return
        self._fix_started_state()
        if self._ultima_eject_free_gate(gate): return @MARK@

        can_crossload = (self.mmu_machine.can_crossload or self.mmu_machine.multigear) and self.sensor_manager.has_gate_sensor(self.SENSOR_GEAR_PREFIX, gate)
"""))

# 2) the new path
EDITS.append((
"""    # Common logic for MMU_UNLOAD and MMU_EJECT
    def _mmu_unload_eject(self, gcmd):
""",
"""    def _ultima_eject_free_gate(self, gate): @MARK@
        # Returns True when it handled MMU_EJECT (ejected or refused), False to fall back to Happy Hare
        if not self.mmu_machine.multigear or gate < 0 or gate == self.gate_selected:
            return False
        if self.filament_pos == self.FILAMENT_POS_UNLOADED:
            return False # nothing loaded: Happy Hare's own eject is fine
        if self.sensor_manager.has_gate_sensor(self.SENSOR_GEAR_PREFIX, gate):
            return False # per-gate gear sensors: Happy Hare's crossload path
        if self.is_in_print():
            tools = self.slicer_tool_map.get('referenced_tools') or []
            used = {}
            for t in tools:
                if 0 <= t < len(self.ttg_map):
                    used.setdefault(self.ttg_map[t], []).append(t)
            if gate in used:
                self.log_error("Gate %d is used by this print (%s): not ejected"
                               % (gate, ", ".join("T%d" % t for t in used[gate])))
                return True
            if self.endless_spool_enabled and gate < len(self.endless_spool_groups):
                grp = self.endless_spool_groups[gate]
                if any(g != gate and 0 <= g < len(self.endless_spool_groups) and self.endless_spool_groups[g] == grp for g in used):
                    self.log_warning("Gate %d is an EndlessSpool backup for a gate of this print: a runout there will have no spool to switch to" % gate)
        if self.gate_status[gate] == self.GATE_EMPTY:
            self.log_always("Gate %d is already empty" % gate)
            return True
        present = self.sensor_manager.check_gate_sensor(self.SENSOR_PRE_GATE_PREFIX, gate)
        if present is None:
            self.log_error("Gate %d has no pre-gate sensor to stop the eject: not ejected" % gate)
            return True
        if not present:
            self._set_gate_status(gate, self.GATE_EMPTY)
            self.log_always("Gate %d: no filament at the pre-gate sensor, marked empty" % gate)
            return True
        current_gate = self.gate_selected
        self.log_always("Ejecting filament out of gate %d (gate %d stays loaded)" % (gate, current_gate))
        try:
            with self.wrap_sync_gear_to_extruder():
                with self._wrap_suspend_filament_monitoring():
                    self.sync_gear_to_extruder(False)
                    try:
                        self.select_gate(gate)
                        self.selector.filament_drive()
                        self.trace_filament_move("Ejecting filament out of gate", -self.gate_final_eject_distance,
                                                 motor="gear", homing_move=-1,
                                                 endstop_name=self.SENSOR_PRE_GATE_PREFIX, wait=True)
                    finally:
                        self.select_gate(current_gate)
                    self._set_gate_status(gate, self.GATE_EMPTY)
                    self.log_always("The filament in gate %d can be removed" % gate)
        except MmuError as ee:
            self.handle_mmu_error("Filament eject for gate %d failed: %s" % (gate, str(ee)))
        return True

    # Common logic for MMU_UNLOAD and MMU_EJECT
    def _mmu_unload_eject(self, gcmd):
"""))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else DEFAULT
    backup = path + BACKUP_SUFFIX
    if "--restore-backup" in sys.argv:
        # Last resort: whole-file restore. Also drops patches applied after this one.
        if not os.path.exists(backup):
            sys.exit("No backup %s" % backup)
        shutil.copy2(backup, path)
        print("Restored %s from %s" % (path, backup))
        return
    src = open(path).read()
    if "--revert" in sys.argv:
        # Undo only the code this patch wrote, so other patches stay (order-independent)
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
        sys.exit("Already patched (%s)" % path)
    if "VERSION = 3.42" not in src:
        sys.exit("Not Happy Hare 3.4.2 - refusing to patch")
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
