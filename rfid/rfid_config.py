#!/usr/bin/env python3
# Ultima-Q2 RFID helper (docs/2-instalador/11-rfid.md)
#   rfid_config.py spoolman-url        prints the Spoolman URL found in moonraker.conf ([spoolman] server)
#   rfid_config.py set-spoolman [URL]  fills spoolman_url in bb_rfid.cfg (URL, else the one in moonraker.conf);
#                                      only replaces the <IP_DO_SPOOLMAN> placeholder unless --force
#   rfid_config.py revert BACKUP_DIR   removes [include bb_rfid.cfg] from printer.cfg and MOVES the module
#                                      files to BACKUP_DIR (nothing is deleted)
import os, re, shutil, sys
H = os.path.expanduser("~")
CFG = os.path.join(H, "printer_data/config")
KL = os.path.join(H, "klipper/klippy/extras")
PRINTER = os.path.join(CFG, "printer.cfg")
RFIDCFG = os.path.join(CFG, "bb_rfid.cfg")
MOONRAKER = os.path.join(CFG, "moonraker.conf")
INCLUDE = "[include bb_rfid.cfg]"
PLACEHOLDER = "http://<IP_DO_SPOOLMAN>:7912"

def die(msg): sys.exit("ERRO: " + msg)

def moonraker_spoolman():
    if not os.path.isfile(MOONRAKER):
        return None
    section = None
    for line in open(MOONRAKER):
        m = re.match(r"^\s*\[([^\]]+)\]", line)
        if m:
            section = m.group(1).strip().lower()
            continue
        if section == "spoolman":
            m = re.match(r"^\s*server\s*[:=]\s*(\S+)", line)
            if m:
                return m.group(1).rstrip("/")
    return None

def set_spoolman(url, force):
    if not os.path.isfile(RFIDCFG): die("nao encontrei %s" % RFIDCFG)
    url = url or moonraker_spoolman()
    if not url: die("sem URL: passe uma, ou configure [spoolman] server no moonraker.conf")
    if not re.match(r"^https?://\S+$", url): die("URL invalida: %s" % url)
    txt = open(RFIDCFG).read()
    pat = r"^(spoolman_url\s*:\s*)(\S+)"
    cur = re.findall(pat, txt, re.M)
    if not cur: die("bb_rfid.cfg sem spoolman_url")
    if not force and all(v != PLACEHOLDER for _, v in cur):
        print("spoolman_url ja configurado (%s); nada alterado (use --force para trocar)" % ", ".join(sorted(set(v for _, v in cur))))
        return
    new = re.sub(pat, lambda m: m.group(1) + (url if force or m.group(2) == PLACEHOLDER else m.group(2)), txt, flags=re.M)
    if new == txt:
        print("spoolman_url ja e %s" % url)
        return
    shutil.copy2(RFIDCFG, RFIDCFG + ".pre_spoolmanurl.bak")
    open(RFIDCFG, "w").write(new)
    print("spoolman_url -> %s (backup bb_rfid.cfg.pre_spoolmanurl.bak)" % url)

def revert(dest):
    os.makedirs(dest, exist_ok=True)
    if os.path.isfile(PRINTER):
        txt = open(PRINTER).read()
        new = re.sub(r"^" + re.escape(INCLUDE) + r"[ \t]*\n", "", txt, flags=re.M)
        if new != txt:
            shutil.copy2(PRINTER, PRINTER + ".pre_rfidrevert.bak")
            open(PRINTER, "w").write(new)
            print("Include removido do printer.cfg (backup printer.cfg.pre_rfidrevert.bak)")
    for f in ("bb_rfid.py", "bb_rfid_formats.py"):
        p = os.path.join(KL, f)
        if os.path.exists(p):
            shutil.move(p, os.path.join(dest, f))
            print("Movido %s -> %s" % (p, dest))
    print("bb_rfid.cfg e o catalogo ficam em printer_data/config, sem efeito sem o include.")

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: die("uso: rfid_config.py spoolman-url | set-spoolman [URL] [--force] | revert BACKUP_DIR")
    cmd, rest = a[0], [x for x in a[1:] if not x.startswith("--")]
    if cmd == "spoolman-url":
        u = moonraker_spoolman()
        if u: print(u)
        sys.exit(0 if u else 1)
    elif cmd == "set-spoolman":
        set_spoolman(rest[0] if rest else None, "--force" in a)
    elif cmd == "revert":
        if not rest: die("revert precisa do diretorio de backup")
        revert(rest[0])
    else:
        die("comando desconhecido: %s" % cmd)
