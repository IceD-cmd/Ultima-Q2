#!/usr/bin/env python3
"""
hh_runout_remaining.py - port of q2-offload's Happy Hare patch 0009 (runout_use_remaining)
to the BunnyBox fork of Happy Hare 3.4.2 (Wazzup77/Happy-Hare, branch bunnybox) on a QIDI Q2.

Behaviour with `runout_use_remaining: 1` in [mmu]:
  * runout on the selected gate's pre-gate sensor (and later on the shared mmu_gate sensor)
    no longer pauses: the print goes on with the filament left in the path;
  * when the end clears the extruder entry sensor the toolhead parks (park_runout = chute),
    the extruder pushes the rest out through the nozzle in chunks (wipe macro between chunks),
    then EndlessSpool loads the next gate of the group, or the print pauses with the path clear;
  * a toolchange/unload while the remains are in the path pushes them out the same way (no cut);
  * FlowGuard is kept off while the remains are being printed;
  * print complete (v2): spool still at the box -> nothing; pre-gate empty but filament still in the
    hub/toolhead -> pushed out through the nozzle at the chute, gate marked empty.
  * remaining-filament recovery (v3, 2026-12-14):
      - print cancelled: same clean-up as print complete (before the cancel macro, heater still on);
      - bootup: when the sensors point to another gate but the toolhead still holds the rest of the
        persisted gate (its pre-gate is empty), keep the persisted gate so the next unload/toolchange
        pushes the rest out instead of treating another gate as loaded;
      - pushing the rest out stops and asks for help when the box's mmu_gate sensor still sees
        filament after `runout_remains_stage_max` mm (spool still attached or jam), or when the
        extruder sensor is still triggered `runout_remains_stage_max` mm after mmu_gate cleared.

Usage on the printer:  python3 hh_runout_remaining.py [--revert | --restore-backup] [path/to/mmu.py]

Based on cedbossneo/q2-offload patch 0009 (GPLv3); modifies Happy Hare (moggieuk/Happy-Hare,
fork Wazzup77/Happy-Hare, GPLv3). Rewritten for 3.4.2 in 2026-11 for Ultima-Q2.
This file may be distributed under the terms of the GNU GPLv3 license.
"""
import os, shutil, sys, warnings
warnings.simplefilter("ignore", SyntaxWarning)  # pre-existing escape warnings in Happy Hare

MARK = "# >>> runout_use_remaining (port of q2-offload patch 0009)"
DEFAULT = os.path.expanduser("~/Happy-Hare/extras/mmu/mmu.py")
BACKUP_SUFFIX = ".pre_runoutremain.bak"

EDITS = []

# 1) config parameters
EDITS.append((
"""        self.endless_spool_eject_gate = config.getint('endless_spool_eject_gate', -1, minval=-1, maxval=self.num_gates - 1)
""",
"""        self.endless_spool_eject_gate = config.getint('endless_spool_eject_gate', -1, minval=-1, maxval=self.num_gates - 1)
        @MARK@
        self.runout_use_remaining = config.getint('runout_use_remaining', 0, minval=0, maxval=1)
        self.runout_remains_speed = config.getfloat('runout_remains_speed', 3., minval=0.5, maxval=20.) # mm/s of filament through the nozzle
        self.runout_remains_chunk = config.getfloat('runout_remains_chunk', 100., minval=10.) # mm pushed between two wipes
        self.runout_remains_wipe_macro = config.get('runout_remains_wipe_macro', '_MMU_RUNOUT_REMAINS_WIPE')
        self.runout_remains_park_macro = config.get('runout_remains_park_macro', '_MMU_RUNOUT_REMAINS_PARK') # Used outside a print
"""))

# 2) FlowGuard stays off while the remains are printed (the end passing the buffer would trip it)
EDITS.append((
"""        self.sensor_manager.enable_runout(self.gate_selected)
        self.sync_feedback_manager.activate_flowguard(eventtime)
        self.runout_last_enable_time = eventtime
""",
"""        self.sensor_manager.enable_runout(self.gate_selected)
        if not self.is_printing_runout_remains(): @MARK@
            self.sync_feedback_manager.activate_flowguard(eventtime)
        self.runout_last_enable_time = eventtime
"""))

