#!/usr/bin/env bash
# =============================================================================
#  Ultima-Q2 - correção da taxa do acelerômetro (LIS2DW) do cabeçote da Q2
#
#  EXPERIMENTAL. Regrava o firmware do cabeçote (THR). Chamado pelo
#  "ultima.sh acelerometro"; também roda sozinho.
#
#  Usa, sem modificação, a cópia fixa de rayaanatif/qidi-q2-accelerometer-fix
#  (commit 0e64967) em third_party/qidi-q2-accelerometer-fix/: o flasher
#  flasher-v111 (fork do Qidi-Max-4-Optimized) e o tools/lis2dw_patch.py.
#  Este script só encadeia os passos do docs/GUIDE_V111.md daquele projeto,
#  conferindo cada hash e parando no primeiro resultado diferente.
#
#  Uso: acelerometro.sh status|medir|backup|aplicar|reverter
#
#  Licença: GPL-3.0-only (ver LICENSE). Guia: docs/2-instalador/15-acelerometro.md
# =============================================================================
set -Eeuo pipefail
shopt -s nullglob

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOL_DIR="$REPO_DIR/third_party/qidi-q2-accelerometer-fix"
FLASHER="$TOOL_DIR/flasher-v111/scripts/flash_thr_firmware.py"
PATCHER="$TOOL_DIR/tools/lis2dw_patch.py"
RATE="$TOOL_DIR/tools/check_accel_rate.py"

# Os ULTIMA_* só existem para testes fora da impressora.
KPY="${ULTIMA_KLIPPY_PY:-$HOME/klippy-env/bin/python}"
SUDO="${ULTIMA_SUDO:-sudo}"
MOONRAKER="${ULTIMA_MOONRAKER:-http://127.0.0.1:7125}"
CFG_DIR="${ULTIMA_CFG_DIR:-$HOME/printer_data/config}"
KLIPPY_LOG="${ULTIMA_KLIPPY_LOG:-$HOME/printer_data/logs/klippy.log}"
TMP_DIR="${ULTIMA_TMP_DIR:-/tmp}"
THR_DIR="${ULTIMA_THR_DIR:-$HOME/ultima-backups/thr}"
STATE_DIR="${ULTIMA_STATE_DIR:-$HOME/.ultima-q2}"
WAIT_THR="${ULTIMA_WAIT_THR:-15}"       # segundos para o cabeçote voltar depois de um reset
EXPECT_USER="${ULTIMA_EXPECT_USER:-mks}"

# Valores de third_party/qidi-q2-accelerometer-fix/flasher-v111/firmware/q2-v111-thr-lis2dw-fifo-v1.json
# e docs/GUIDE_V111.md (imagem THR KLP_MCU_THR_V2_1.0.5 do pacote Q2_V1_1_1).
STOCK_SHA=e114de22c629167381b68eb6e477b2a8dc93ee98fb2fbdb3c828f95a224c8f8b
PATCHED_SHA=3927036f418976aa34c61f09ad426364e23df1b04687678424df7c6593eccfae
BOOT_SHA=31f8344db7b091df5429960bc9cd06065e2188c3b8092e43fb65eb3f2833723c

ORIG="$THR_DIR/original"                 # backup da imagem original (nunca é apagado por este script)
STAMP="$(date +%Y%m%d-%H%M%S)-$$"
KLIPPER_STOPPED=0
LEAVE_STOPPED=0

if [ -t 1 ]; then C_R=$'\e[31m'; C_G=$'\e[32m'; C_Y=$'\e[33m'; C_BOLD=$'\e[1m'; C_0=$'\e[0m'
else C_R=""; C_G=""; C_Y=""; C_BOLD=""; C_0=""; fi
say()  { printf '%s\n' "$*"; }
ok()   { say "  ${C_G}[ok]${C_0} $*"; }
warn() { say "  ${C_Y}[!!]${C_0} $*"; }
die()  { say "${C_R}${C_BOLD}ERRO:${C_0} $*"; exit 1; }

sha() { sha256sum "$1" | awk '{print $1}'; }

