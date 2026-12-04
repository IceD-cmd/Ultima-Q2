#!/usr/bin/env python3
# Ultima-Q2 modulo 'nivelar': assistente de nivelamento da mesa (docs/2-instalador/13-nivelar.md).
#   install: copia ultima_nivelar.cfg para printer_data/config e poe o include no printer.cfg
#            (depois do gcode_macro.cfg, antes do bloco SAVE_CONFIG)
#   --revert: tira o include e apaga a copia
# Idempotente. Backup do printer.cfg (*.pre_nivelar.bak) uma vez, antes da primeira mudanca.
import os, re, shutil, sys
H = os.path.expanduser("~")
D = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(H, "printer_data/config")
PRINTER = os.path.join(CFG, "printer.cfg")
DEST = os.path.join(CFG, "ultima_nivelar.cfg")
INCLUDE = "[include ultima_nivelar.cfg]"
BAK = ".pre_nivelar.bak"

def die(msg): sys.exit("ERRO: " + msg + "\nNada mais foi alterado depois deste ponto.")
def read(p): return open(p, newline="").read()
def write(p, s): open(p, "w", newline="").write(s)
def backup(p):
    if not os.path.exists(p + BAK):
        shutil.copy2(p, p + BAK)
        print("  backup:", os.path.basename(p) + BAK)

if not os.path.isfile(PRINTER): die("nao encontrei %s" % PRINTER)
txt = read(PRINTER)

if "--revert" in sys.argv:
    if INCLUDE in txt:
        backup(PRINTER)
        write(PRINTER, re.sub(r"^" + re.escape(INCLUDE) + r"\n\n?", "", txt, flags=re.M))
        print("Include removido do printer.cfg")
    if os.path.exists(DEST):
        os.remove(DEST)
        print("Removido", DEST)
    print("\nOK. Reinicie o Klipper:  FIRMWARE_RESTART")
    sys.exit(0)

# o assistente mede com [screws_tilt_adjust] (o AIO poe) e desenha o dialogo com [respond]
main = re.split(r"^#\*# <-+ SAVE_CONFIG -+>", txt, maxsplit=1, flags=re.M)[0]
if not re.search(r"^\[screws_tilt_adjust\]", main, re.M):
    die("printer.cfg sem [screws_tilt_adjust]; o assistente precisa dele (o printer.cfg do AIO do superuser tem)")
if not re.search(r"^\[respond\]", main, re.M):
    die("printer.cfg sem [respond]; sem ele o Klipper nao mostra o dialogo")

shutil.copy2(os.path.join(D, "ultima_nivelar.cfg"), DEST)
print("Copiado", DEST)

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

print("\nOK. Reinicie o Klipper:  FIRMWARE_RESTART")
print("Depois, no console do Fluidd ou do Mainsail:  ULTIMA_NIVELAR")