# 3) Toolchange / unload with the remains in the path: push them out through the nozzle, no cut
EDITS.append((
"""        self.log_debug("Unloading tool %s" % self.selected_tool_string())
        # Use the actual tool that was in use *before* this toolchange began
""",
"""        if self.is_printing_runout_remains(): @MARK@
            self.log_info("Run-out filament remains in the path: pushing them out through the nozzle instead of unloading")
            self._set_last_tool(self.tool_selected if prev_tool is None else prev_tool)
            self._record_tool_override()
            self._purge_runout_remains()
            return

        self.log_debug("Unloading tool %s" % self.selected_tool_string())
        # Use the actual tool that was in use *before* this toolchange began
"""))

# 4) New methods, before _get_next_endless_spool_gate
EDITS.append((
"""    def _get_next_endless_spool_gate(self, tool, gate):
""",
"""    @MARK@
    def can_use_runout_remaining(self):
        return (bool(self.runout_use_remaining)
                and self.gate_selected >= 0
                and not self.has_encoder()
                and self.sensor_manager.has_sensor(self.SENSOR_EXTRUDER_ENTRY))

    # Read from the sensors (not remembered): spool ran out at its pre-gate but filament still in the extruder
    def is_printing_runout_remains(self):
        return (self.can_use_runout_remaining()
                and self.filament_pos >= self.FILAMENT_POS_EXTRUDER_ENTRY
                and self.sensor_manager.check_gate_sensor(self.SENSOR_PRE_GATE_PREFIX, self.gate_selected) is False)

    def _runout_remains_wipe(self):
        if self.runout_remains_wipe_macro and self.printer.lookup_object("gcode_macro %s" % self.runout_remains_wipe_macro, None) is not None:
            self.wrap_gcode_command(self.runout_remains_wipe_macro)

    # Push the end of a run-out filament out through the nozzle. Nothing upstream grips it any more
    def _purge_runout_remains(self):
        if self.is_in_print():
            self._save_toolhead_position_and_park('runout') # park_runout = over the chute
        elif self.runout_remains_park_macro and self.printer.lookup_object("gcode_macro %s" % self.runout_remains_park_macro, None) is not None:
            self.wrap_gcode_command(self.runout_remains_park_macro)
        else:
            raise MmuError("Run-out filament remains in the path and '%s' is not defined: push them out by hand, then MMU_RECOVER LOADED=0" % self.runout_remains_park_macro)

        bowden_length = self.calibration_manager.get_bowden_length()
        if bowden_length is None or bowden_length <= 0:
            bowden_length = self.bowden_homing_max
        max_length = bowden_length + self.gate_homing_max + self.toolhead_extruder_to_nozzle
        speed = self.runout_remains_speed

        with self.wrap_action(self.ACTION_PURGING):
            self._ensure_safe_extruder_temperature(wait=True)
            self.log_info("Pushing the rest of the run-out filament out through the nozzle at %.1fmm/s..." % speed)
            total = 0.
            while self.sensor_manager.check_sensor(self.SENSOR_EXTRUDER_ENTRY) and total < max_length:
                chunk = min(self.runout_remains_chunk, max_length - total)
                actual, homed, _, _ = self.trace_filament_move(
                    "Push run-out filament end to the extruder entry", chunk, speed=speed,
                    motor="gear+extruder", homing_move=-1, endstop_name=self.SENSOR_EXTRUDER_ENTRY)
                total += abs(actual)
                if homed:
                    break
                self._runout_remains_wipe()
            if self.sensor_manager.check_sensor(self.SENSOR_EXTRUDER_ENTRY):
                self._set_filament_pos_state(self.FILAMENT_POS_UNKNOWN)
                raise MmuError("End of the run-out filament did not clear the extruder entry sensor after pushing %.1fmm.\\n"
                               "Pull the rest of the filament out by hand, then MMU_RECOVER LOADED=0" % total)
            self.trace_filament_move("Push run-out filament end past the extruder gears",
                                     self.toolhead_entry_to_extruder + 10., speed=speed, motor="extruder", wait=True)
            self._runout_remains_wipe()

        self._set_filament_pos_state(self.FILAMENT_POS_UNLOADED)
        self.log_info("Run-out filament pushed out after %.1fmm. ~%.0fmm stays below the extruder gears (pushed out by the next load)"
                      % (total, max(0., self.toolhead_extruder_to_nozzle - 10.)))

    # The end of a run-out filament cleared the extruder entry sensor
    def _runout_remains_printed(self, sensor):
        with self._wrap_suspend_filament_monitoring():
            self.is_handling_runout = True
            self._save_toolhead_position_and_park('runout')
            gate = self.gate_selected
            self.log_info("Filament from T%d (gate %d) used up (end seen by %s)" % (self.tool_selected, gate, sensor))
            self._purge_runout_remains()

            if self.endless_spool_enabled:
                self._next_tool = self.tool_selected
                self._set_gate_status(gate, self.GATE_EMPTY)
                next_gate, msg = self._get_next_endless_spool_gate(self.tool_selected, gate)
                if next_gate != -1:
                    self.log_info("Remapping T%d to gate %d" % (self.tool_selected, next_gate))
                    self.select_gate(next_gate)
                    self._remap_tool(self.tool_selected, next_gate)
                    self._select_and_load_tool(self.tool_selected, purge=self.PURGE_STANDALONE)
                    self._continue_after("endless_spool")
                    self.pause_resume.send_resume_command() # Undo what runout sensor handling did
                    return
                detail = "\\nNo alternative gates available after checking %s" % msg
            else:
                detail = ""
            raise MmuError("Spool on gate %d ran out and the filament left in the path has been printed%s\\n"
                           "Load a new spool into gate %d, load T%d (MMU_CHANGE_TOOL TOOL=%d), then RESUME"
                           % (gate, detail, gate, self.tool_selected, self.tool_selected))

    def _get_next_endless_spool_gate(self, tool, gate):
"""))

