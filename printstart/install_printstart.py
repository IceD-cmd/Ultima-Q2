#!/usr/bin/env python3
# Ultima-Q2 patch E: print start (docs/2-instalador/07-print-start.md).
#   install: copies ultima_print_start.cfg, adds its include to printer.cfg (after
#            gcode_macro.cfg, before SAVE_CONFIG) and fixes two lines in gcode_macro.cfg
#            and inserts _ULTIMA_HEAT_AT_BIN in PRINT_START, before the final M109
#            and replaces PRINT_END's fixed "G1 Z{256 - 5}" by _ULTIMA_END_LOWER_BED
#   --revert: removes the include, the copied cfg and the _ULTIMA_HEAT_AT_BIN line,
#             and puts the original PRINT_END line back
#             (the two bug fixes stay)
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

# behaviour change (not a bug fix): removed again by --revert
HEAT_LINE = r"^([ \t]*)M118 Set hotend\s*$"
HEAT_CALL = "_ULTIMA_HEAT_AT_BIN"
HEAT_DONE = r"^[ \t]*" + HEAT_CALL + r"\b"
# PRINT_END: AIO line replaced; --revert puts it back
END_ORIG = "G1 Z{256 - 5} F600 # Lower bed to 5mm above the bottom"
END_LINE = r"^([ \t]*)G1 Z\{256 - 5\} F600\b.*$"
END_CALL = "_ULTIMA_END_LOWER_BED Z={printer.gcode_move.gcode_position.z}"
END_DONE = r"^([ \t]*)_ULTIMA_END_LOWER_BED\b.*$"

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
    m = read(MACROS)
    if re.search(HEAT_DONE, m, re.M):
        backup(MACROS)
        write(MACROS, re.sub(HEAT_DONE + r".*\n", "", m, flags=re.M))
        print("Removido %s do PRINT_START" % HEAT_CALL)
        m = read(MACROS)
    if re.search(END_DONE, m, re.M):
        backup(MACROS)
        m = re.sub(END_DONE, lambda mm: mm.group(1) + END_ORIG, m, flags=re.M)
        write(MACROS, m)
        print("PRINT_END: linha original do AIO restaurada (G1 Z{256 - 5})")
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
if re.search(HEAT_DONE, new, re.M):
    print("Ja inserido: %s no PRINT_START" % HEAT_CALL)
else:
    n = len(re.findall(HEAT_LINE, new, re.M))
    if n != 1:
        die("PRINT_START: esperava 1 linha 'M118 Set hotend', achei %d" % n)
    new = re.sub(HEAT_LINE, lambda mm: mm.group(1) + HEAT_CALL + "\n" + mm.group(0), new, flags=re.M)
    print("Inserido: %s no PRINT_START (aquecer no bin depois da malha)" % HEAT_CALL)
if re.search(END_DONE, new, re.M):
    print("Ja trocado: descida da mesa no PRINT_END")
else:
    n = len(re.findall(END_LINE, new, re.M))
    if n != 1:
        die("PRINT_END: esperava 1 linha 'G1 Z{256 - 5} F600', achei %d" % n)
    new = re.sub(END_LINE, lambda mm: mm.group(1) + END_CALL, new, flags=re.M)
    print("Trocado: PRINT_END desce a mesa END_DROP mm (padrao 70), nao mais ate Z251 fixo")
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
