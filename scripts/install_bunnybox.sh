#!/usr/bin/env bash
# =============================================================================
#  Ultima-Q2 - instalação do BunnyBox (Happy Hare na QIDI Box) com versões fixas
#
#  Escrito para o Ultima-Q2. Substitui, na opção 1 do AIO, o install-bb-q2.sh
#  do Bunny-Box (que não tem licença e por isso não é distribuído aqui).
#  Usa as cópias fixadas de third_party/ (ver third_party/VERSIONS.md):
#    - third_party/happy-hare/                    Happy Hare, fork bunnybox 5bf0cc4
#    - third_party/bunnybox-q2-configs/           configs da Q2 (GPL) e aht10.py
#  O único arquivo de fora é o bunnybox_macros.cfg, baixado do commit fixo
#  4268cc8 do Wazzup77/Bunny-Box e conferido por sha256.
#
#  O AIO chama este script copiado para /tmp, por isso a pasta do Ultima-Q2
#  vem de ULTIMA_HOME (o ultima.sh exporta), com ~/Ultima-Q2 como padrão.
#
#  Depois deste script, o AIO grava os próprios printer.cfg e gcode_macro.cfg
#  (third_party/qidi-q2-superuser/Q2/macros/*-BunnyBox.cfg); por isso aqui não
#  se edita nenhum dos dois.
#
#  Licença: GPL-3.0-only (ver LICENSE).
# =============================================================================
set -Eeuo pipefail

ULTIMA_HOME="${ULTIMA_HOME:-$HOME/Ultima-Q2}"
TP="$ULTIMA_HOME/third_party"
HH_SRC="$TP/happy-hare"
CFG_SRC="$TP/bunnybox-q2-configs/Q2/config_hh-standalone"
AHT_SRC="$TP/bunnybox-q2-configs/klippy-extras/aht10.py"

CFG_DIR="${ULTIMA_CFG_DIR:-$HOME/printer_data/config}"
HH_DIR="${ULTIMA_HH_HOME:-$HOME/Happy-Hare}"
KLIPPER_DIR="${ULTIMA_KLIPPER_DIR:-$HOME/klipper}"
SUDO="${ULTIMA_SUDO:-sudo}"

MACROS_COMMIT="4268cc8552f8d87e28e6bb4a9b98439b9d373f9e"
MACROS_URL="https://raw.githubusercontent.com/Wazzup77/Bunny-Box/$MACROS_COMMIT/Q2/config_hh-standalone/bunnybox_macros.cfg"
MACROS_SHA256="6efcdf013bb5bcad3f6a851c72d0dbb5ce2759720a320dd819fc773e658caef1"
HH_COMMIT="5bf0cc47bf8d8bb887a0b95da07e7e263c242139"

STAMP="$(date +%Y%m%d-%H%M%S)"
YES="${ULTIMA_YES:-0}"

msg()  { printf '%s\n' "$*"; }
etapa(){ printf '\n==> %s\n' "$*"; }
aviso(){ printf '  [!!] %s\n' "$*"; }
falha(){ printf 'ERRO: %s\n' "$*" >&2; exit 1; }

# Lê a resposta do terminal (o AIO roda este script com a entrada ligada a um pipe).
pergunta() {   # pergunta "texto" s|n  -> 0 = sim
    local texto=$1 padrao=$2 r=""
    if [ "$YES" = 1 ]; then return 0; fi
    local dica="[s/N]"; [ "$padrao" = s ] && dica="[S/n]"
    printf '%s %s ' "$texto" "$dica"
    read -r r </dev/tty || r=""
    [ -z "$r" ] && r=$padrao
    case "$r" in s|S|y|Y|sim|yes) return 0 ;; *) return 1 ;; esac
}