# 5) Runout sensor handler
EDITS.append((
"""                        if self.endless_spool_enabled and self.endless_spool_eject_gate == gate:
                            self.log_trace("Ignoring filament runout detected by %s because endless_spool_eject_gate is active on that gate" % raw_sensor)
                        else:
                            process_runout = True

                    elif sensor == self.SENSOR_GATE and gate is None:
                        process_runout = True
""",
"""                        if self.endless_spool_enabled and self.endless_spool_eject_gate == gate:
                            self.log_trace("Ignoring filament runout detected by %s because endless_spool_eject_gate is active on that gate" % raw_sensor)
                        elif self.is_printing_runout_remains(): @MARK@
                            self.log_info("Spool on gate %d ran out. Printing the filament left in the path before handling the runout" % gate)
                            self.sync_feedback_manager.deactivate_flowguard(self.reactor.monotonic())
                        else:
                            process_runout = True

                    elif sensor == self.SENSOR_GATE and self.is_printing_runout_remains():
                        self.log_debug("End of the run-out filament passed %s" % raw_sensor)

                    elif sensor == self.SENSOR_GATE and gate is None:
                        process_runout = True
"""))

EDITS.append((
"""                    elif sensor.startswith(self.SENSOR_EXTRUDER_ENTRY):
                        raise MmuError("Filament runout occured at extruder. Manual intervention is required")
""",
"""                    elif sensor.startswith(self.SENSOR_EXTRUDER_ENTRY) and self.is_printing_runout_remains(): @MARK@
                        remains_printed = True

                    elif sensor.startswith(self.SENSOR_EXTRUDER_ENTRY):
                        raise MmuError("Filament runout occured at extruder. Manual intervention is required")
"""))

