#!/usr/bin/env python3
# Ultima-Q2 patch F (docs/2-instalador/08-temperatura-orca.md): Happy Hare heats with the last OrcaSlicer
# temperature of the gate, else default_extruder_temp; Spoolman's temperature is never used.
#   install:  patches ~/Happy-Hare/extras/mmu/mmu.py and sets default_extruder_temp in mmu_parameters.cfg
#   --revert: undoes only this patch's code and puts default_extruder_temp back (other patches stay)
# Idempotent. Backups made before the first change.
import os, re, shutil, subprocess, sys
H = os.path.expanduser("~")
D = os.path.dirname(os.path.abspath(__file__))
PARAMS = os.path.join(H, "printer_data/config/mmu/base/mmu_parameters.cfg")
BAK = ".pre_orcatemp.bak"
FALLBACK = 215   # used when the gate has no Orca temperature yet

def die(msg): sys.exit("ERRO: " + msg + "\nNada mais foi alterado depois deste ponto.")

if not os.path.isfile(PARAMS): die("nao encontrei %s" % PARAMS)
patch = [sys.executable, os.path.join(D, "hh_orca_temp.py")]

if "--revert" in sys.argv:
    r = subprocess.run(patch + ["--revert"], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    if r.returncode != 0:
        die("revert do patch do Happy Hare falhou")
    # Put back only default_extruder_temp (the value before this patch, else Happy Hare's 200),
    # never the whole file: other patches may have changed it since.
    before = 200
    if os.path.exists(PARAMS + BAK):
        m = re.search(r"^default_extruder_temp\s*:\s*(\d+)", open(PARAMS + BAK).read(), re.M)
        if m: before = int(m.group(1))
    txt = open(PARAMS).read()
    m = re.search(r"^default_extruder_temp\s*:\s*(\d+)", txt, re.M)
    if m and int(m.group(1)) != before:
        txt = txt[:m.start(1)] + str(before) + txt[m.end(1):]
        open(PARAMS, "w").write(txt)
        print("default_extruder_temp: %s -> %d" % (m.group(1), before))
    print("\nOK. Reinicie o Klipper:  sudo systemctl restart klipper")
    sys.exit(0)

# 1) Python patch
r = subprocess.run(patch, capture_output=True, text=True)
print(r.stdout.strip() or r.stderr.strip())
if r.returncode != 0 and "Already patched" not in (r.stdout + r.stderr):
    die("patch do Happy Hare falhou")

# 2) default_extruder_temp
txt = open(PARAMS).read()
m = re.search(r"^default_extruder_temp\s*:\s*(\d+)", txt, re.M)
if not m: die("nao achei 'default_extruder_temp' em %s" % PARAMS)
if int(m.group(1)) == FALLBACK:
    print("default_extruder_temp ja e %d" % FALLBACK)
else:
    if not os.path.exists(PARAMS + BAK):
        shutil.copy2(PARAMS, PARAMS + BAK)
    txt = txt[:m.start(1)] + str(FALLBACK) + txt[m.end(1):]
    open(PARAMS, "w").write(txt)
    print("default_extruder_temp: %s -> %d (backup %s)" % (m.group(1), FALLBACK, os.path.basename(PARAMS) + BAK))

print("\nOK. Reinicie o Klipper:  sudo systemctl restart klipper")