# --- conferências antes de mexer em qualquer coisa ----------------------------
[ "$(id -u)" -ne 0 ] || falha "não rode como root; use o usuário da impressora (mks)."
[ -d "$CFG_DIR" ] || falha "não achei $CFG_DIR: rode na impressora."
[ -f "$HH_SRC/install.sh" ] || falha "faltou $HH_SRC (o Ultima-Q2 está completo em $ULTIMA_HOME?)."
[ -d "$CFG_SRC/mmu" ] || falha "faltou $CFG_SRC/mmu."
for prog in python3 curl sha256sum; do
    command -v "$prog" >/dev/null 2>&1 || falha "falta o programa '$prog' (rode antes o passo 'base' do ultima.sh)."
done

ja_instalado=0
if [ -f "$CFG_DIR/bunnybox_macros.cfg" ] || grep -qs '^\[include bunnybox_macros.cfg\]' "$CFG_DIR/printer.cfg"; then
    ja_instalado=1
fi

msg "========================================================="
msg "  Ultima-Q2: BunnyBox (Happy Hare na QIDI Box)"
msg "  Happy Hare fork bunnybox ${HH_COMMIT:0:7}, configs Q2 ${MACROS_COMMIT:0:7}"
msg "========================================================="
if [ "$ja_instalado" -eq 1 ]; then
    msg "Já existe uma instalação do BunnyBox nesta impressora."
    msg "Reinstalar mantém a sua calibração (mmu_vars.cfg) e os arquivos de mmu/ que já existem;"
    msg "só os que faltam são copiados. O Happy Hare refaz os parâmetros pelo instalador dele."
    pergunta "Reinstalar?" s || { msg "Cancelado."; exit 0; }
else
    msg "IMPORTANTE: tire todo o filamento da box e do hotend antes de continuar."
    msg "Sem calibrar, a box não carrega nem descarrega filamento."
    pergunta "Continuar?" n || { msg "Cancelado."; exit 0; }
fi

# --- 1. backup do que vai ser tocado --------------------------------------------
etapa "Backup"
BK="$HOME/ultima-backups/bunnybox-$STAMP"
mkdir -p "$BK"
[ -d "$CFG_DIR/mmu" ] && cp -a "$CFG_DIR/mmu" "$BK/" || true
for f in bunnybox_macros.cfg saved_variables.cfg; do
    [ -f "$CFG_DIR/$f" ] && cp -a "$CFG_DIR/$f" "$BK/" || true
done
msg "  salvo em $BK"

# --- 2. configs da Q2 -------------------------------------------------------------
etapa "Configs da Q2 em $CFG_DIR/mmu"
if [ "$ja_instalado" -eq 0 ] || [ ! -d "$CFG_DIR/mmu" ]; then
    cp -r "$CFG_SRC/mmu" "$CFG_DIR/"
    msg "  copiados"
