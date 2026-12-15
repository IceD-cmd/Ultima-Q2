#!/usr/bin/env bash
# Ultima-Q2: read-only health check (run on the printer).
set -u
HH_DIR="$HOME/Happy-Hare/extras/mmu"
KL_DIR="$HOME/klipper/klippy/extras"
CFG_DIR="$HOME/printer_data/config"
API="http://127.0.0.1:7125"
curl -s -m 3 "$API/server/info" >/dev/null 2>&1 || API="http://127.0.0.1"

mark() { if [ "$1" -eq 0 ]; then echo "  [ok] $2"; else echo "  [--] $2"; fi; }

echo "Versões fixas (third_party/VERSIONS.md)"
[ "$(cat "$HOME/Happy-Hare/.ultima-commit" 2>/dev/null)" = "5bf0cc47bf8d8bb887a0b95da07e7e263c242139" ]
mark $? "Happy Hare 5bf0cc4 instalado pelo Ultima-Q2 (instalações antigas, feitas pelo AIO original, saem [--])"
grep -q '"version":"v1.1.2"' "$HOME/helixscreen/release_info.json" 2>/dev/null; mark $? "HelixScreen v1.1.2 (o app pode ter se atualizado sozinho)"
grep -q '"version":"v2.19.0"' "$HOME/mainsail/release_info.json" 2>/dev/null; mark $? "Mainsail v2.19.0"

echo "Patches"
grep -q 'self\.get_all_sensors(inactive=True)' "$HH_DIR/mmu_sensor_manager.py" 2>/dev/null; mark $? "A  MMU_SENSORS"
grep -q '_moonraker_push_lane_data(gate_ids or None)$' "$HH_DIR/mmu.py" 2>/dev/null; mark $? "B  lane_data"
grep -q 'direct = os.path.join(self.sdcard_dirname, filename)' "$KL_DIR/virtual_sdcard.py" 2>/dev/null; mark $? "C  virtual_sdcard"
grep -q 'runout_use_remaining (port of q2-offload patch 0009)' "$HH_DIR/mmu.py" 2>/dev/null; mark $? "D  runout_use_remaining (opcional)"
if grep -q 'runout_use_remaining (port of q2-offload patch 0009)' "$HH_DIR/mmu.py" 2>/dev/null; then
    grep -q 'patch 0009) v2 print-end' "$HH_DIR/mmu.py" 2>/dev/null
    mark $? "D  fim do print: empurra a sobra se a box ja esvaziou (falta: ./ultima.sh install runout)"
    grep -q 'patch 0009) v3 recovery' "$HH_DIR/mmu.py" 2>/dev/null
    mark $? "D  v3: recuperacao do filamento remanescente (cancelamento, boot, limite de 1 m) (falta: ./ultima.sh install runout)"
fi
grep -q 'ultima orca_gate_temp (patch F)' "$HH_DIR/mmu.py" 2>/dev/null; mark $? "F  temperatura so do Orca (opcional)"
grep -q 'ultima eject_free_gate (patch G)' "$HH_DIR/mmu.py" 2>/dev/null; mark $? "G  ejetar gate livre (opcional)"
if grep -q 'ultima eject_free_gate (patch G)' "$HH_DIR/mmu.py" 2>/dev/null; then
    grep -q 'ultima eject_free_gate (patch G) v2' "$HH_DIR/mmu.py" 2>/dev/null
    mark $? "G  v2: imprimindo, ejeta no proximo infill (v1: reinstale com ./ultima.sh install eject)"
fi
grep -q 'ultima flowguard_onesided_arming (patch H)' "$HH_DIR/mmu_sync_controller.py" 2>/dev/null; mark $? "H  FlowGuard arma com o buffer parado no extremo (opcional)"

