#!/usr/bin/env python3
"""
Test for patch H (FlowGuard arming with one-sided sensors), run against mmu_sync_controller.py:

    python3 tests/test_flowguard_arming.py path/to/mmu_sync_controller.py [mmu.log ...]

Pulls _FlowguardEngine out of the real file and runs it without Klipper:
  * synthetic cases (exit code 1 if one fails);
  * with mmu.log files: replays every FlowGuard session of the log (extruder movement events,
    buffer state changes, gear rotation distances) and lists the sessions that would trigger.
"""
import ast, re, sys, textwrap

def load_engine(path):
    src = open(path).read()
    tree = ast.parse(src)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "_FlowguardEngine")
    ns = {}
    exec(textwrap.dedent(ast.get_source_segment(src, cls)), ns)
    return ns["_FlowguardEngine"], "flowguard_onesided_arming (patch H)" in src

class Cfg:
    sensor_type = "TO"
    flowguard_relief_mm = 40.
    autotune_stable_x_thresh = 0.1
    log_sync = False

class Autotune:
    def __init__(self, ctrl): self.ctrl = ctrl
    def get_rec_rd(self): return self.ctrl.rd_ref

class Ctrl:
    def __init__(self, rd_ref=13.6):
        self.cfg = Cfg()
        self.rd_ref = rd_ref
        self.rd_current = rd_ref
        self.autotune = Autotune(self)
    def _extreme_polarity(self, reading):
        return int(reading)

TENSION, OPEN = -1, 0  # TO sensor readings

def run(Engine, moves):
    """moves: list of (d_ext, reading, rd_current). Returns (armed, trigger, motion at trigger)."""
    ctrl = Ctrl()
    eng = Engine(ctrl)
    total = 0.
    for d, reading, rd in moves:
        ctrl.rd_current = rd
        total += abs(d)
        st = eng.update_flowguard(d, reading)
        if st["trigger"]:
            return st["active"], st["trigger"], total
    return eng.status()["active"], "", total

def synthetic(Engine, patched):
    fails = []
    def case(name, ok, detail=""):
        print("%-4s %s %s" % ("ok" if ok else "FAIL", name, detail))
        if not ok:
            fails.append(name)

    # 14/12/2026: tension from the start for 1.8 m, gear sped up 10% (13.6 -> 12.36) trying to relieve it
    stuck = [(5.4, TENSION, 12.3636)] * 334
    armed, trig, at = run(Engine, stuck)
    if patched:
        case("tension stuck from the start triggers", trig == "tangle" and at < 600, "(%s after %.0f mm)" % (trig, at))
    else:
        case("unpatched: tension stuck from the start is never detected", trig == "" and not armed)

    # normal print: buffer toggles every ~100 mm with the two-level +-5% gear speed
    normal = []
    for i in range(40):
        lvl = TENSION if i % 2 else OPEN
        rd = 13.6 / 1.05 if lvl == TENSION else 13.6 * 1.05
        normal += [(5.0, lvl, rd)] * 20
    armed, trig, at = run(Engine, normal)
    case("normal toggling never triggers", trig == "", "(armed=%s)" % armed)

    # tension for 100 mm at the start, then normal toggling: arms, no trigger
    start = [(5.0, TENSION, 13.6 / 1.05)] * 20 + normal
    armed, trig, at = run(Engine, start)
    case("100 mm of tension at the start, then normal: no trigger", trig == "", "(armed=%s)" % armed)

    # retractions only (negative moves) while at the extreme: arming counts motion, no trigger
    retr = [(-2.0, TENSION, 13.6)] * 30
    armed, trig, at = run(Engine, retr)
    case("retractions alone do not trigger", trig == "")
    return fails

def replay(Engine, logs):
    re_move = re.compile(r"Extruder movement event, move=(-?[\d.]+)")
    re_state = re.compile(r"Sync state changed to (\w+)")
    re_rd = re.compile(r"Setting gear motor rotation distance: ([\d.]+)")
    re_ref = re.compile(r"Setting default rotation distance for gate \d+ to ([\d.]+)")
    found = []
    for log in logs:
        reading, rd, ref = OPEN, 13.6, 13.6
        ctrl = eng = None
        start = None
        motion = 0.
        for line in open(log, errors="replace"):
            t = line[:8]
            m = re_ref.search(line)
            if m: ref = float(m.group(1))
            m = re_rd.search(line)
            if m: rd = float(m.group(1))
            m = re_state.search(line)
            if m: reading = TENSION if m.group(1) == "tension" else OPEN
            if "FlowGuard monitoring activated" in line or "Enabled FlowGuard" in line:
                ctrl = Ctrl(ref); ctrl.rd_current = rd
                eng = Engine(ctrl); start = t; motion = 0.
            elif "FlowGuard monitoring deactivated" in line or "Disabled FlowGuard" in line:
                eng = None
            m = re_move.search(line)
            if m and eng is not None:
                d = float(m.group(1)); motion += abs(d)
                ctrl.rd_current = rd
                st = eng.update_flowguard(d, reading)
                if st["trigger"]:
                    found.append("%s session from %s: %s at %s after %.0f mm" % (log.split("/")[-1], start, st["trigger"], t, motion))
                    eng = None
    return found

if __name__ == "__main__":
    Engine, patched = load_engine(sys.argv[1])
    print("Engine from %s (%s)" % (sys.argv[1], "patched" if patched else "unpatched"))
    fails = synthetic(Engine, patched)
    if len(sys.argv) > 2:
        found = replay(Engine, sys.argv[2:])
        print("\nReplay of %d log(s): %d session(s) would trigger" % (len(sys.argv) - 2, len(found)))
        for f in found:
            print("  " + f)
    print("\n%d failed" % len(fails))
    sys.exit(1 if fails else 0)