else
    n=0
    while IFS= read -r -d '' src; do
        rel=${src#"$CFG_SRC/"}
        if [ ! -e "$CFG_DIR/$rel" ]; then
            mkdir -p "$(dirname "$CFG_DIR/$rel")"
            cp "$src" "$CFG_DIR/$rel"; n=$((n + 1))
        fi
    done < <(find "$CFG_SRC/mmu" -type f -print0)
    msg "  instalação existente mantida; $n arquivo(s) que faltavam copiados"
fi

# --- 3. bunnybox_macros.cfg (commit fixo, conferido por sha256) --------------------
etapa "bunnybox_macros.cfg (Wazzup77/Bunny-Box ${MACROS_COMMIT:0:7})"
tmp_macros=$(mktemp)
trap 'rm -f "$tmp_macros"' EXIT
if ! curl -fsSL "$MACROS_URL" -o "$tmp_macros"; then
    if [ -f "$HOME/bunnybox_macros.cfg" ]; then
        aviso "download falhou; usando ~/bunnybox_macros.cfg"
        cp "$HOME/bunnybox_macros.cfg" "$tmp_macros"
    else
        falha "não consegui baixar $MACROS_URL (GitHub liberado no roteador?). Sem internet: copie o arquivo para ~/bunnybox_macros.cfg."
    fi
fi
sha=$(sha256sum "$tmp_macros" | cut -d' ' -f1)
[ "$sha" = "$MACROS_SHA256" ] || falha "bunnybox_macros.cfg com sha256 inesperado ($sha); nada foi instalado a partir dele."
cp "$tmp_macros" "$CFG_DIR/bunnybox_macros.cfg"
msg "  instalado (sha256 conferido)"

# --- 4. porta serial da box em mmu/base/mmu.cfg -----------------------------------
etapa "Porta serial da box"
serial=""
achada=$(find /dev/serial/by-id -maxdepth 1 -iname '*QIDI_BOX*' 2>/dev/null | head -n 1 || true)
if [ -n "$achada" ]; then
    msg "  encontrada: $achada"
    pergunta "Usar esta porta?" s && serial=$achada
fi
if [ -z "$serial" ]; then
    mapfile -t portas < <(find /dev/serial/by-id -mindepth 1 -maxdepth 1 2>/dev/null | sort)
    if [ "${#portas[@]}" -gt 0 ] && [ "$YES" != 1 ]; then
        i=1; for p in "${portas[@]}"; do msg "  $i) $p"; i=$((i + 1)); done
        printf 'Número da porta da box (ou o caminho completo; vazio = não mudar): '
        read -r escolha </dev/tty || escolha=""
        if [[ "$escolha" =~ ^[0-9]+$ ]] && [ "$escolha" -ge 1 ] && [ "$escolha" -le "${#portas[@]}" ]; then
            serial=${portas[$((escolha - 1))]}
        else
            serial=$escolha
        fi
    fi
fi
if [ -n "$serial" ]; then
    python3 - "$CFG_DIR/mmu/base/mmu.cfg" "$serial" <<'PY'
import re, sys
caminho, porta = sys.argv[1], sys.argv[2]
texto = open(caminho, encoding="utf-8").read()
novo, n = re.subn(r"(?m)^serial\s*:.*$", "serial: " + porta, texto, count=1)
if n != 1:
    sys.exit("nenhuma linha 'serial:' no mmu.cfg")
open(caminho, "w", encoding="utf-8").write(novo)
PY
    msg "  serial: $serial"
else
    aviso "porta não definida: ajuste 'serial:' em $CFG_DIR/mmu/base/mmu.cfg à mão"
fi

# --- 5. Happy Hare (cópia fixa, sem git pull) -------------------------------------
etapa "Happy Hare ${HH_COMMIT:0:7} em $HH_DIR"
if [ -e "$HH_DIR" ]; then
    mv "$HH_DIR" "$HH_DIR.ultima-$STAMP"
    msg "  versão anterior movida para $HH_DIR.ultima-$STAMP"
fi
cp -a "$HH_SRC" "$HH_DIR"
printf '%s\n' "$HH_COMMIT" > "$HH_DIR/.ultima-commit"
msg "  copiado; rodando o instalador do Happy Hare (-z: sem auto-atualização pelo git)"
if { : </dev/tty; } 2>/dev/null; then
    ( cd "$HH_DIR" && ./install.sh -z </dev/tty )
else
    ( cd "$HH_DIR" && ./install.sh -z )
fi

# --- 6. mmu_cut_tip.cfg da Q2 por cima do padrão do Happy Hare ---------------------
etapa "mmu_cut_tip.cfg da Q2"
dest="$CFG_DIR/mmu/base/mmu_cut_tip.cfg"
[ -L "$dest" ] && rm -f "$dest"
cp "$CFG_SRC/mmu/base/mmu_cut_tip.cfg" "$dest"
msg "  aplicado"

# --- 7. mmu__revision no saved_variables.cfg ---------------------------------------
etapa "saved_variables.cfg: mmu__revision = 0"
python3 - "$CFG_DIR/saved_variables.cfg" <<'PY'
import os, re, sys
caminho = sys.argv[1]
texto = open(caminho, encoding="utf-8").read() if os.path.exists(caminho) else "[Variables]\n"
texto = re.sub(r"(?m)^mmu__revision\s*=.*\n?", "", texto)
if not texto.endswith("\n"):
    texto += "\n"
open(caminho, "w", encoding="utf-8").write(texto + "mmu__revision = 0\n")
PY
msg "  feito"

# --- 8. klippy.py da QIDI sem o box_detect ------------------------------------------
etapa "klippy.py: tirar a dependência do box_detect da QIDI"
KPY="$KLIPPER_DIR/klippy/klippy.py"
if [ ! -f "$KPY" ]; then
    aviso "não achei $KPY; pulado"
elif ! grep -q '^from extras import box_detect' "$KPY"; then
    msg "  sem box_detect (já ajustado ou Klipper sem a modificação da QIDI); nada a fazer"
else
    tmp_k=$(mktemp)
    python3 - "$KPY" "$tmp_k" <<'PY'
import sys
origem, destino = sys.argv[1], sys.argv[2]
linhas = open(origem, encoding="utf-8").read().splitlines(keepends=True)
saida, pular = [], False
for i, linha in enumerate(linhas):
    s = linha.strip()
    if pular:                       # corpo de uma linha do "for m in [box_detect]:"
        pular = False
        if s == "m.add_printer_objects(config)":
            continue
    if s in ("from extras import box_detect", "import pyudev, shutil, configparser",
             "box_detect.monitor_serial_devices(self)"):
        continue
    if s == "for m in [box_detect]:":
        pular = True
        continue
    saida.append(linha)
texto = "".join(saida)
if "box_detect" in texto:
    sys.exit("sobrou referência a box_detect; klippy.py não foi alterado")
open(destino, "w", encoding="utf-8").write(texto)
PY
    [ -s "$tmp_k" ] || falha "klippy.py ajustado ficaria vazio; nada alterado."
    dono=$(stat -c '%U:%G' "$KPY")
    k_sudo=""; [ -w "$KPY" ] || k_sudo=$SUDO
    [ -f "$KPY.ultima-bunnybox.bak" ] || $k_sudo cp -p "$KPY" "$KPY.ultima-bunnybox.bak"
    $k_sudo cp "$tmp_k" "$KPY"; rm -f "$tmp_k"
    [ -n "$k_sudo" ] && $k_sudo chown "$dono" "$KPY"
    msg "  ajustado (original em $KPY.ultima-bunnybox.bak)"
fi

# --- 9. sensor AHT10 da box --------------------------------------------------------
etapa "Módulo do sensor de temperatura/umidade da box (aht10.py)"
if pergunta "Instalar o aht10.py (recomendado)?" s; then
    EXTRAS="$KLIPPER_DIR/klippy/extras"
    if [ -d "$EXTRAS" ]; then
        e_sudo=""; [ -w "$EXTRAS" ] || e_sudo=$SUDO
        [ -f "$EXTRAS/aht10.py" ] && [ ! -f "$EXTRAS/aht10.py.ultima-bunnybox.bak" ] && $e_sudo cp -p "$EXTRAS/aht10.py" "$EXTRAS/aht10.py.ultima-bunnybox.bak"
        $e_sudo cp "$AHT_SRC" "$EXTRAS/aht10.py"
        msg "  instalado"
    else
        aviso "não achei $EXTRAS; pulado"
    fi
fi

# --- 10. reinício -----------------------------------------------------------------
etapa "Reiniciando Klipper e Moonraker"
$SUDO systemctl restart klipper || aviso "reinicie o Klipper à mão"
$SUDO systemctl restart moonraker || aviso "reinicie o Moonraker à mão"

msg ""
msg "========================================================="
msg "  BunnyBox instalado. FALTA CALIBRAR antes de imprimir:"
msg "  MMU_CALIBRATE_GEAR (obrigatório) e MMU_CALIBRATE_BOWDEN."
msg "  Guia: docs/2-instalador/05-calibracao.md"
msg "========================================================="