# --- Klipper parado durante o acesso à UART do cabeçote -------------------------------
klipper_stop() {
    say "  parando o Klipper (a tela mostra erro do Klipper enquanto isso; é normal)"
    $SUDO systemctl stop klipper.service
    KLIPPER_STOPPED=1
}
klipper_start() {
    [ "$KLIPPER_STOPPED" -eq 1 ] || return 0
    $SUDO systemctl start klipper.service || true
    KLIPPER_STOPPED=0
    sleep "${ULTIMA_WAIT_KLIPPER:-5}"
    say "  Klipper: $($SUDO systemctl is-active klipper.service 2>/dev/null || true)"
}
on_exit() {
    if [ "$LEAVE_STOPPED" -eq 1 ]; then
        say ""
        say "${C_R}${C_BOLD}O Klipper ficou PARADO de propósito.${C_0} Não reinicie, não desligue a impressora e não repita o comando."
        say "Guarde a saída acima e o diretório $THR_DIR e peça ajuda (docs/2-instalador/15-acelerometro.md, seção 'Se der errado')."
        return
    fi
    klipper_start
}
trap on_exit EXIT

fix_owner() { $SUDO chown -R "$(id -un):$(id -gn)" "$THR_DIR" 2>/dev/null || true; }

# --- pré-requisitos ----------------------------------------------------------------------
print_state() {
    curl -s -m 3 "$MOONRAKER/printer/objects/query?print_stats" 2>/dev/null \
        | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["status"]["print_stats"]["state"])' 2>/dev/null \
        || echo desconhecido
}
klipper_ready() {
    curl -s -m 3 "$MOONRAKER/printer/info" 2>/dev/null \
        | python3 -c 'import sys,json; print(json.load(sys.stdin)["result"]["state"])' 2>/dev/null || true
}
heaters_off() { # 0 = alvos do bico e da mesa em zero
    curl -s -m 3 "$MOONRAKER/printer/objects/query?extruder=target&heater_bed=target" 2>/dev/null \
        | python3 -c 'import sys,json; s=json.load(sys.stdin)["result"]["status"]; sys.exit(0 if s["extruder"]["target"]==0 and s["heater_bed"]["target"]==0 else 1)' 2>/dev/null
}
require_safe() {
    [ "$(id -u)" -ne 0 ] || die "não rode como root: rode como '$EXPECT_USER' (o script pede o sudo quando precisa)."
    [ "$(id -un)" = "$EXPECT_USER" ] || die "rode como o usuário '$EXPECT_USER' (agora: $(id -un))."
    [ -f "$FLASHER" ] && [ -f "$PATCHER" ] || die "não achei a cópia em $TOOL_DIR."
    [ -x "$KPY" ] || die "não achei o Python do Klipper em $KPY."
    case $(print_state) in
        printing|paused) die "a impressora está imprimindo/pausada. Espere terminar." ;;
        desconhecido) die "o Moonraker não respondeu: não consigo confirmar que a impressora está parada. Deixe o Klipper 'ready' e tente de novo." ;;
    esac
    heaters_off || die "bico ou mesa com temperatura alvo diferente de zero. Desligue os aquecedores (TURN_OFF_HEATERS) e tente de novo."
    $SUDO -v || die "o sudo é necessário para acessar a UART do cabeçote."
}

# O cabeçote declarado no klippy.log (só informativo: quem decide é o hash lido do cabeçote).
thr_version() {
    grep -a "Loaded MCU 'THR'" "$KLIPPY_LOG" 2>/dev/null | tail -1 | grep -oE "KLP_MCU_THR[^ )']*" | tail -1 || true
}

# Confere uma cópia (application.bin/bootloader.bin) contra os hashes esperados. $1 dir, $2 hash da aplicação
check_snapshot() {
    local dir=$1 want=$2 app boot
    [ -f "$dir/application.bin" ] && [ -f "$dir/bootloader.bin" ] || { say "  faltam arquivos em $dir"; return 1; }
    app=$(sha "$dir/application.bin"); boot=$(sha "$dir/bootloader.bin")
    say "  aplicação  $app"
    say "  bootloader $boot"
    [ "$boot" = "$BOOT_SHA" ] || { say "  bootloader diferente do esperado ($BOOT_SHA)"; return 1; }
    [ "$app" = "$want" ] || { say "  aplicação diferente da esperada ($want)"; return 1; }
}

# Leitura do cabeçote (só leitura). $1 = diretório novo. Klipper precisa estar parado.
snapshot() {
    local out=$1 rc=0
    $SUDO "$KPY" "$FLASHER" snapshot --output-dir "$out" --printer-idle-confirmed || rc=$?
    fix_owner
    return "$rc"
}