EDITS.append((
"""                if process_runout:
                    self._runout(event_type="runout", sensor=sensor) # Will send_resume_command() or fail and pause
                else:
                    self.pause_resume.send_resume_command() # Undo what runout sensor handling did
""",
"""                if process_runout:
                    self._runout(event_type="runout", sensor=sensor) # Will send_resume_command() or fail and pause
                elif remains_printed: @MARK@
                    self._runout_remains_printed(sensor) # Will send_resume_command() or fail and pause
                else:
                    self.pause_resume.send_resume_command() # Undo what runout sensor handling did
"""))

EDITS.append((
"""        sensor = self.sensor_manager.get_unitless_sensor_name(raw_sensor)
        process_runout = False

        try:
            with self.wrap_sync_gear_to_extruder():
                if eventtime < self.runout_last_enable_time:
""",
"""        sensor = self.sensor_manager.get_unitless_sensor_name(raw_sensor)
        process_runout = False
        remains_printed = False @MARK@

        try:
            with self.wrap_sync_gear_to_extruder():
                if eventtime < self.runout_last_enable_time:
"""))



# --- v2 (2026-12-02): print end with the remains still in the path -------------------------------------------
# Separate marker so a printer patched with v1 is upgraded by applying only these edits.
MARK2 = MARK + " v2 print-end"
EDITS_V2 = []

# 1) MMU_PRINT_END STATE=complete (called by MMU_END in PRINT_END): before the final park
EDITS_V2.append((
"""                if not idle_timeout and end_state in ["complete"]:
                    self._save_toolhead_position_and_park("complete")
""",
"""                if not idle_timeout and end_state in ["complete"]:
                    self._runout_remains_print_end() @MARK2@
                    self._save_toolhead_position_and_park("complete")
"""))

# 2) the method
EDITS_V2.append((
"""    cmd_MMU_LOG_help = "Logs messages in MMU log"
""",
"""    # Print complete. Spool still at the box (pre-gate sensor has filament): nothing, it can be rewound later. @MARK2@
    # Pre-gate empty but filament still in the hub and toolhead, or only the toolhead: the box can no longer
    # pull it back, so push it out through the nozzle at the chute until every sensor is clear, and mark the
    # gate empty. The next print then does a normal load from a gate that has filament.
    def _runout_remains_print_end(self):
        try:
            gate = self.gate_selected
            if self.is_printing_runout_remains():
                self.log_always("Print end: spool on gate %d ran out and the box can no longer pull the rest back. "
                                "Pushing it out through the nozzle" % gate)
                with self._wrap_suspend_filament_monitoring():
                    self._purge_runout_remains() # parks at the chute (park_runout), FILAMENT_POS_UNLOADED when done
                self._set_gate_status(gate, self.GATE_EMPTY)
            elif (self.can_use_runout_remaining() and self.filament_pos == self.FILAMENT_POS_UNLOADED
                    and self.sensor_manager.check_gate_sensor(self.SENSOR_PRE_GATE_PREFIX, gate) is False
                    and self.gate_status[gate] != self.GATE_EMPTY):
                # Already pushed out by MMU_UNLOAD on print end (unload_tool): the gate is empty too
                self._set_gate_status(gate, self.GATE_EMPTY)
        except MmuError as ee:
            # The print is over: report, do not pause
            self.log_error("Print end: could not push out the run-out filament: %s" % str(ee))

    cmd_MMU_LOG_help = "Logs messages in MMU log"
"""))

# --- v3 (2026-12-14): remaining-filament recovery (cancel, bootup, limits) --------------------------------------
# 14/12/2026: the spool on gate 3 ran out, the print was cancelled 2 min later (remains left in the path),
# and at the next bootup Happy Hare picked gate 1 (the only gate with pre-gate + mmu_gate triggered) and
# called it loaded. The remains were no longer recognised and the next print extruded nothing useful.
MARK3 = MARK + " v3 recovery"
EDITS_V3 = []

