#!/usr/bin/env python3
"""
hh_eject_free_gate.py - Ultima-Q2 patch G for the BunnyBox fork of Happy Hare 3.4.2 on a QIDI Q2.

MMU_EJECT GATE=n (also HelixScreen's Eject button) of a gate that is NOT the one loaded in the
toolhead. The QIDI Box is multigear (one gear stepper per gate) but has no per-gate post-gear
sensor, so Happy Hare refuses ("Operation not possible. Filament is loaded"), and its crossload
path would unload the toolhead filament and set the global filament position to "unloaded".
With this patch only gate n's gear moves, backwards, homing off gate n's pre-gate sensor; the
selected gate, the filament position and the sync state are restored. While printing, a G-code
that reports extrusion roles (OrcaSlicer "Change extrusion role G-code": _ULTIMA_ROLE ROLE={extrusion_role})
queues the eject: at the next sparse infill (InternalInfill) the toolhead parks at the bin exactly as
for a toolchange, the gear ejects (~16 s on the Q2) and the print resumes at the start of that infill.
No infill after the request: ejected when the print completes (dropped on cancel). Without role
lines in the G-code, or with MMU_EJECT ... NOW=1, it ejects at once (the print stalls while the gear
moves). Gates the print uses
(MMU_START_SETUP REFERENCED_TOOLS through the tool-to-gate map) are refused. A gate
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

LEGACY_EDITS = []  # patch G v1 (2026-11-30): kept only to upgrade a printer patched with it

# 1) MMU_EJECT: a free gate while another one is loaded goes to the new path
LEGACY_EDITS.append((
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
LEGACY_EDITS.append((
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


EDITS = []

# 1) MMU_EJECT: a free gate while another one is loaded goes to the new path (NOW=1: no deferral)
EDITS.append((
"""        if self.check_if_not_calibrated(self.CALIBRATED_ESSENTIAL, check_gates=[gate]): return
        self._fix_started_state()

        can_crossload = (self.mmu_machine.can_crossload or self.mmu_machine.multigear) and self.sensor_manager.has_gate_sensor(self.SENSOR_GEAR_PREFIX, gate)
""",
"""        if self.check_if_not_calibrated(self.CALIBRATED_ESSENTIAL, check_gates=[gate]): return
        self._fix_started_state()
        if self._ultima_eject_free_gate(gate, now=bool(gcmd.get_int('NOW', 0, minval=0, maxval=1))): return @MARK@

        can_crossload = (self.mmu_machine.can_crossload or self.mmu_machine.multigear) and self.sensor_manager.has_gate_sensor(self.SENSOR_GEAR_PREFIX, gate)
"""))

# 2) the new path, the deferral queue and the slicer role hook
EDITS.append((
"""    # Common logic for MMU_UNLOAD and MMU_EJECT
    def _mmu_unload_eject(self, gcmd):