# --- comandos ------------------------------------------------------------------------------
cmd_status() {
    say "${C_BOLD}Acelerômetro do cabeçote (LIS2DW)${C_0}"
    say "  firmware do cabeçote no klippy.log: $(thr_version | grep . || echo 'não encontrado')"
    if [ -d "$ORIG" ] && check_snapshot "$ORIG" "$STOCK_SHA" >/dev/null 2>&1; then
        ok "backup da imagem original em $ORIG"
    else
        say "  [  ] sem backup da imagem original (rode: ultima.sh acelerometro backup)"
    fi
    local st; st=$(cat "$STATE_DIR/acelerometro" 2>/dev/null || true)
    say "  último estado registrado: ${st:-nenhum}"
    say "  última medição: $(tail -1 "$STATE_DIR/acelerometro-medicoes" 2>/dev/null || echo nenhuma)"
}

# Mede a taxa real com ACCELEROMETER_MEASURE (impressora parada, sem mover nada).
chip_name() {
    local s
    s=$(grep -hoE '^\[lis2dw[^]]*\]' "$CFG_DIR"/*.cfg 2>/dev/null | head -1 | tr -d '[]' || true)
    [ -n "$s" ] || return 1
    set -- $s
    if [ "$#" -ge 2 ]; then echo "$2"; else echo lis2dw; fi
}
gcode() {
    local body
    body=$(python3 -c 'import json,sys; print(json.dumps({"script": sys.argv[1]}))' "$1")
    curl -s -m 30 -X POST -H 'Content-Type: application/json' -d "$body" "$MOONRAKER/printer/gcode/script" \
        | python3 -c 'import sys,json; d=json.load(sys.stdin); sys.exit(0 if "result" in d else 1)' 2>/dev/null
}
cmd_medir() {
    local chip name f out
    chip=$(chip_name) || die "não achei uma seção [lis2dw] nos .cfg de $CFG_DIR."
    for _ in $(seq 1 "${ULTIMA_WAIT_READY:-60}"); do
        [ "$(klipper_ready)" = ready ] && break
        sleep 1
    done
    case $(print_state) in
        printing|paused) die "a impressora está imprimindo/pausada." ;;
        desconhecido) die "o Moonraker não respondeu (o Klipper está 'ready'?)." ;;
    esac
    name="ultima$STAMP"
    say "  medindo o $chip por ~3 s (impressora parada)..."
    gcode "ACCELEROMETER_MEASURE CHIP=$chip NAME=$name" || die "o Klipper recusou o ACCELEROMETER_MEASURE."
    sleep 3
    gcode "ACCELEROMETER_MEASURE CHIP=$chip NAME=$name" || die "o Klipper recusou o segundo ACCELEROMETER_MEASURE."
    f=""
    for _ in 1 2 3 4 5 6 7 8 9 10; do
        set -- "$TMP_DIR"/*-"$name".csv
        [ "$#" -gt 0 ] && { f=$1; break; }
        sleep 1
    done
    [ -n "$f" ] || die "o arquivo da medição não apareceu em $TMP_DIR."
    out=$(python3 "$RATE" "$f") || die "não consegui ler $f: $out"
    say "  $out"
    mkdir -p "$STATE_DIR"
    echo "$(date '+%Y-%m-%d %H:%M') $(thr_version) $out" >> "$STATE_DIR/acelerometro-medicoes"
    rm -f "$f"
    case $out in *"-> OK"*) ok "taxa normal (~1600 Hz): o bug não está presente" ;;
                 *) warn "taxa baixa: bug presente (a correção é o 'aplicar')" ;; esac
}

cmd_backup() {
    require_safe
    if [ -d "$ORIG" ]; then
        check_snapshot "$ORIG" "$STOCK_SHA" || die "$ORIG existe mas não confere. Não mexo nele; veja o guia."
        ok "o backup da imagem original já existe e confere: $ORIG"
        return 0
    fi
    mkdir -p "$THR_DIR"
    local tmp="$THR_DIR/leitura-$STAMP" rc=0 app
    say "${C_BOLD}Leitura do cabeçote (só leitura, não grava nada)${C_0}"
    klipper_stop
    snapshot "$tmp" || rc=$?
    klipper_start
    [ "$rc" -eq 0 ] || die "a leitura falhou (código $rc). Arquivos lidos, se houver: $tmp. Este cabeçote não é o suportado; não siga."
    app=$(sha "$tmp/application.bin")
    if [ "$app" = "$PATCHED_SHA" ]; then
        warn "o cabeçote JÁ ESTÁ com a correção. Leitura guardada em $tmp."
        warn "Sem o backup da original, o 'reverter' não funciona: guarde uma cópia da original de outra fonte (ver o guia)."
        echo corrigido > "$STATE_DIR/acelerometro"
        return 0
    fi
    check_snapshot "$tmp" "$STOCK_SHA" || die "imagem diferente da suportada. Leitura guardada em $tmp. PARE: nada deste guia se aplica a este cabeçote."
    mv "$tmp" "$ORIG"
    ok "backup da imagem original: $ORIG"
    say "  Copie essa pasta para o computador também (o guia mostra o scp)."
}

# Grava uma imagem (corrigida ou a original) no cabeçote. $1 imagem, $2 hash esperado depois, $3 rótulo
flash_image() {
    local image=$1 want=$2 label=$3 rc=0 probe="$THR_DIR/probe-$STAMP" after="$THR_DIR/depois-$STAMP" typed
    say ""
    say "${C_R}${C_BOLD}ATENÇÃO: isto regrava o firmware do cabeçote ($label).${C_0}"
    say "  - Experimental: o fluxo para a 1.1.1 foi testado em UMA impressora (386 -> 1602 Hz)."
    say "  - Falta de energia ou travamento durante a gravação pode deixar o cabeçote sem firmware"
    say "    até ser recuperado. O bootloader não é tocado, mas a recuperação não é garantida."
    say "  - Fique perto da impressora, com energia estável, e não feche esta sessão SSH até o fim."
    if [ "${ULTIMA_CONFIRM:-}" != GRAVAR ]; then
        [ -t 0 ] || die "precisa de terminal para confirmar (ou ULTIMA_CONFIRM=GRAVAR)."
        read -r -p "Digite GRAVAR (maiúsculas) para continuar: " typed || typed=""
        [ "$typed" = GRAVAR ] || die "cancelado; nada foi gravado."
    fi

    klipper_stop
    say "${C_BOLD}1/4 Teste do bootloader (reinicia o cabeçote, não apaga nada)${C_0}"
    $SUDO "$KPY" "$FLASHER" probe --backup-dir "$ORIG" --reset --printer-idle-confirmed || rc=$?
    [ "$rc" -eq 0 ] || die "o teste do bootloader falhou (código $rc). Nada foi gravado."
    sleep "$WAIT_THR"
    snapshot "$probe" || die "a releitura depois do teste falhou. Nada foi gravado."
    [ "$(sha "$probe/application.bin")" = "$(sha "$THR_DIR/.antes-$STAMP")" ] \
        || die "o cabeçote mudou depois do teste (não devia). Nada foi gravado; veja $probe."
    [ "$(sha "$probe/bootloader.bin")" = "$BOOT_SHA" ] || die "bootloader diferente depois do teste. Nada foi gravado."
    ok "bootloader respondeu e nada mudou"

    say "${C_BOLD}2/4 Gravação${C_0} (não interrompa)"
    rc=0
    $SUDO "$KPY" "$FLASHER" transfer --image "$image" --backup-dir "$ORIG" --reset --recover-to-stock \
        --printer-idle-confirmed --confirm-write || rc=$?
    case $rc in
        0) ok "gravação aceita" ;;
        4) sleep "$WAIT_THR"; snapshot "$THR_DIR/recuperado-$STAMP" || true
           echo original > "$STATE_DIR/acelerometro"
           die "a gravação falhou e a ferramenta regravou a imagem original (código 4). Leitura em $THR_DIR/recuperado-$STAMP." ;;
        *) LEAVE_STOPPED=1; echo "falha-gravacao-$STAMP" > "$STATE_DIR/acelerometro"
           die "a gravação terminou com código $rc." ;;
    esac

    say "${C_BOLD}3/4 Releitura e conferência${C_0}"
    sleep "$WAIT_THR"
    rc=0
    snapshot "$after" || rc=$?
    [ "$rc" -eq 0 ] || { LEAVE_STOPPED=1; die "a releitura depois da gravação falhou (código $rc)."; }
    $SUDO "$KPY" "$FLASHER" verify --image "$image" --backup-dir "$after" --original-backup-dir "$ORIG" || rc=$?
    [ "$rc" -eq 0 ] && [ "$(sha "$after/application.bin")" = "$want" ] \
        || { LEAVE_STOPPED=1; die "a conferência não bateu (código $rc). Releitura em $after."; }
    ok "cabeçote confere: $want"

    say "${C_BOLD}4/4 Klipper de volta${C_0}"
    klipper_start
}

cmd_aplicar() {
    require_safe
    [ -d "$ORIG" ] || die "rode antes 'ultima.sh acelerometro backup' (e copie o backup para o computador)."
    check_snapshot "$ORIG" "$STOCK_SHA" || die "o backup em $ORIG não confere."
    local patched="$THR_DIR/patched-$STAMP.bin"
    "$KPY" "$PATCHER" patch "$ORIG/application.bin" "$patched" || die "o lis2dw_patch.py recusou a imagem."
    [ "$(sha "$patched")" = "$PATCHED_SHA" ] || die "imagem corrigida com hash inesperado; nada foi gravado."
    ok "imagem corrigida gerada a partir do seu backup: $patched"

    # Antes de gravar, o cabeçote tem que estar com a original (a ferramenta só grava a partir dela).
    klipper_stop
    snapshot "$THR_DIR/antes-$STAMP" || die "a leitura do cabeçote falhou; nada foi gravado."
    cp "$THR_DIR/antes-$STAMP/application.bin" "$THR_DIR/.antes-$STAMP"
    case $(sha "$THR_DIR/.antes-$STAMP") in
        "$PATCHED_SHA") rm -f "$THR_DIR/.antes-$STAMP"; echo corrigido > "$STATE_DIR/acelerometro"
                        ok "o cabeçote já está com a correção; nada a fazer."; return 0 ;;
        "$STOCK_SHA") ;;
        *) die "o cabeçote não está com a imagem original suportada; nada foi gravado." ;;
    esac
    flash_image "$patched" "$PATCHED_SHA" "imagem corrigida"
    rm -f "$THR_DIR/.antes-$STAMP"
    echo corrigido > "$STATE_DIR/acelerometro"
    say ""
    cmd_medir || warn "não consegui medir agora; rode 'ultima.sh acelerometro medir' com o Klipper 'ready'."
    say ""
    say "Agora refaça o input shaper: G28, SHAPER_CALIBRATE, SAVE_CONFIG (docs/2-instalador/05-calibracao.md)."
}

cmd_reverter() {
    require_safe
    [ -d "$ORIG" ] || die "sem backup da imagem original em $ORIG; não há o que regravar."
    check_snapshot "$ORIG" "$STOCK_SHA" || die "o backup em $ORIG não confere."
    klipper_stop
    snapshot "$THR_DIR/antes-$STAMP" || die "a leitura do cabeçote falhou; nada foi gravado."
    cp "$THR_DIR/antes-$STAMP/application.bin" "$THR_DIR/.antes-$STAMP"
    case $(sha "$THR_DIR/.antes-$STAMP") in
        "$STOCK_SHA") rm -f "$THR_DIR/.antes-$STAMP"; echo original > "$STATE_DIR/acelerometro"
                      ok "o cabeçote já está com a imagem original; nada a fazer."; return 0 ;;
        "$PATCHED_SHA") ;;
        *) die "o cabeçote não está com nenhuma das duas imagens conhecidas; nada foi gravado." ;;
    esac
    flash_image "$ORIG/application.bin" "$STOCK_SHA" "imagem original"
    rm -f "$THR_DIR/.antes-$STAMP"
    echo original > "$STATE_DIR/acelerometro"
    say "Refaça o input shaper (G28, SHAPER_CALIBRATE, SAVE_CONFIG)."
}

usage() {
    cat <<EOF
Correção da taxa do acelerômetro do cabeçote (EXPERIMENTAL; regrava o firmware do cabeçote)

  status     firmware do cabeçote no log, backup e última medição (não muda nada)
  medir      mede a taxa real do LIS2DW (~390 Hz = bug, ~1600 Hz = ok)
  backup     lê o cabeçote (só leitura) e guarda a imagem original em ~/ultima-backups/thr/original
  aplicar    gera a imagem corrigida a partir do backup e grava no cabeçote
  reverter   grava de volta a imagem original do backup

Guia: docs/2-instalador/15-acelerometro.md
EOF
}

main() {
    local cmd=${1:-status}
    case $cmd in
        status) cmd_status ;;
        medir) cmd_medir ;;
        backup) cmd_backup ;;
        aplicar) cmd_aplicar ;;
        reverter) cmd_reverter ;;
        help|-h|--help) usage ;;
        *) usage; die "comando desconhecido: $cmd" ;;
    esac
}

main "$@"