echo "Print start (patch E, opcional)"
grep -q '^\[include ultima_print_start.cfg\]' "$CFG_DIR/printer.cfg" 2>/dev/null; mark $? "E  include ultima_print_start.cfg"
[ -f "$CFG_DIR/ultima_print_start.cfg" ]; mark $? "E  ultima_print_start.cfg em printer_data/config"
! grep -qE '^\s*M206 P3 S0' "$CFG_DIR/gcode_macro.cfg" 2>/dev/null; mark $? "E  _IDLE_SHUTDOWN desliga o exaustor (M106)"
grep -qE '^\s*_ULTIMA_HEAT_AT_BIN' "$CFG_DIR/gcode_macro.cfg" 2>/dev/null; mark $? "E  PRINT_START chama _ULTIMA_HEAT_AT_BIN (aquecer no bin)"
grep -qE '^\s*_ULTIMA_END_LOWER_BED' "$CFG_DIR/gcode_macro.cfg" 2>/dev/null; mark $? "E  PRINT_END chama _ULTIMA_END_LOWER_BED (mesa desce END_DROP mm)"
opts=$(grep -E '^ultima_(mesh|unload|heat|cut|end_drop|wipe_speed)' "$CFG_DIR/saved_variables.cfg" 2>/dev/null | tr '\n' ' ')
echo "       opcoes gravadas: ${opts:-nenhuma (padrao: malha adaptive, filamento fica no bico no fim, aquecer na mesa, corte pelo bin, fim desce 70 mm, limpeza 100%)}"
n=$(ls "$CFG_DIR"/printer-2*.cfg 2>/dev/null | wc -l)
echo "       backups printer-AAAAMMDD_*.cfg criados pelo SAVE_CONFIG_QD: $n"

echo "RFID"
[ -f "$KL_DIR/bb_rfid.py" ] && [ -f "$KL_DIR/bb_rfid_formats.py" ]; mark $? "module in klippy/extras"
grep -q '^\[include bb_rfid.cfg\]' "$CFG_DIR/printer.cfg" 2>/dev/null; mark $? "include in printer.cfg"

echo "Fluidd oficial em paralelo (opcional)"
if [ -f "$HOME/fluidd-upstream/release_info.json" ]; then
    fv=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["version"])' "$HOME/fluidd-upstream/release_info.json" 2>/dev/null)
    fp=$(sed -n 's/^port=//p' "$HOME/.ultima-q2/fluidd" 2>/dev/null | head -1 || true)
    [ -e /etc/nginx/sites-enabled/ultima-fluidd ]; mark $? "Fluidd ${fv:-?} em ~/fluidd-upstream, porta ${fp:-81} (site nginx ultima-fluidd)"
else
    echo "  [  ] nao instalado (./ultima.sh install fluidd)"
fi

echo "Nivelamento da mesa (opcional)"
if [ -f "$HOME/printer_data/config/ultima_nivelar.cfg" ]; then
    grep -q '^\[include ultima_nivelar.cfg\]' "$HOME/printer_data/config/printer.cfg"; mark $? "ULTIMA_NIVELAR (include no printer.cfg)"
else
    echo "  [  ] nao instalado (./ultima.sh install nivelar)"
fi

echo "Acelerometro do cabecote (opcional, experimental)"
m=$(tail -1 "$HOME/.ultima-q2/acelerometro-medicoes" 2>/dev/null)
if [ -n "$m" ]; then
    case $m in *"-> OK"*) mark 0 "ultima medicao: $m" ;; *) mark 1 "ultima medicao: $m" ;; esac
else
    echo "  [  ] nunca medido (./ultima.sh acelerometro medir)"
fi
[ -d "$HOME/ultima-backups/thr/original" ] && echo "       backup da imagem original: ~/ultima-backups/thr/original"

echo "Services"
if command -v curl >/dev/null; then
    st=$(curl -s "$API/printer/info" | python3 -c 'import sys,json;print(json.load(sys.stdin)["result"]["state"])' 2>/dev/null)
    [ "$st" = "ready" ]; mark $? "Klipper state: ${st:-unknown}"
    if grep -qs '^\[spoolman\]' "$CFG_DIR/moonraker.conf"; then
        sm=$(curl -s "$API/server/spoolman/status" | python3 -c 'import sys,json;print(json.load(sys.stdin)["result"]["spoolman_connected"])' 2>/dev/null)
        [ "$sm" = "True" ]; mark $? "Spoolman connected: ${sm:-unknown}"
    elif [ "$(cat "$HOME/.ultima-q2/spoolman" 2>/dev/null)" = off ]; then
        echo "  [  ] Spoolman: nao usado (opcional)"
    else
        echo "  [  ] Spoolman: nao configurado (opcional: ultima.sh spoolman URL | spoolman off)"
    fi
    curl -s "$API/server/database/item?namespace=lane_data" | python3 -c '
import sys, json
v = json.load(sys.stdin)["result"]["value"]
for k in sorted(v):
    l = v[k]
    print("  %s  %-6s %-9s %-8s spool %s" % (k, l.get("material"), l.get("color"), (l.get("name") or "")[:8], l.get("spool_id")))
' 2>/dev/null || echo "  [--] lane_data not readable"
fi