""",
"""    def _ultima_eject_free_gate(self, gate, now=False): @MARK@ v2
        # Returns True when it handled MMU_EJECT (ejected, queued or refused), False to fall back to Happy Hare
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
        # Printing a G-code that reports extrusion roles (OrcaSlicer "Change extrusion role G-code":
        # _ULTIMA_ROLE ROLE={extrusion_role}): wait for the next sparse infill instead of stalling now
        if (not now and getattr(self, '_ultima_roles_seen', False) and self.is_printing()
                and not self.is_mmu_paused() and not self.is_printer_paused()):
            pending = self._ultima_eject_pending_list()
            if gate in pending:
                self.log_always("Gate %d is already waiting for the next sparse infill to be ejected" % gate)
            else:
                pending.append(gate)
                self.log_always("Gate %d will be ejected at the next sparse infill (the print goes on). "
                                "Now: MMU_EJECT GATE=%d NOW=1, cancel: _ULTIMA_ROLE CLEAR=1" % (gate, gate))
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

    def _ultima_eject_pending_list(self): @MARK@
        if not hasattr(self, '_ultima_eject_pending'):
            self._ultima_eject_pending = []
        return self._ultima_eject_pending

    def _ultima_eject_reset(self): @MARK@
        # New print: forget roles seen and gates queued by an earlier (cancelled) print
        self._ultima_roles_seen = False
        dropped = self._ultima_eject_pending_list()
        if dropped:
            self.log_always("Pending eject of gate(s) %s dropped (new print)" % ",".join(str(g) for g in dropped))
        self._ultima_eject_pending = []

    def _ultima_eject_on_print_end(self, state): @MARK@
        # The print had no sparse infill after the request: eject when it completes
        pending = self._ultima_eject_pending_list()
        self._ultima_eject_pending = []
        self._ultima_roles_seen = False
        if not pending:
            return
        if state == "complete":
            self.log_always("Print complete: ejecting gate(s) %s now" % ",".join(str(g) for g in pending))
            for g in pending:
                self.reactor.register_callback(lambda pt, g=g: self._print_event("MMU_EJECT GATE=%d NOW=1" % g))
        else:
            self.log_always("Print %s: pending eject of gate(s) %s dropped" % (state, ",".join(str(g) for g in pending)))

    cmd_ULTIMA_ROLE_help = "Ultima-Q2: extrusion role from the slicer (ROLE=InternalInfill runs pending gate ejects). CLEAR=1 cancels them" @MARK@
    def cmd_ULTIMA_ROLE(self, gcmd): @MARK@
        if gcmd.get_int('CLEAR', 0, minval=0, maxval=1):
            pending = self._ultima_eject_pending_list()
            self.log_always("Pending eject cancelled for gate(s) %s" % ",".join(str(g) for g in pending) if pending else "No pending eject")
            self._ultima_eject_pending = []
            return
        role = gcmd.get('ROLE', '')
        self._ultima_roles_seen = True
        pending = self._ultima_eject_pending_list()
        if role != 'InternalInfill' or not pending:
            return
        if (self.check_if_disabled() or not self.is_printing() or self.is_mmu_paused() or self.is_printer_paused()
                or self.saved_toolhead_operation):
            return # keep them for the next sparse infill
        gates = list(pending)
        self._ultima_eject_pending = []
        self.log_always("Sparse infill: parking at the bin to eject gate(s) %s" % ",".join(str(g) for g in gates))
        # Same park/restore as a toolchange: retract + z-hop, bin (park_toolchange), back to this
        # point (start of the infill), z down, unretract
        self._save_toolhead_position_and_park('toolchange')
        try:
            self.movequeues_wait()
            for g in gates:
                if self.is_mmu_paused():
                    self._ultima_eject_pending.append(g) # error on an earlier gate: keep the rest queued
                    continue
                if not self._ultima_eject_free_gate(g, now=True):
                    self.log_always("Gate %d was not ejected (it is now the loaded gate, or nothing is loaded): "
                                    "use Eject again" % g)
        finally:
            if not self.is_mmu_paused():
                self._restore_toolhead_position('toolchange')

    # Common logic for MMU_UNLOAD and MMU_EJECT
    def _mmu_unload_eject(self, gcmd):
"""))

# 3) the command the slicer calls at each extrusion role change
EDITS.append((
"""        self.gcode.register_command('MMU_EJECT', self.cmd_MMU_EJECT, desc = self.cmd_MMU_EJECT_help)
""",
"""        self.gcode.register_command('MMU_EJECT', self.cmd_MMU_EJECT, desc = self.cmd_MMU_EJECT_help)
        self.gcode.register_command('_ULTIMA_ROLE', self.cmd_ULTIMA_ROLE, desc = self.cmd_ULTIMA_ROLE_help) @MARK@
"""))

# 4) print start: clear the queue of a cancelled print
EDITS.append((
"""            self.is_handling_runout = False
            self._clear_slicer_tool_map()
""",
"""            self.is_handling_runout = False
            self._clear_slicer_tool_map()
            self._ultima_eject_reset() @MARK@
"""))

# 5) print end: eject what is still queued (complete) or drop it (cancel/error)
EDITS.append((
"""            self._standalone_sync = False # Safer to clear this on print end or idle_timeout to standby to avoid user confusion
            self._set_print_state(state)
""",
"""            self._standalone_sync = False # Safer to clear this on print end or idle_timeout to standby to avoid user confusion
            self._ultima_eject_on_print_end(state) @MARK@
            self._set_print_state(state)
"""))


def _revert(src, edits):
    # Undo the given edit set; returns the new source or None if this set is not the one applied
    for old, new in edits:
        new = new.replace("@MARK@", MARK)
        if src.count(new) != 1:
            return None
        src = src.replace(new, old)
    return None if MARK in src else src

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
        out = _revert(src, EDITS) or _revert(src, LEGACY_EDITS)
        if out is None:
            sys.exit("Revert: patched code not found as written by this patch. Nothing written. "
                     "Use --restore-backup to restore %s" % backup)
        compile(out, path, "exec")
        with open(path, "w") as f:
            f.write(out)
        print("Reverted %s" % path)
        return
    if MARK + " v2" in src:
        print("Already patched (%s)" % path) # not an error: install/reapply run this again
        return
    upgraded = False
    if MARK in src:
        # patch G v1 installed: take it out, then apply v2
        out = _revert(src, LEGACY_EDITS)
        if out is None:
            sys.exit("An older patch G is installed but its code does not match. Nothing written. "
                     "Run --restore-backup, then install again")
        src, upgraded = out, True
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
    print("%s %s (%d edits). Backup: %s" % ("Upgraded patch G v1 -> v2 in" if upgraded else "Patched",
                                            path, len(EDITS), backup))

if __name__ == "__main__":
    main()