# 1) parameter
EDITS_V3.append((
"""        self.runout_remains_park_macro = config.get('runout_remains_park_macro', '_MMU_RUNOUT_REMAINS_PARK') # Used outside a print
""",
"""        self.runout_remains_park_macro = config.get('runout_remains_park_macro', '_MMU_RUNOUT_REMAINS_PARK') # Used outside a print
        self.runout_remains_stage_max = config.getfloat('runout_remains_stage_max', 1000., minval=100.) # mm per stage before asking for help @MARK3@
"""))

# 2) push loop: two stages, each limited to runout_remains_stage_max
EDITS_V3.append((
"""            total = 0.
            while self.sensor_manager.check_sensor(self.SENSOR_EXTRUDER_ENTRY) and total < max_length:
                chunk = min(self.runout_remains_chunk, max_length - total)
                actual, homed, _, _ = self.trace_filament_move(
                    "Push run-out filament end to the extruder entry", chunk, speed=speed,
                    motor="gear+extruder", homing_move=-1, endstop_name=self.SENSOR_EXTRUDER_ENTRY)
                total += abs(actual)
                if homed:
                    break
                self._runout_remains_wipe()
            if self.sensor_manager.check_sensor(self.SENSOR_EXTRUDER_ENTRY):
                self._set_filament_pos_state(self.FILAMENT_POS_UNKNOWN)
                raise MmuError(""",
"""            total = 0.
            gate_clear_at = None @MARK3@ (where the end passed the box's mmu_gate sensor; None = not yet)
            tries = int(2 * self.runout_remains_stage_max / self.runout_remains_chunk) + 3 # no endless loop if a move does nothing
            while self.sensor_manager.check_sensor(self.SENSOR_EXTRUDER_ENTRY) and tries > 0:
                tries -= 1
                if gate_clear_at is None and not self.sensor_manager.check_sensor(self.SENSOR_GATE):
                    gate_clear_at = total
                limit = self.runout_remains_stage_max + (0. if gate_clear_at is None else gate_clear_at)
                if total >= limit:
                    break
                chunk = min(self.runout_remains_chunk, limit - total)
                actual, homed, _, _ = self.trace_filament_move(
                    "Push run-out filament end to the extruder entry", chunk, speed=speed,
                    motor="gear+extruder", homing_move=-1, endstop_name=self.SENSOR_EXTRUDER_ENTRY)
                total += abs(actual)
                if homed:
                    break
                self._runout_remains_wipe()
            if self.sensor_manager.check_sensor(self.SENSOR_EXTRUDER_ENTRY):
                self._set_filament_pos_state(self.FILAMENT_POS_UNKNOWN)
                if gate_clear_at is None and self.sensor_manager.check_sensor(self.SENSOR_GATE):
                    raise MmuError("The box's %s sensor still sees filament after pushing %.0fmm through the nozzle: "
                                   "the spool may still be attached, or the path is jammed.\\n"
                                   "Check the path by hand and clear it, then MMU_RECOVER LOADED=0" % (self.SENSOR_GATE, total))
                raise MmuError("""))

# 3) bootup: keep the persisted gate while the toolhead holds its remains
EDITS_V3.append((
"""            gate_selected = self._validate_gate_selected()
            if gate_selected is not None and gate_selected != self.gate_selected:
""",
"""            gate_selected = self._validate_gate_selected()
            if gate_selected is not None and gate_selected != self.gate_selected and self._runout_remains_keep_gate(gate_selected): @MARK3@
                gate_selected = None
            if gate_selected is not None and gate_selected != self.gate_selected:
"""))

