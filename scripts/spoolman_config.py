#!/usr/bin/env python3
# Ultima-Q2: Spoolman setup on the printer (docs/2-instalador/06-spoolman.md)
#   spoolman_config.py URL       -> [spoolman] server: URL + sync_rate: 5 in moonraker.conf
#                                   and spoolman_support: push in mmu/base/mmu_parameters.cfg
#   spoolman_config.py --remove  -> removes the [spoolman] section from moonraker.conf
#                                   and sets spoolman_support: off (for printers without Spoolman)
# Idempotent; backups (*.pre_spoolman.bak) before the first change of each file.
import os, re, shutil, sys
H = os.path.expanduser("~")
CFG = os.path.join(H, "printer_data/config")
MOONRAKER = os.path.join(CFG, "moonraker.conf")
PARAMS = os.path.join(CFG, "mmu/base/mmu_parameters.cfg")
BAK = ".pre_spoolman.bak"

def die(msg): sys.exit("ERRO: " + msg)

def backup(p):
    if not os.path.exists(p + BAK):
        shutil.copy2(p, p + BAK)

SECTION = r"^\[spoolman\][ \t]*\n((?:(?!^\[).*\n?)*)"

if sys.argv[1:] == ["--remove"]:
    for p in (MOONRAKER, PARAMS):
        if not os.path.isfile(p): die("nao encontrei %s" % p)
    txt = open(MOONRAKER).read()
    m = re.search(SECTION, txt, re.M)
    if m:
        backup(MOONRAKER)
        txt = (txt[:m.start()].rstrip("\n") + "\n" + txt[m.end():].lstrip("\n")).rstrip("\n") + "\n"
        open(MOONRAKER, "w").write(txt)
        print("moonraker.conf: secao [spoolman] removida")
    else:
        print("moonraker.conf: sem secao [spoolman]")
    txt = open(PARAMS).read()
    m = re.search(r"^(spoolman_support\s*:\s*)(\w+)", txt, re.M)
    if not m: die("mmu_parameters.cfg sem spoolman_support")
    if m.group(2) == "off":
        print("mmu_parameters.cfg: spoolman_support ja e off")
    else:
        backup(PARAMS)
        open(PARAMS, "w").write(txt[:m.start(2)] + "off" + txt[m.end(2):])
        print("mmu_parameters.cfg: spoolman_support %s -> off" % m.group(2))
    print("\nReinicie o Moonraker e depois o Klipper:  sudo systemctl restart moonraker && sudo systemctl restart klipper")
    sys.exit(0)

if len(sys.argv) != 2 or not re.match(r"^https?://[^\s/]+(:\d+)?/?$", sys.argv[1]):
    die("uso: spoolman_config.py http://<IP_DO_SPOOLMAN>:7912  |  spoolman_config.py --remove")
url = sys.argv[1].rstrip("/")
for p in (MOONRAKER, PARAMS):
    if not os.path.isfile(p): die("nao encontrei %s" % p)

# moonraker.conf
txt = open(MOONRAKER).read()
m = re.search(SECTION, txt, re.M)
if m:
    body = m.group(1)
    s = re.search(r"^(server\s*[:=]\s*)(\S+)", body, re.M)
    if s and s.group(2).rstrip("/") == url:
        print("moonraker.conf: [spoolman] ja aponta para %s" % url)
    else:
        if s:
            body2 = body[:s.start(2)] + url + body[s.end(2):]
        else:
            body2 = "server: %s\n" % url + body
        backup(MOONRAKER)
        txt = txt[:m.start(1)] + body2 + txt[m.end(1):]
        open(MOONRAKER, "w").write(txt)
        print("moonraker.conf: [spoolman] server -> %s" % url)
else:
    backup(MOONRAKER)
    txt = txt.rstrip("\n") + "\n\n[spoolman]\nserver: %s\nsync_rate: 5\n" % url
    open(MOONRAKER, "w").write(txt)
    print("moonraker.conf: secao [spoolman] adicionada (%s)" % url)

# mmu_parameters.cfg
txt = open(PARAMS).read()
m = re.search(r"^(spoolman_support\s*:\s*)(\w+)", txt, re.M)
if not m: die("mmu_parameters.cfg sem spoolman_support")
if m.group(2) == "push":
    print("mmu_parameters.cfg: spoolman_support ja e push")
else:
    backup(PARAMS)
    txt = txt[:m.start(2)] + "push" + txt[m.end(2):]
    open(PARAMS, "w").write(txt)
    print("mmu_parameters.cfg: spoolman_support %s -> push" % m.group(2))

print("\nReinicie o Moonraker e depois o Klipper:  sudo systemctl restart moonraker && sudo systemctl restart klipper")
print("No servidor do Spoolman, libere o CORS para o IP da impressora (docs/2-instalador/06-spoolman.md).")
