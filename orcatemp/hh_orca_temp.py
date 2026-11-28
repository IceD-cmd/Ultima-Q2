#!/usr/bin/env python3
"""
hh_orca_temp.py - Ultima-Q2 patch F for the BunnyBox fork of Happy Hare 3.4.2 on a QIDI Q2.

Technical temperatures come from the slicer only. When Happy Hare heats the nozzle by
itself (a load/unload/eject with a cold nozzle, or the initial tool before the slicer
set a temperature), it used max(Spoolman temperature, default_extruder_temp) for the gate.
With this patch it uses:

  * the temperature OrcaSlicer sent for the tool mapped to that gate in the last print
    that used it (MMU_SLICER_TOOL_MAP TOOL=n TEMP=...), kept in saved_variables
    (mmu_ultima_orca_gate_temp) so it survives the end of the print and Klipper restarts;
  * else default_extruder_temp from mmu_parameters.cfg.

The Spoolman temperature is still stored and shown, but never used to heat.
While printing, Happy Hare keeps using the slicer's current temperature, as before.

Usage on the printer:  python3 hh_orca_temp.py [--revert | --restore-backup] [path/to/mmu.py]

Modifies Happy Hare (github.com/moggieuk/Happy-Hare, fork github.com/Wazzup77/Happy-Hare,
GPLv3); this file may be distributed under the terms of the GNU GPLv3 license.
"""
import os, shutil, sys, warnings
warnings.simplefilter("ignore", SyntaxWarning)  # pre-existing escape warnings in Happy Hare

MARK = "# >>> ultima orca_gate_temp (patch F)"
DEFAULT = os.path.expanduser("~/Happy-Hare/extras/mmu/mmu.py")
BACKUP_SUFFIX = ".pre_orcatemp.bak"

EDITS = []

# 1) remember the slicer temperature per gate (after automap, so ttg_map is final)
EDITS.append((
"""            if color:
                self._update_slicer_color_rgb()
""",
"""            if used and temp > 0 and 0 <= self.ttg_map[tool] < self.num_gates: @MARK@
                self._set_orca_gate_temp(self.ttg_map[tool], temp)
            if color:
                self._update_slicer_color_rgb()
"""))

# 2) helpers
EDITS.append((
"""    def _ensure_safe_extruder_temperature(self, source="auto", wait=False):
""",
"""    VARS_ULTIMA_ORCA_GATE_TEMP = "mmu_ultima_orca_gate_temp" @MARK@

    def _get_orca_gate_temp(self, gate): @MARK@
        # Last slicer temperature for this gate, else default_extruder_temp (never Spoolman's)
        temps = self.save_variables.allVariables.get(self.VARS_ULTIMA_ORCA_GATE_TEMP, None)
        if gate is not None and 0 <= gate and isinstance(temps, list) and gate < len(temps):
            try:
                t = int(temps[gate])
            except (TypeError, ValueError):
                t = 0
            if t > 0:
                return t
        return self.default_extruder_temp

    def _set_orca_gate_temp(self, gate, temp): @MARK@
        temps = self.save_variables.allVariables.get(self.VARS_ULTIMA_ORCA_GATE_TEMP, None)
        temps = list(temps) if isinstance(temps, list) and len(temps) == self.num_gates else [0] * self.num_gates
        if temps[gate] != temp:
            temps[gate] = temp
            self.save_variable(self.VARS_ULTIMA_ORCA_GATE_TEMP, temps, write=True)
            self.log_debug("Slicer temperature for gate %d recorded: %d%sC" % (gate, temp, UI_DEGREE))

    def _ensure_safe_extruder_temperature(self, source="auto", wait=False):
"""))

# 3) use it instead of the gate map (Spoolman) temperature
EDITS.append((
"""        gate_temp = self.gate_temperature[self.gate_selected] if self.gate_selected >= 0 and self.gate_temperature[self.gate_selected] > 0 else self.default_extruder_temp
""",
"""        gate_temp = self._get_orca_gate_temp(self.gate_selected) @MARK@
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
