#!/usr/bin/env python3
"""
Logic test for patch D v3 (remaining-filament recovery), run against a patched mmu.py:
    python3 tests/test_runout_recovery.py path/to/patched/mmu.py
Pulls the patch D methods out of the real file and runs them on a simulated filament path
(no Klipper needed). Exit code 0 = all cases pass.
"""
import ast, sys, textwrap

SRC = open(sys.argv[1] if len(sys.argv) > 1 else "mmu.py").read()
METHODS = ["can_use_runout_remaining", "is_printing_runout_remains", "_purge_runout_remains",
           "_runout_remains_keep_gate"]

class MmuError(Exception):
    pass

def load_methods():
    tree = ast.parse(SRC)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Mmu")
    ns = {"MmuError": MmuError}
    found = []
    for node in cls.body:
        if isinstance(node, ast.FunctionDef) and node.name in METHODS:
            code = textwrap.dedent(ast.get_source_segment(SRC, node))
            exec(code, ns)
            found.append(node.name)
    missing = set(METHODS) - set(found)
    if missing:
        sys.exit("Missing methods in %s: %s" % (sys.argv[1], ", ".join(sorted(missing))))
    return ns

NS = load_methods()

class Ctx:
    def __enter__(self): return self
    def __exit__(self, *a): return False

class Sensors:
    def __init__(self, sim): self.sim = sim
    def check_sensor(self, name):
        return self.sim.sensor(name)
    def check_gate_sensor(self, prefix, gate):
        return self.sim.pre_gate[gate]
    def has_sensor(self, name):
        return True

class Calib:
    def get_bowden_length(self): return 744.

class Sim:
    """Filament tail `to_hub` mm before the shared mmu_gate sensor, then `hub_to_ext` mm to the extruder sensor.
    `slip` = fraction of each commanded move that really moves the filament."""
    SENSOR_EXTRUDER_ENTRY = "extruder"
    SENSOR_GATE = "mmu_gate"
    SENSOR_PRE_GATE_PREFIX = "mmu_pre_gate"
    FILAMENT_POS_UNLOADED = 0
    FILAMENT_POS_UNKNOWN = -1
    FILAMENT_POS_EXTRUDER_ENTRY = 7
    FILAMENT_POS_LOADED = 10
    ACTION_PURGING = 1

    def __init__(self, to_hub=200., hub_to_ext=744., attached=False, slip=1.0, dead=False,
                 gate=3, pos=10, pre_gate=None, ext_jam=False):
        self.to_hub, self.hub_to_ext, self.attached, self.slip, self.dead = to_hub, hub_to_ext, attached, slip, dead
        self.ext_jam = ext_jam
        self.moved = 0.
        self.commanded = 0.
        self.gate_selected = gate
        self.num_gates = 4
        self.filament_pos = pos
        self.pre_gate = pre_gate if pre_gate is not None else [False, True, False, False]
        self.runout_use_remaining = 1
        self.runout_remains_speed = 3.
        self.runout_remains_chunk = 100.
        self.runout_remains_stage_max = 1000.
        self.runout_remains_wipe_macro = None
        self.runout_remains_park_macro = "_PARK"
        self.bowden_homing_max = 2000.
        self.gate_homing_max = 1500.
        self.toolhead_extruder_to_nozzle = 87.
        self.toolhead_entry_to_extruder = 6.
        self.sensor_manager = Sensors(self)
        self.calibration_manager = Calib()
        self.printer = self
        self.warnings = []
        for m in METHODS:
            setattr(self, m, NS[m].__get__(self))

    # sensors from the simulated tail position
    def sensor(self, name):
        if name == self.SENSOR_GATE:
            return self.attached or self.moved < self.to_hub
        if name == self.SENSOR_EXTRUDER_ENTRY:
            return self.attached or self.ext_jam or self.moved < self.to_hub + self.hub_to_ext
        return None

    def trace_filament_move(self, trace, dist, speed=None, motor=None, homing_move=0, endstop_name=None, wait=False):
        self.commanded += dist
        if self.dead:
            return 0., False, 0., 0.
        if homing_move == -1:
            left = (self.to_hub + self.hub_to_ext) - self.moved
            if not self.attached and not self.ext_jam and 0 <= left <= dist * self.slip:
                self.moved += left
                return left / self.slip, True, 0., 0.
        self.moved += dist * self.slip
        return dist, False, 0., 0.

    # stubs
    def has_encoder(self): return False
    def is_in_print(self): return False
    def lookup_object(self, name, default=None): return object()
    def wrap_gcode_command(self, cmd): pass
    def wrap_action(self, a): return Ctx()
    def _ensure_safe_extruder_temperature(self, wait=False): pass
    def _set_filament_pos_state(self, state): self.filament_pos = state
    def log_info(self, msg): pass
    def log_warning(self, msg): self.warnings.append(msg)
    def _runout_remains_wipe(self): pass


FAILS = []
def case(name, ok, detail=""):
    print("%-4s %s %s" % ("ok" if ok else "FAIL", name, detail))
    if not ok:
        FAILS.append(name)

def purge(**kw):
    s = Sim(**kw)
    try:
        s._purge_runout_remains()
        return s, None
    except MmuError as e:
        return s, str(e)

# 1 normal remains: box clears at 200, toolhead at 944 -> pushed out
s, err = purge()
case("normal remains pushed out", err is None and s.filament_pos == 0, "commanded %.0f" % s.commanded)

# 2 spool still attached (pre-gate read empty by mistake): stops at 1 m with the box message
s, err = purge(attached=True)
case("spool attached stops at 1 m", err is not None and "mmu_gate" in err and s.commanded <= 1000.5 and s.filament_pos == -1,
     "commanded %.0f" % s.commanded)

# 3 box clears only after 1.3 m (14/12/2026, extruder slipping): stops at 1 m and asks for help
s, err = purge(to_hub=1300.)
case("box not clear after 1 m stops", err is not None and "mmu_gate" in err and s.commanded <= 1000.5, "commanded %.0f" % s.commanded)

# 4 box already clear, toolhead never clears (jam after the box): stops 1 m later with the extruder message
s, err = purge(to_hub=0., ext_jam=True)
case("jam after box stops at 1 m", err is not None and "extruder entry" in err and s.commanded <= 1000.5, "commanded %.0f" % s.commanded)

# 5 box clears at 900, toolhead needs 744 more: allowed (second stage counts from where the box cleared)
s, err = purge(to_hub=900.)
case("second stage counted from box clear", err is None, "commanded %.0f" % s.commanded)

# 6 moves do nothing (actual = 0): loop ends, error, no endless loop
s, err = purge(dead=True)
case("dead moves end the loop", err is not None, "commanded %.0f" % s.commanded)

# 7 20%% slip on a normal remains (944 mm real = 1180 commanded): box clears at 250 commanded, fine
s, err = purge(slip=0.8)
case("20% slip still completes", err is None, "commanded %.0f" % s.commanded)

# keep gate at bootup
def keep(**kw):
    s = Sim(**kw)
    return s._runout_remains_keep_gate(1), s
r, s = keep(pos=10)
case("bootup keeps gate 3 (remains, LOADED)", r is True and s.warnings)
r, s = keep(pos=-1)
case("bootup keeps gate 3 (remains, UNKNOWN)", r is True)
r, s = keep(pos=0)
case("bootup: UNLOADED -> allow switch", r is False)
r, s = keep(pre_gate=[False, True, False, True])
case("bootup: gate 3 spool present -> allow switch", r is False)
r, s = keep(to_hub=0., hub_to_ext=0.)
case("bootup: toolhead empty -> allow switch", r is False)

print("\n%d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
