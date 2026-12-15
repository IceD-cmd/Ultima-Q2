#!/usr/bin/env python3
# Installs runout_use_remaining on the Q2 (BunnyBox / Happy Hare 3.4.2). Backups for every file touched.
# --revert: removes the parameters, the include and the patch's own code (other patches stay).
import os, re, shutil, subprocess, sys
H = os.path.expanduser("~")
D = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(H, "printer_data/config")
PRINTER = os.path.join(CFG, "printer.cfg")
PARAMS = os.path.join(CFG, "mmu/base/mmu_parameters.cfg")
ADDON_DIR = os.path.join(CFG, "mmu/addons")
INCLUDE = "[include mmu/addons/runout_remains.cfg]"
PARAM_LINES = ("runout_use_remaining: 1\t\t# runout_remains patch: print the filament left in the path after a spool runout\n"
               "runout_remains_speed: 3\t\t# mm/s through the nozzle when pushing the remains out\n"
               "runout_remains_chunk: 100\t\t# mm pushed between two wipes over the chute\n")
STAGE_LINE = "runout_remains_stage_max: 1000\t# mm pushed waiting for each sensor (box, then toolhead) to clear before asking for help\n"

def die(msg): sys.exit("ERRO: " + msg + "\nNada mais foi alterado depois deste ponto.")

for p in (PRINTER, PARAMS):
    if not os.path.isfile(p): die("nao encontrei %s" % p)

if "--revert" in sys.argv:
    # Undo in reverse order: parameters, include, then the Python patch (only its own edits)
    txt = open(PARAMS).read()
    new = re.sub(r"^runout_(use_remaining|remains_speed|remains_chunk|remains_stage_max)\s*:.*\n", "", txt, flags=re.M)
    if new != txt:
        shutil.copy2(PARAMS, PARAMS + ".pre_runoutrevert.bak")
        open(PARAMS, "w").write(new)
        print("Parametros runout_* removidos do mmu_parameters.cfg (backup .pre_runoutrevert.bak)")
    txt = open(PRINTER).read()
    new = re.sub(r"^" + re.escape(INCLUDE) + r"\n\n?", "", txt, flags=re.M)
    if new != txt:
        shutil.copy2(PRINTER, PRINTER + ".pre_runoutrevert.bak")
        open(PRINTER, "w").write(new)
        print("Include removido do printer.cfg (backup .pre_runoutrevert.bak)")
    r = subprocess.run([sys.executable, os.path.join(D, "hh_runout_remaining.py"), "--revert"], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    if r.returncode != 0:
        die("revert do patch do Happy Hare falhou (config ja revertida; veja a mensagem acima)")
    print("\nOK. Agora reinicie o Klipper:  sudo systemctl restart klipper")
    sys.exit(0)

# 1) Python patch
r = subprocess.run([sys.executable, os.path.join(D, "hh_runout_remaining.py")], capture_output=True, text=True)
print(r.stdout.strip() or r.stderr.strip())
if r.returncode != 0 and "Already patched" not in (r.stdout + r.stderr):
    die("patch do Happy Hare falhou")

# 2) macros
os.makedirs(ADDON_DIR, exist_ok=True)
shutil.copy2(os.path.join(D, "runout_remains.cfg"), os.path.join(ADDON_DIR, "runout_remains.cfg"))
print("Macros copiadas para", ADDON_DIR)

# 3) include in printer.cfg (before the SAVE_CONFIG block)
txt = open(PRINTER).read()
if INCLUDE in txt:
    print("printer.cfg ja tem o include")
else:
    shutil.copy2(PRINTER, PRINTER + ".pre_runoutremain.bak")
    m = re.search(r"^#\*# <-+ SAVE_CONFIG -+>", txt, re.M)
    if m:
        txt = txt[:m.start()] + INCLUDE + "\n\n" + txt[m.start():]
    else:
        txt = txt.rstrip("\n") + "\n\n" + INCLUDE + "\n"
    open(PRINTER, "w").write(txt)
    print("Include adicionado ao printer.cfg (backup .pre_runoutremain.bak)")

# 4) parameters in [mmu], right after endless_spool_eject_gate
txt = open(PARAMS).read()
if re.search(r"^runout_use_remaining\s*:", txt, re.M):
    print("mmu_parameters.cfg ja tem runout_use_remaining")
else:
    m = re.search(r"^endless_spool_eject_gate\s*:.*\n", txt, re.M)
    if not m: die("nao achei 'endless_spool_eject_gate' em %s" % PARAMS)
    shutil.copy2(PARAMS, PARAMS + ".pre_runoutremain.bak")
    txt = txt[:m.end()] + PARAM_LINES + txt[m.end():]
    open(PARAMS, "w").write(txt)
    print("Parametros adicionados ao mmu_parameters.cfg (backup .pre_runoutremain.bak)")

# 5) v3: the remaining-filament recovery limit, after runout_remains_chunk (also on printers installed before v3)
txt = open(PARAMS).read()
if re.search(r"^runout_remains_stage_max\s*:", txt, re.M):
    print("mmu_parameters.cfg ja tem runout_remains_stage_max")
else:
    m = re.search(r"^runout_remains_chunk\s*:.*\n", txt, re.M)
    if not m: die("nao achei 'runout_remains_chunk' em %s" % PARAMS)
    shutil.copy2(PARAMS, PARAMS + ".pre_runoutremain_v3.bak")
    txt = txt[:m.end()] + STAGE_LINE + txt[m.end():]
    open(PARAMS, "w").write(txt)
    print("runout_remains_stage_max adicionado ao mmu_parameters.cfg (backup .pre_runoutremain_v3.bak)")

print("\nOK. Agora reinicie o Klipper:  sudo systemctl restart klipper")
