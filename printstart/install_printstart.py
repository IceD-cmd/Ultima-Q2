#!/usr/bin/env python3
# Ultima-Q2 patch E: print start (docs/11-print-start.md).
#   install: copies ultima_print_start.cfg, adds its include to printer.cfg (after
#            gcode_macro.cfg, before SAVE_CONFIG) and fixes two lines in gcode_macro.cfg
#   --revert: removes the include and the copied cfg (the two bug fixes stay)
# Idempotent. Backups (*.pre_printstart.bak) are made once, before the first change.
import os, re, shutil, sys
H = os.path.expanduser("~")
D = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(H, "printer_data/config")
PRINTER = os.path.join(CFG, "printer.cfg")
MACROS = os.path.join(CFG, "gcode_macro.cfg")
DEST = os.path.join(CFG, "ultima_print_start.cfg")
INCLUDE = "[include ultima_print_start.cfg]"
BAK = ".pre_printstart.bak"

# (description, regex of the wrong line, replacement, regex that means "already fixed")
FIXES = [
    ("_IDLE_SHUTDOWN: exaustor da camara com M106 (estava M206)",
     r"^(\s*)M206 P3 S0\b", r"\1M106 P3 S0", r"^\s*M106 P3 S0\s+# Chamber circulation fan off"),
    ("PRINT_START: mensagem 'Printer ready' no fim, nao no inicio",
     r'^(\s*)\{action_respond_info\("PRINT_START: Printer ready for printing"\)\}',
     r'\1RESPOND TYPE=echo MSG="PRINT_START: Printer ready for printing"',
     r'^\s*RESPOND TYPE=echo MSG="PRINT_START: Printer ready for printing"'),
]

def die(msg): sys.exit("ERRO: " + msg + "\nNada mais foi alterado depois deste ponto.")
def read(p): return open(p, newline="").read()
def write(p, s): open(p, "w", newline="").write(s)
def backup(p):
    if not os.path.exists(p + BAK):
        shutil.copy2(p, p + BAK)
        print("  backup:", os.path.basename(p) + BAK)

for p in (PRINTER, MACROS):
    if not os.path.isfile(p): die("nao encontrei %s" % p)

txt = read(PRINTER)
if "--revert" in sys.argv:
    if INCLUDE in txt:
        backup(PRINTER)
        write(PRINTER, re.sub(r"^" + re.escape(INCLUDE) + r"\n\n?", "", txt, flags=re.M))
        print("Include removido do printer.cfg")
    if os.path.exists(DEST):
        os.remove(DEST)
        print("Removido", DEST)
    print("\nOK (as duas correcoes do gcode_macro.cfg ficam). Reinicie o Klipper:  sudo systemctl restart klipper")
    sys.exit(0)

macros = read(MACROS)
if not re.search(r"^\[gcode_macro G29\]", macros, re.M):
    die("gcode_macro.cfg nao tem [gcode_macro G29]; este patch foi feito para o gcode_macro.cfg do AIO (BunnyBox)")
if not re.search(r"^\[include \.?/?KAMP/KAMP_settings\.cfg\]", txt, re.M):
    print("AVISO: printer.cfg sem o include do KAMP; o modo adaptive vai sondar a mesa inteira")

# 1) gcode_macro.cfg fixes
new = macros
for desc, bad, good, done in FIXES:
    n = len(re.findall(bad, new, re.M))
    if n == 1:
        new = re.sub(bad, good, new, flags=re.M)
        print("Corrigido:", desc)
    elif n == 0 and re.search(done, new, re.M):
        print("Ja corrigido:", desc)
    else:
        die("%s: esperava 1 ocorrencia, achei %d" % (desc, n))
if new != macros:
    backup(MACROS)
    write(MACROS, new)

# 2) cfg
shutil.copy2(os.path.join(D, "ultima_print_start.cfg"), DEST)
print("Copiado", DEST)

# 3) include (must come after gcode_macro.cfg so the G29 here wins)
if INCLUDE in txt:
    print("printer.cfg ja tem o include")
else:
    m = re.search(r"^#\*# <-+ SAVE_CONFIG -+>", txt, re.M)
    pos = m.start() if m else len(txt)
    g = re.search(r"^\[include gcode_macro\.cfg\]", txt, re.M)
    if not g or g.start() > pos:
        die("nao achei [include gcode_macro.cfg] antes do bloco SAVE_CONFIG no printer.cfg")
    backup(PRINTER)
    if m:
        txt = txt[:pos] + INCLUDE + "\n\n" + txt[pos:]
    else:
        txt = txt.rstrip("\n") + "\n\n" + INCLUDE + "\n"
    write(PRINTER, txt)
    print("Include adicionado ao printer.cfg")

print("\nOK. Reinicie o Klipper:  sudo systemctl restart klipper")
print("Depois, no console:  ULTIMA_PRINT_OPTS")