# 4) the bootup check, next to the print-end method
EDITS_V3.append((
"""    cmd_MMU_LOG_help = "Logs messages in MMU log"
""",
"""    # Bootup: the sensors point to another gate (the only one with pre-gate + mmu_gate triggered), but the @MARK3@
    # toolhead still holds filament from the persisted gate, whose spool ran out. Switching would call the
    # other gate loaded and lose track of the rest in the path, so keep the persisted gate: the next
    # unload/toolchange pushes the rest out through the nozzle.
    def _runout_remains_keep_gate(self, detected_gate):
        gate = self.gate_selected
        if (self.can_use_runout_remaining() and 0 <= gate < self.num_gates
                and self.filament_pos != self.FILAMENT_POS_UNLOADED
                and self.sensor_manager.check_sensor(self.SENSOR_EXTRUDER_ENTRY)
                and self.sensor_manager.check_gate_sensor(self.SENSOR_PRE_GATE_PREFIX, gate) is False):
            self.log_warning("Bootup: the filament in the toolhead is the rest of gate %d (its spool ran out), not gate %d. "
                             "Keeping gate %d: the next unload or toolchange pushes it out through the nozzle" % (gate, detected_gate, gate))
            return True
        return False

    cmd_MMU_LOG_help = "Logs messages in MMU log"
"""))

# 5) print cancelled: same clean-up as print complete, before the cancel macro (heater still on, axes homed)
EDITS_V3.append((
"""            self._save_toolhead_position_and_park("cancel")
            self.wrap_gcode_command("__CANCEL_PRINT", exception=None)
""",
"""            self._save_toolhead_position_and_park("cancel")
            self._runout_remains_print_end() @MARK3@
            self.wrap_gcode_command("__CANCEL_PRINT", exception=None)
"""))

def _apply(src, edits, mark):
    for i, (old, new) in enumerate(edits, 1):
        new = new.replace("@MARK2@", mark).replace("@MARK3@", mark).replace("@MARK@", MARK)
        n = src.count(old)
        if n != 1:
            sys.exit("Edit %d: anchor found %d times (expected 1). Nothing written." % (i, n))
        src = src.replace(old, new)
    return src

def _revert(src, edits, mark):
    for i, (old, new) in enumerate(edits, 1):
        new = new.replace("@MARK2@", mark).replace("@MARK3@", mark).replace("@MARK@", MARK)
        n = src.count(new)
        if n != 1:
            sys.exit("Revert edit %d: patched code found %d times (expected 1). Nothing written. "
                     "Use --restore-backup" % (i, n))
        src = src.replace(new, old)
    return src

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
        # Newest first: v3 edits sit inside code written by v1/v2
        if MARK3 in src:
            src = _revert(src, EDITS_V3, MARK3)
        if MARK2 in src:
            src = _revert(src, EDITS_V2, MARK2)
        src = _revert(src, EDITS, MARK)
        if MARK in src:
            sys.exit("Revert left patch markers behind. Nothing written.")
        compile(src, path, "exec")
        with open(path, "w") as f:
            f.write(src)
        print("Reverted %s" % path)
        return
    if MARK3 in src:
        print("Already patched (%s)" % path) # not an error: install/reapply run this again
        return
    if "VERSION = 3.42" not in src:
        sys.exit("Not Happy Hare 3.4.2 - refusing to patch")
    upgraded = MARK in src
    added = []
    if not upgraded:
        src = _apply(src, EDITS, MARK)
        added.append("v1")
    if MARK2 not in src:
        src = _apply(src, EDITS_V2, MARK2)
        added.append("v2 print-end")
    src = _apply(src, EDITS_V3, MARK3)
    added.append("v3 recovery")
    compile(src, path, "exec")
    if not os.path.exists(backup):
        shutil.copy2(path, backup) # unpatched original, used by --restore-backup
    if upgraded:
        # A printer already patched: keep its current file too, before this upgrade
        shutil.copy2(path, path + ".pre_runoutremain_v3.bak")
    with open(path, "w") as f:
        f.write(src)
    print("%s %s: %s. Backup: %s%s" % ("Upgraded" if upgraded else "Patched", path, ", ".join(added), backup,
          " and %s.pre_runoutremain_v3.bak" % path if upgraded else ""))

if __name__ == "__main__":
    main()
