#!/usr/bin/env bash
# =============================================================================
#  Ultima-Q2 - instalador para a QIDI Q2 (firmware 1.1.1, layout legacy_mks)
#
#  O que é de terceiros vem com versão fixa: o AIO do Qidi-Q2-superuser, o
#  Happy Hare (fork BunnyBox), os configs da Q2 e o Mainsail ficam em
#  third_party/; o HelixScreen (zip grande demais para o repositório) e o
#  bunnybox_macros.cfg (sem licença) são baixados da fonte original numa versão
#  fixa e conferidos por sha256. Ver third_party/VERSIONS.md.
#
#  Uso:  ./ultima.sh                 menu
#        ./ultima.sh help            todos os comandos
#
#  Licença: GPL-3.0-only (ver LICENSE). Créditos: README.md, THIRD_PARTY_NOTICES.md
# =============================================================================
set -Eeuo pipefail
shopt -s nullglob

ULTIMA_VERSION="1.10.1"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# --- caminhos (os ULTIMA_* só existem para testes fora da impressora) ---------
CFG_DIR="$HOME/printer_data/config"
HH_DIR="$HOME/Happy-Hare/extras/mmu"
KL_DIR="$HOME/klipper/klippy/extras"
STATE_DIR="$HOME/.ultima-q2"
STATE_FILE="$STATE_DIR/modules"
SPOOLMAN_FILE="$STATE_DIR/spoolman"     # "off" = o usuário disse que não usa o Spoolman
MACROS_FILE="$STATE_DIR/macros"         # "on" = organização das macros aplicada (o update reaplica); "off" = recusada
BACKUP_DIR="$HOME/ultima-backups"
LOG_DIR="$BACKUP_DIR/logs"
MOONRAKER="${ULTIMA_MOONRAKER:-http://127.0.0.1:7125}"
EXPECT_USER="${ULTIMA_EXPECT_USER:-mks}"
ISO_FILE="${ULTIMA_ISO_FILE:-$HOME/iso_version.txt}"
QIDI_HOME="${ULTIMA_QIDI_HOME:-/home/qidi}"
SUDO="${ULTIMA_SUDO:-sudo}"
NGINX_DIR="${ULTIMA_NGINX_DIR:-/etc/nginx}"
KEEP_BACKUPS=10


MODULES=(core rfid runout printstart orcatemp eject flowguard fluidd nivelar)
RECOMMENDED=(core printstart orcatemp)

# --- estado da execução --------------------------------------------------------
ASSUME_YES=0
FORCE=0
NO_RESTART=0
NEED_KLIPPER=0
NEED_FIRMWARE=0
NEED_MOONRAKER=0
CHANGED=0
LOG=""
STAMP="$(date +%Y%m%d-%H%M%S)"

# --- saída ---------------------------------------------------------------------
if [ -t 1 ]; then
    C_R=$'\e[31m'; C_G=$'\e[32m'; C_Y=$'\e[33m'; C_B=$'\e[34m'; C_C=$'\e[36m'
    C_BOLD=$'\e[1m'; C_DIM=$'\e[2m'; C_0=$'\e[0m'
else
    C_R=""; C_G=""; C_Y=""; C_B=""; C_C=""; C_BOLD=""; C_DIM=""; C_0=""
fi

_log() { [ -n "$LOG" ] && printf '%s\n' "$*" | sed 's/\x1b\[[0-9;]*m//g' >> "$LOG" || true; }
say()   { printf '%s\n' "$*"; _log "$*"; }
info()  { say "${C_C}::${C_0} $*"; }
ok()    { say "  ${C_G}[ok]${C_0} $*"; }
warn()  { say "  ${C_Y}[!!]${C_0} $*"; }
bad()   { say "  ${C_R}[xx]${C_0} $*"; }
dim()   { say "  ${C_DIM}$*${C_0}"; }
step()  { say ""; say "${C_BOLD}${C_B}==> $*${C_0}"; }
die()   { say "${C_R}${C_BOLD}ERRO:${C_0} $*"; [ -n "$LOG" ] && say "Log: $LOG"; exit 1; }

on_error() {
    local code=$? line=$1
    say "${C_R}${C_BOLD}Falha inesperada (linha $line, código $code).${C_0} Nada mais foi feito depois deste ponto."
    [ -n "$LOG" ] && say "Log: $LOG"
    exit "$code"
}
trap 'on_error $LINENO' ERR

# Pergunta sim/não. $1 = texto, $2 = padrão (s|n). Com --yes, responde o padrão "s".
ask() {
    local q=$1 def=${2:-s} ans
    if [ "$ASSUME_YES" -eq 1 ]; then _log "$q -> sim (--yes)"; return 0; fi
    if [ ! -t 0 ]; then [ "$def" = s ]; return; fi
    local hint="[S/n]"; [ "$def" = n ] && hint="[s/N]"
    read -r -p "$(printf '%s %s ' "$q" "$hint")" ans || ans=""
    ans=${ans:-$def}
    _log "$q -> $ans"
    [[ "$ans" =~ ^[sSyY] ]]
}

pause() { [ -t 0 ] && [ "$ASSUME_YES" -eq 0 ] && read -r -p "Enter para continuar..." _ || true; }

# Roda um comando mostrando e registrando a saída ao vivo; devolve o código dele.
run() {
    _log "\$ $*"
    local rcf rc
    rcf=$(mktemp)
    { "$@" && echo 0 > "$rcf" || echo $? > "$rcf"; } 2>&1 | while IFS= read -r l; do say "     $l"; done
    rc=$(cat "$rcf" 2>/dev/null || echo 1); rm -f "$rcf"
    return "${rc:-1}"
}

# Arquivos de backup deste instalador, do mais recente para o mais antigo (nada se não houver)
list_backups() {
    local all=("$BACKUP_DIR"/backup-*.tar.gz)
    [ "${#all[@]}" -gt 0 ] || return 0
    ls -1t -- "${all[@]}"
}

start_log() {
    mkdir -p "$LOG_DIR"
    LOG="$LOG_DIR/ultima-$STAMP.log"
    : > "$LOG"
    _log "Ultima-Q2 $ULTIMA_VERSION - $(date) - $*"
}

# --- consultas à impressora ------------------------------------------------------
mr_py() { # $1 caminho da API, $2 expressão python sobre d (JSON)
    local out
    out=$(curl -s -m 3 "$MOONRAKER$1" 2>/dev/null) || return 1
    [ -n "$out" ] || return 1
    printf '%s' "$out" | python3 -c "import sys,json; d=json.load(sys.stdin); print($2)" 2>/dev/null
}
klipper_state() { mr_py /printer/info 'd["result"]["state"]' || echo "sem resposta"; }
print_state()   { mr_py "/printer/objects/query?print_stats" 'd["result"]["status"]["print_stats"]["state"]' || echo "desconhecido"; }
# Ocupada = imprimindo/pausada, ou estado desconhecido com o Klipper rodando: o Klipper
# continua um print mesmo com o Moonraker fora do ar, e um restart perderia o print.
# Desconhecido só conta como livre se o Moonraker responde (então o Klipper não está
# 'ready' e não imprime), se o serviço do Klipper está parado, ou com --force.
is_busy() {
    case "$(print_state)" in
        printing|paused) return 0 ;;
        standby|complete|cancelled|error) return 1 ;;
    esac
    curl -sf -m 3 -o /dev/null "$MOONRAKER/server/info" 2>/dev/null && return 1
    systemctl is-active --quiet klipper 2>/dev/null || return 1
    if [ "$FORCE" -eq 1 ]; then warn "--force: sigo sem confirmar que a impressora está parada (Moonraker sem resposta)."; return 1; fi
    return 0
}
busy_msg() {
    local ps; ps=$(print_state)
    case $ps in
        printing|paused) echo "a impressora está $ps. Espere terminar (ou cancele) antes de mudar qualquer coisa." ;;
        *) echo "não consegui confirmar que a impressora está parada: o Moonraker não responde e o Klipper está rodando (pode estar imprimindo). Confira na tela; se tiver certeza de que não há print, rode de novo com --force." ;;
    esac
}

layout() {
    # Mesmo critério do AIO do Qidi-Q2-superuser (aio_menu.sh): layout 'qidi' (1.1.2+) só se
    # /home/mks aponta para /home/qidi, existe /home/qidi/QIDI_Client ou o serviço qidi-client.
    # Uma pasta /home/qidi sozinha não basta (há 1.1.1 com ela).
    local home_target; home_target=$(readlink -f "$HOME" 2>/dev/null || echo "$HOME")
    if [ "$home_target" = "$QIDI_HOME" ] || [ -d "$QIDI_HOME/QIDI_Client" ] || systemctl cat qidi-client.service >/dev/null 2>&1; then echo qidi
    elif [ -d "$CFG_DIR" ]; then echo legacy_mks
    else echo unknown; fi
}
hh_version() { grep -m1 -oE 'VERSION = [0-9.]+' "$HH_DIR/mmu.py" 2>/dev/null | awk '{print $3}' || true; }
fw_is_111()  { grep -q 'System_1.1.1' "$ISO_FILE" 2>/dev/null; }
# Spoolman é opcional: "off" foi escolhido pelo usuário; "configured" = há [spoolman] server no moonraker.conf
spoolman_off()        { [ "$(cat "$SPOOLMAN_FILE" 2>/dev/null)" = off ]; }
spoolman_configured() { python3 "$REPO_DIR/rfid/rfid_config.py" spoolman-url >/dev/null 2>&1; }
spoolman_label() {
    if spoolman_configured; then echo "configurado ($(python3 "$REPO_DIR/rfid/rfid_config.py" spoolman-url 2>/dev/null))"
    elif spoolman_off; then echo "não usado (opcional)"
    else echo "não configurado (opcional)"; fi
}

fluidd_port() { local p; p=${ULTIMA_FLUIDD_PORT:-$(sed -n 's/^port=//p' "$STATE_DIR/fluidd" 2>/dev/null | head -1 || true)}; echo "${p:-81}"; }

# --- módulos ---------------------------------------------------------------------
mod_title() {
    case $1 in
        core)       echo "Patches A, B, C (obrigatórios): MMU_SENSORS, lane_data, virtual_sdcard" ;;
        rfid)       echo "RFID na QIDI Box (bb_rfid, precisa do Spoolman)" ;;
        runout)     echo "Patch D: fim de spool imprime a sobra do tubo" ;;
        printstart) echo "Patch E: print start, troca, fim do print e secagem da box" ;;
        orcatemp)   echo "Patch F: temperatura só do OrcaSlicer" ;;
        eject)      echo "Patch G: ejetar gate livre com outro carregado (imprimindo: no próximo infill)" ;;
        flowguard)  echo "Patch H: FlowGuard arma também com o sensor do buffer parado no extremo" ;;
        fluidd)     echo "Fluidd oficial em paralelo (porta $(fluidd_port)), com o painel do Happy Hare" ;;
        nivelar)    echo "Assistente de nivelamento da mesa (ULTIMA_NIVELAR, janela no Fluidd/Mainsail)" ;;
    esac
}
mod_doc() {
    case $1 in
        core) echo docs/2-instalador/04-patches-obrigatorios.md ;; rfid) echo docs/2-instalador/11-rfid.md ;; runout) echo docs/2-instalador/09-fim-de-spool.md ;;
        printstart) echo docs/2-instalador/07-print-start.md ;; orcatemp) echo docs/2-instalador/08-temperatura-orca.md ;;
        eject) echo docs/2-instalador/10-ejetar-gate-livre.md ;;
        flowguard) echo docs/2-instalador/16-flowguard.md ;;
        fluidd) echo docs/2-instalador/12-fluidd.md ;;
        nivelar) echo docs/2-instalador/13-nivelar.md ;;
    esac
}
# 0 = instalado, 1 = não instalado, 2 = parcial
mod_state() {
    local n=0 t=0
    case $1 in
        core)
            t=3
            grep -q 'self\.get_all_sensors(inactive=True)' "$HH_DIR/mmu_sensor_manager.py" 2>/dev/null && n=$((n+1))
            grep -q '_moonraker_push_lane_data(gate_ids or None)$' "$HH_DIR/mmu.py" 2>/dev/null && n=$((n+1))
            grep -q 'direct = os.path.join(self.sdcard_dirname, filename)' "$KL_DIR/virtual_sdcard.py" 2>/dev/null && n=$((n+1)) ;;
        rfid)
            t=2
            [ -f "$KL_DIR/bb_rfid.py" ] && [ -f "$KL_DIR/bb_rfid_formats.py" ] && n=$((n+1))
            grep -q '^\[include bb_rfid.cfg\]' "$CFG_DIR/printer.cfg" 2>/dev/null && n=$((n+1)) ;;
        runout)
            # sem as partes v2 (fim do print) e v3 (recuperacao) conta como parcial: reinstalar atualiza
            t=5
            grep -q 'runout_use_remaining (port of q2-offload patch 0009)' "$HH_DIR/mmu.py" 2>/dev/null && n=$((n+1))
            grep -q 'runout_use_remaining (port of q2-offload patch 0009) v2 print-end' "$HH_DIR/mmu.py" 2>/dev/null && n=$((n+1))
            grep -q 'runout_use_remaining (port of q2-offload patch 0009) v3 recovery' "$HH_DIR/mmu.py" 2>/dev/null && n=$((n+1))
            grep -q '^\[include mmu/addons/runout_remains.cfg\]' "$CFG_DIR/printer.cfg" 2>/dev/null && n=$((n+1))
            grep -qE '^runout_use_remaining\s*:' "$CFG_DIR/mmu/base/mmu_parameters.cfg" 2>/dev/null && n=$((n+1)) ;;
        printstart)
            t=2
            grep -q '^\[include ultima_print_start.cfg\]' "$CFG_DIR/printer.cfg" 2>/dev/null && n=$((n+1))
            [ -f "$CFG_DIR/ultima_print_start.cfg" ] && n=$((n+1)) ;;
        orcatemp)
            t=2
            grep -q 'ultima orca_gate_temp (patch F)' "$HH_DIR/mmu.py" 2>/dev/null && n=$((n+1))
            grep -qE '^default_extruder_temp\s*:\s*215\b' "$CFG_DIR/mmu/base/mmu_parameters.cfg" 2>/dev/null && n=$((n+1)) ;;
        eject)
            # v1 (eject na hora) conta como parcial: reinstalar atualiza para v2 (eject no infill)
            t=2
            grep -q 'ultima eject_free_gate (patch G)' "$HH_DIR/mmu.py" 2>/dev/null && n=$((n+1))
            grep -q 'ultima eject_free_gate (patch G) v2' "$HH_DIR/mmu.py" 2>/dev/null && n=$((n+1)) ;;
        flowguard)
            t=1
            grep -q 'ultima flowguard_onesided_arming (patch H)' "$HH_DIR/mmu_sync_controller.py" 2>/dev/null && n=$((n+1)) ;;
        fluidd)
            t=2
            [ -f "$HOME/fluidd-upstream/index.html" ] && n=$((n+1))
            [ -e "$NGINX_DIR/sites-enabled/ultima-fluidd" ] && n=$((n+1)) ;;
        nivelar)
            t=2
            grep -q '^\[include ultima_nivelar.cfg\]' "$CFG_DIR/printer.cfg" 2>/dev/null && n=$((n+1))
            [ -f "$CFG_DIR/ultima_nivelar.cfg" ] && n=$((n+1)) ;;
    esac
    if [ "$n" -eq "$t" ]; then return 0; elif [ "$n" -eq 0 ]; then return 1; else return 2; fi
}
mod_state_label() {
    local rc=0; mod_state "$1" || rc=$?
    case $rc in 0) printf '%s' "${C_G}instalado${C_0}";; 1) printf '%s' "${C_DIM}não instalado${C_0}";; *) printf '%s' "${C_Y}parcial${C_0}";; esac
}
# Lista do que o usuário escolheu instalar (sobrevive a atualizações que apagam os patches)
state_has() { grep -qx "$1" "$STATE_FILE" 2>/dev/null; }
state_add() { mkdir -p "$STATE_DIR"; state_has "$1" || echo "$1" >> "$STATE_FILE"; }
state_del() {
    if [ -f "$STATE_FILE" ]; then
        grep -vx "$1" "$STATE_FILE" > "$STATE_FILE.tmp" || true
        mv "$STATE_FILE.tmp" "$STATE_FILE"
    fi
    return 0
}

# Módulos com código que ainda não rodou numa impressão real (ver o "Estado" de cada doc).
# O setup não os instala por padrão; 'install <módulo>' instala normalmente.
EXPERIMENTAL=(runout eject flowguard fluidd nivelar)
is_experimental() { local m; for m in "${EXPERIMENTAL[@]}"; do [ "$m" = "$1" ] && return 0; done; return 1; }

valid_module() { local m; for m in "${MODULES[@]}"; do [ "$m" = "$1" ] && return 0; done; return 1; }

# --- pré-requisitos -----------------------------------------------------------------
# Para qualquer comando que muda a impressora.
require_safe() {
    [ "$(id -u)" -ne 0 ] || die "não rode como root nem com sudo: rode como '$EXPECT_USER' (o script pede o sudo quando precisa)."
    [ "$(id -un)" = "$EXPECT_USER" ] || die "rode como o usuário '$EXPECT_USER' (agora: $(id -un))."
    case $(layout) in
        qidi) die "firmware com layout 'qidi' (1.1.2 ou mais novo). O Ultima-Q2 é só para a 1.1.1: ver docs/1-downgrade/01-por-que-1.1.1.md e docs/1-downgrade/02-downgrade-linux.md." ;;
        unknown) die "não achei $CFG_DIR: isto não parece uma QIDI Q2 com firmware 1.1.1." ;;
    esac
    fw_is_111 || warn "não confirmei a 1.1.1 em $ISO_FILE (sigo, mas confira na tela: Configurações → Sistema)."
    if is_busy; then die "$(busy_msg)"; fi
    command -v python3 >/dev/null || die "python3 não encontrado."
}
require_hh() {
    [ -f "$HH_DIR/mmu.py" ] || die "Happy Hare não encontrado em $HH_DIR. Instale o AIO primeiro (opção 'aio' / docs/2-instalador/03-aio-superuser.md)."
    [ "$(hh_version)" = "3.42" ] || die "Happy Hare $(hh_version) em $HH_DIR; os patches foram feitos para o 3.42 (fork BunnyBox do AIO RC3.04)."
}

# --- backup ---------------------------------------------------------------------------
do_backup() {
    local why=${1:-manual} f
    mkdir -p "$BACKUP_DIR"
    f="$BACKUP_DIR/backup-$STAMP-$why.tar.gz"
    [ -f "$f" ] && { dim "backup desta execução já existe: $f"; return 0; }
    local items=()
    for p in printer_data/config Happy-Hare/extras/mmu klipper/klippy/extras/virtual_sdcard.py \
             klipper/klippy/extras/bb_rfid.py klipper/klippy/extras/bb_rfid_formats.py .ultima-q2; do
        [ -e "$HOME/$p" ] && items+=("$p")
    done
    [ "${#items[@]}" -gt 0 ] || { warn "nada para copiar no backup"; return 0; }
    tar -czf "$f" -C "$HOME" --exclude='printer_data/config/printer-2*.cfg' --exclude="*.bak" --exclude="__pycache__" "${items[@]}" 2>/dev/null \
        || die "o backup falhou ($f); nada foi alterado."
    ok "backup: $f ($(du -h "$f" | cut -f1))"
    # mantém só os $KEEP_BACKUPS mais recentes criados por este instalador (backup-*.tar.gz em $BACKUP_DIR)
    local list o; mapfile -t list < <(list_backups)
    if [ "${#list[@]}" -gt "$KEEP_BACKUPS" ]; then
        for o in "${list[@]:$KEEP_BACKUPS}"; do
            case $o in "$BACKUP_DIR"/backup-*.tar.gz) rm -f -- "$o"; dim "backup antigo removido: $(basename "$o")" ;; esac
        done
    fi
}

cmd_restore() {
    require_safe
    local f=${1:-}
    if [ -z "$f" ]; then
        local list; mapfile -t list < <(list_backups)
        [ "${#list[@]}" -gt 0 ] || die "nenhum backup em $BACKUP_DIR."
        step "Backups disponíveis (mais recente primeiro)"
        local i=1
        for b in "${list[@]}"; do say "  $i) $(basename "$b")  $(du -h "$b" | cut -f1)"; i=$((i+1)); done
        [ -t 0 ] || die "passe o arquivo: ultima.sh restore <arquivo>"
        local n; read -r -p "Número do backup (Enter cancela): " n
        [[ "$n" =~ ^[0-9]+$ ]] && [ "$n" -ge 1 ] && [ "$n" -le "${#list[@]}" ] || { info "cancelado"; return 0; }
        f=${list[$((n-1))]}
    fi
    [ -f "$f" ] || die "não achei $f"
    step "Restaurar $(basename "$f")"
    say "Isto sobrescreve as configs, o código do Happy Hare (extras/mmu) e os arquivos do Klipper que estão no backup."
    ask "Restaurar?" n || { info "cancelado"; return 0; }
    STAMP="$(date +%Y%m%d-%H%M%S)"
    do_backup pre-restore
    tar -xzf "$f" -C "$HOME" || die "a restauração falhou no meio; o backup de agora está em $BACKUP_DIR."
    ok "restaurado"
    NEED_KLIPPER=1; NEED_MOONRAKER=1; CHANGED=1
}

# --- instalação / remoção de módulos ------------------------------------------------------
install_module() {
    local m=$1 rc=0
    step "Instalar: $(mod_title "$m")"
    case $m in
        core)
            require_hh
            run bash "$REPO_DIR/scripts/apply_patches.sh" || rc=$?
            NEED_KLIPPER=1 ;;
        rfid)
            require_hh
            run bash "$REPO_DIR/scripts/install_rfid.sh" || rc=$?
            if [ "$rc" -eq 0 ]; then
                if url=$(python3 "$REPO_DIR/rfid/rfid_config.py" spoolman-url 2>/dev/null); then
                    run python3 "$REPO_DIR/rfid/rfid_config.py" set-spoolman "$url" || rc=$?
                elif grep -q '<IP_DO_SPOOLMAN>' "$CFG_DIR/bb_rfid.cfg" 2>/dev/null; then
                    warn "o RFID precisa do Spoolman, que não está configurado: rode 'ultima.sh spoolman http://<IP>:7912' e depois 'ultima.sh install rfid' de novo."
                fi
            fi
            NEED_KLIPPER=1 ;;
        runout)
            require_hh
            run bash "$REPO_DIR/scripts/install_runout.sh" || rc=$?
            NEED_KLIPPER=1 ;;
        printstart)
            [ -f "$CFG_DIR/gcode_macro.cfg" ] || die "não achei $CFG_DIR/gcode_macro.cfg (o AIO foi instalado?)."
            run bash "$REPO_DIR/scripts/install_printstart.sh" || rc=$?
            NEED_FIRMWARE=1 ;;
        orcatemp)
            require_hh
            run bash "$REPO_DIR/scripts/install_orcatemp.sh" || rc=$?
            NEED_KLIPPER=1 ;;
        eject)
            require_hh
            run bash "$REPO_DIR/scripts/install_eject.sh" || rc=$?
            NEED_KLIPPER=1 ;;
        flowguard)
            require_hh
            run bash "$REPO_DIR/scripts/install_flowguard.sh" || rc=$?
            NEED_KLIPPER=1 ;;
        fluidd)
            # não mexe no Klipper nem no Moonraker: só arquivos estáticos + um site no nginx
            run bash "$REPO_DIR/scripts/install_fluidd.sh" || rc=$? ;;
        nivelar)
            run bash "$REPO_DIR/scripts/install_nivelar.sh" || rc=$?
            NEED_FIRMWARE=1 ;;
    esac
    CHANGED=1
    local st=0; mod_state "$m" || st=$?
    if [ "$rc" -eq 0 ] && [ "$st" -eq 0 ]; then
        state_add "$m"; ok "$(mod_title "$m"): instalado"
        return 0
    fi
    bad "$(mod_title "$m"): não ficou completo (código $rc). Veja as mensagens acima e $(mod_doc "$m")."
    return 1
}

revert_module() {
    local m=$1 rc=0
    step "Remover: $(mod_title "$m")"
    case $m in
        core)
            warn "os patches A, B e C não têm remoção: sem eles o MMU_SENSORS derruba o Klipper e o Orca não imprime."
            dim "Para voltar ao código original: reinstale o AIO, ou use 'ultima.sh restore'."
            return 1 ;;
        rfid)
            mkdir -p "$BACKUP_DIR"
            run python3 "$REPO_DIR/rfid/rfid_config.py" revert "$BACKUP_DIR/rfid-removido-$STAMP" || rc=$?
            NEED_KLIPPER=1 ;;
        runout)
            run python3 "$REPO_DIR/runout/install_runout.py" --revert || rc=$?
            NEED_KLIPPER=1 ;;
        printstart)
            run bash "$REPO_DIR/scripts/install_printstart.sh" --revert || rc=$?
            NEED_FIRMWARE=1 ;;
        orcatemp)
            run bash "$REPO_DIR/scripts/install_orcatemp.sh" --revert || rc=$?
            NEED_KLIPPER=1 ;;
        eject)
            run bash "$REPO_DIR/scripts/install_eject.sh" --revert || rc=$?
            NEED_KLIPPER=1 ;;
        flowguard)
            run bash "$REPO_DIR/scripts/install_flowguard.sh" --revert || rc=$?
            NEED_KLIPPER=1 ;;
        fluidd)
            run bash "$REPO_DIR/scripts/install_fluidd.sh" --revert || rc=$? ;;
        nivelar)
            run bash "$REPO_DIR/scripts/install_nivelar.sh" --revert || rc=$?
            NEED_FIRMWARE=1 ;;
    esac
    CHANGED=1
    local st=0; mod_state "$m" || st=$?
    if [ "$rc" -eq 0 ] && [ "$st" -eq 1 ]; then
        state_del "$m"; ok "$(mod_title "$m"): removido"
        return 0
    fi
    bad "remoção incompleta (código $rc). Veja as mensagens acima; 'ultima.sh restore' volta um backup inteiro."
    return 1
}

# Transforma "recommended"/"all" em nomes, na ordem canônica, sem repetir. Preenche SELECTED.
# Sem Spoolman ('spoolman off'), "all" deixa o rfid de fora e "rfid" explícito é recusado.
SELECTED=()
SELECT_FOR=install     # install | revert (remover o rfid continua possível sem Spoolman)
select_modules() {
    local out=() a
    SELECTED=()
    for a in "$@"; do
        case $a in
            recommended|recomendado) out+=("${RECOMMENDED[@]}") ;;
            all|tudo)
                local b
                for b in "${MODULES[@]}"; do
                    if [ "$b" = rfid ] && [ "$SELECT_FOR" = install ] && spoolman_off; then
                        info "rfid fica de fora: você escolheu não usar o Spoolman ('ultima.sh spoolman URL' para ativar)"
                        continue
                    fi
                    out+=("$b")
                done ;;
            *)
                valid_module "$a" || die "módulo desconhecido: '$a' (use: ${MODULES[*]}, recommended, all)"
                if [ "$a" = rfid ] && [ "$SELECT_FOR" = install ] && spoolman_off; then
                    die "o RFID identifica o spool no Spoolman, e você escolheu não usar o Spoolman. Configure-o antes ('ultima.sh spoolman http://<IP>:7912'). Nada foi alterado."
                fi
                out+=("$a") ;;
        esac
    done
    # sem repetição, na ordem canônica
    local m
    for m in "${MODULES[@]}"; do
        for a in "${out[@]}"; do
            if [ "$a" = "$m" ]; then SELECTED+=("$m"); break; fi
        done
    done
    return 0
}

# Pré-requisitos de todos os módulos escolhidos, antes de mexer em qualquer coisa
preflight_modules() {
    local m f bad_files=()
    local targets=("$CFG_DIR/printer.cfg" "$CFG_DIR")
    for m in "$@"; do
        case $m in
            core) targets+=("$HH_DIR/mmu.py" "$HH_DIR/mmu_sensor_manager.py" "$KL_DIR/virtual_sdcard.py") ;;
            rfid) targets+=("$KL_DIR") ;;
            runout) targets+=("$HH_DIR/mmu.py" "$CFG_DIR/mmu/base/mmu_parameters.cfg" "$CFG_DIR/mmu") ;;
            printstart) targets+=("$CFG_DIR/gcode_macro.cfg") ;;
            orcatemp) targets+=("$HH_DIR/mmu.py" "$HH_DIR" "$CFG_DIR/mmu/base/mmu_parameters.cfg") ;;
            eject) targets+=("$HH_DIR/mmu.py" "$HH_DIR") ;;
            flowguard) targets+=("$HH_DIR/mmu_sync_controller.py" "$HH_DIR") ;;
        esac
    done
    for f in "${targets[@]}"; do
        [ -e "$f" ] && [ ! -w "$f" ] && bad_files+=("$f")
    done
    if [ "${#bad_files[@]}" -gt 0 ]; then
        for f in "${bad_files[@]}"; do bad "sem permissão de escrita: $f ($(stat -c '%U:%G %a' "$f"))"; done
        die "corrija o dono/permissão (ex.: sudo chown $EXPECT_USER:$EXPECT_USER <arquivo>) e rode de novo. Nada foi alterado."
    fi
    for m in "$@"; do
        case $m in
            core|rfid|runout|orcatemp|eject|flowguard) require_hh ;;
            printstart)
                if ! grep -qs '^\[gcode_macro G29\]' "$CFG_DIR/gcode_macro.cfg"; then
                    die "não achei o [gcode_macro G29] do AIO em $CFG_DIR/gcode_macro.cfg (o AIO foi instalado?)."
                fi ;;
            nivelar)
                grep -qs '^\[screws_tilt_adjust\]' "$CFG_DIR/printer.cfg" \
                    || die "não achei [screws_tilt_adjust] em $CFG_DIR/printer.cfg (o printer.cfg do AIO tem)." ;;
        esac
    done
}

cmd_install() {
    [ "$#" -gt 0 ] || die "diga o que instalar: ${MODULES[*]}, recommended ou all"
    select_modules "$@"; local mods=("${SELECTED[@]}")
    require_safe
    preflight_modules "${mods[@]}"
    step "Plano"
    local m; for m in "${mods[@]}"; do
        say "  - $(mod_title "$m")  [$(mod_state_label "$m")]"
        if is_experimental "$m"; then warn "experimental: ainda não rodou numa impressão real ($(mod_doc "$m"))"; fi
    done
    if [ "${PLAN_CONFIRMED:-0}" -ne 1 ]; then ask "Continuar?" s || { info "cancelado"; return 0; }; fi
    do_backup install
    local fails=0
    for m in "${mods[@]}"; do install_module "$m" || fails=$((fails+1)); done
    [ "$fails" -eq 0 ] || warn "$fails módulo(s) com problema."
}

cmd_revert() {
    [ "$#" -gt 0 ] || die "diga o que remover: rfid, runout, printstart, orcatemp, eject, flowguard, fluidd, nivelar"
    SELECT_FOR=revert; select_modules "$@"; SELECT_FOR=install; local mods=("${SELECTED[@]}")
    require_safe
    step "Plano"
    local m; for m in "${mods[@]}"; do say "  - remover $(mod_title "$m")  [$(mod_state_label "$m")]"; done
    ask "Continuar?" n || { info "cancelado"; return 0; }
    do_backup revert
    # remove na ordem inversa da instalação
    local i
    for (( i=${#mods[@]}-1; i>=0; i-- )); do revert_module "${mods[$i]}" || true; done
}

cmd_reapply() {
    require_safe
    local mods=() m
    for m in "${MODULES[@]}"; do
        local st=0; mod_state "$m" || st=$?
        if state_has "$m" || [ "$st" -ne 1 ]; then mods+=("$m"); fi
    done
    [ "${#mods[@]}" -gt 0 ] || { info "nada instalado para reaplicar. Use 'install'."; return 0; }
    preflight_modules "${mods[@]}"
    step "Reaplicar o que estava instalado"
    for m in "${mods[@]}"; do say "  - $(mod_title "$m")  [$(mod_state_label "$m")]"; done
    ask "Continuar?" s || { info "cancelado"; return 0; }
    do_backup reapply
    local fail=0
    for m in "${mods[@]}"; do install_module "$m" || fail=1; done
    [ "$fail" -eq 1 ] || applied_set
}

# --- atualização: só o que mudou ------------------------------------------------------------
# ~/.ultima-q2/applied guarda o commit do Ultima-Q2 cujos módulos estão na impressora. O 'update'
# compara esse commit com o novo e mexe só nos módulos cujos arquivos mudaram. Assim um 'git pull'
# feito à mão ou um bootstrap rodado de novo também são cobertos no próximo 'update'.
APPLIED_FILE="$STATE_DIR/applied"
applied_get() {
    local c; c=$(head -1 "$APPLIED_FILE" 2>/dev/null || true)
    [ -n "$c" ] && git -C "$REPO_DIR" cat-file -e "$c^{commit}" 2>/dev/null && echo "$c"
    return 0
}
applied_set() {
    local c; c=$(git -C "$REPO_DIR" rev-parse HEAD 2>/dev/null) || return 0
    mkdir -p "$STATE_DIR"; echo "$c" > "$APPLIED_FILE"
}

# arquivos do repositório -> módulo que os instala (um por linha, sem repetir)
mods_for_files() {
    local f
    while IFS= read -r f; do
        case $f in
            scripts/apply_patches.sh) echo core ;;
            rfid/*|scripts/install_rfid.sh) echo rfid ;;
            runout/*|scripts/install_runout.sh) echo runout ;;
            printstart/*|scripts/install_printstart.sh) echo printstart ;;
            orcatemp/*|scripts/install_orcatemp.sh) echo orcatemp ;;
            eject/*|scripts/install_eject.sh) echo eject ;;
            flowguard/*|scripts/install_flowguard.sh) echo flowguard ;;
            scripts/install_fluidd.sh) echo fluidd ;;
            nivelar/*|scripts/install_nivelar.sh) echo nivelar ;;
        esac
    done | sort -u
}
mod_installed() { local st=0; mod_state "$1" || st=$?; state_has "$1" || [ "$st" -ne 1 ]; }

# Tira só o código Python que um patch pôs no Happy Hare, com os scripts de uma árvore (a versão
# anterior ou a atual). Só o código: parâmetros do mmu_parameters.cfg, includes e opções
# gravadas ficam, e a reinstalação reaproveita o que já existe.
revert_from() {
    local m=$1 src=$2
    case $m in
        runout)   run python3 "$src/runout/hh_runout_remaining.py" --revert ;;
        orcatemp) run python3 "$src/orcatemp/hh_orca_temp.py" --revert ;;
        eject)    run python3 "$src/eject/hh_eject_free_gate.py" --revert ;;
        flowguard)
            # versões anteriores à 1.10.0 não têm o patch H: nada a tirar
            [ -f "$src/flowguard/hh_flowguard_arming.py" ] || return 0
            run python3 "$src/flowguard/hh_flowguard_arming.py" --revert ;;
        *) return 0 ;;
    esac
}

# Atualiza um módulo instalado. Os patches D, F e G só entram no mmu.py onde não há código deles
# (marcadores), então código novo exige tirar o antigo antes: com os scripts da versão anterior
# (que conhecem o código instalado) e, se falharem, com os da nova. core, rfid, printstart (E) e
# fluidd se atualizam reinstalando: cópia de arquivos e edições que reconhecem o que já foi feito.
refresh_module() {
    local m=$1 old=$2
    case $m in
        runout|orcatemp|eject|flowguard)
            step "Atualizar: $(mod_title "$m")"
            dim "tirando o código da versão anterior antes de pôr o novo"
            if [ -n "$old" ] && [ -d "$old" ] && revert_from "$m" "$old"; then
                ok "código anterior removido"
            elif revert_from "$m" "$REPO_DIR"; then
                ok "código anterior removido (com os scripts da versão nova)"
            else
                bad "$(mod_title "$m"): não consegui tirar o código anterior; o módulo ficou como estava. Veja $(mod_doc "$m")."
                return 1
            fi
            CHANGED=1 ;;
    esac
    install_module "$m"
}

cmd_update() {
    require_safe
    local check=0
    [ "${1:-}" = "--check" ] && check=1
    step "Atualizar o Ultima-Q2"
    git -C "$REPO_DIR" rev-parse --git-dir >/dev/null 2>&1 \
        || die "$REPO_DIR não é um clone git (copiado por scp?). Rode o bootstrap de novo (README), ele troca a cópia por um clone."
    [ -z "$(git -C "$REPO_DIR" status --porcelain)" ] \
        || die "há mudanças locais em $REPO_DIR (git status). Guarde ou descarte antes de atualizar."
    local branch; branch=$(git -C "$REPO_DIR" rev-parse --abbrev-ref HEAD)
    [ "$branch" != HEAD ] || die "o clone não está em uma branch (detached HEAD): git -C $REPO_DIR checkout main"
    local remote="origin/$branch"
    run git -C "$REPO_DIR" fetch --depth 50 origin "+refs/heads/$branch:refs/remotes/$remote" \
        || die "git fetch falhou (sem acesso ao GitHub? a branch '$branch' existe no GitHub?)."
    local head new base
    head=$(git -C "$REPO_DIR" rev-parse HEAD)
    new=$(git -C "$REPO_DIR" rev-parse "$remote")
    base=$(applied_get); base=${base:-$head}

    if [ "$head" != "$new" ]; then
        say "  Commits novos em $branch:"
        git -C "$REPO_DIR" log --oneline "$head..$new" 2>/dev/null | head -20 | sed 's/^/    /' \
            || say "    (histórico raso: $(git -C "$REPO_DIR" rev-parse --short "$head") -> $(git -C "$REPO_DIR" rev-parse --short "$new"))"
    fi
    local files; files=$(git -C "$REPO_DIR" diff --name-only "$base" "$new" 2>/dev/null || true)
    if [ "$check" -eq 1 ]; then
        if [ -z "$files" ]; then ok "nada a atualizar ($branch, $(git -C "$REPO_DIR" rev-parse --short "$new"))"; return 0; fi
        say "  Arquivos que mudaram desde o que está instalado na impressora:"
        printf '%s\n' "$files" | sed 's/^/    /'
        local mm; mm=$(printf '%s\n' "$files" | mods_for_files | tr '\n' ' ')
        say "  Módulos afetados: ${mm:-nenhum (só instalador/docs)}"
        dim "nada foi alterado ('--check'). Para aplicar: ultima.sh update"
        return 0
    fi

    if [ "$head" != "$new" ]; then
        if git -C "$REPO_DIR" merge-base --is-ancestor "$head" "$new" 2>/dev/null; then
            run git -C "$REPO_DIR" merge --ff-only "$remote" || die "git merge falhou."
        elif git -C "$REPO_DIR" merge-base --is-ancestor "$new" "$head" 2>/dev/null; then
            info "o clone local está à frente do GitHub; nada a baixar"
        else
            warn "o histórico local e o do GitHub não se ligam (clone raso ou branch trocada)."
            ask "Alinhar $REPO_DIR com o GitHub ($remote)? Não há mudanças locais a perder." s || { info "cancelado"; return 0; }
            run git -C "$REPO_DIR" reset --hard "$remote" || die "git reset falhou."
        fi
        git -C "$REPO_DIR" branch --set-upstream-to="$remote" >/dev/null 2>&1 || true
        ok "Ultima-Q2: $(git -C "$REPO_DIR" rev-parse --short "$head") -> $(git -C "$REPO_DIR" rev-parse --short HEAD)"
    fi
    if [ "$base" = "$(git -C "$REPO_DIR" rev-parse HEAD)" ]; then
        ok "a impressora já está com a versão $(git -C "$REPO_DIR" rev-parse --short HEAD); nada a aplicar"
        return 0
    fi
    dim "aplicando com o instalador novo"
    exec "$REPO_DIR/ultima.sh" _apply-update "$base" "$([ "$ASSUME_YES" -eq 1 ] && echo --yes || echo --)" \
        "$([ "$NO_RESTART" -eq 1 ] && echo --no-restart || echo --)" \
        "$([ "$FORCE" -eq 1 ] && echo --force || echo --)"
}

# Chamado pelo 'update' depois do git: aplica só os módulos cujos arquivos mudaram desde BASE.
cmd_apply_update() {
    require_safe
    local base=${1:-} files known=1
    if [ -n "$base" ] && git -C "$REPO_DIR" cat-file -e "$base^{commit}" 2>/dev/null; then
        files=$(git -C "$REPO_DIR" diff --name-only "$base" HEAD)
    else
        known=0; files=""
    fi
    step "Aplicar a atualização ($( [ "$known" -eq 1 ] && git -C "$REPO_DIR" rev-parse --short "$base" || echo '?') -> $(git -C "$REPO_DIR" rev-parse --short HEAD))"
    local todo=() avail=() m
    if [ "$known" -eq 0 ]; then
        warn "não sei qual versão está aplicada na impressora: vou atualizar todos os módulos instalados."
        for m in "${MODULES[@]}"; do mod_installed "$m" && todo+=("$m"); done
    else
        local changed; changed=$(printf '%s\n' "$files" | mods_for_files)
        for m in "${MODULES[@]}"; do
            printf '%s\n' "$changed" | grep -qx "$m" || continue
            if mod_installed "$m"; then todo+=("$m"); else avail+=("$m"); fi
        done
        say "  Arquivos que mudaram: $(printf '%s\n' "$files" | grep -c .)"
        printf '%s\n' "$files" | sed 's/^/    /'
    fi
    # avisos sobre o que não é aplicado na impressora
    if printf '%s\n' "$files" | grep -q '^orca/'; then
        info "o preset do OrcaSlicer mudou (pasta orca/): reimporte no PC (docs/3-orcaslicer/01-orcaslicer.md)."
    fi
    if printf '%s\n' "$files" | grep -qx 'rfid/bb_rfid.cfg' && mod_installed rfid; then
        info "rfid/bb_rfid.cfg mudou, mas o seu ~/printer_data/config/bb_rfid.cfg não é sobrescrito (tem o seu Spoolman): compare à mão."
    fi
    local macros_redo=0
    if printf '%s\n' "$files" | grep -qx 'fluidd/macros_layout.json'; then
        if [ "$(cat "$MACROS_FILE" 2>/dev/null)" = on ]; then
            macros_redo=1
            info "a organização das macros mudou: vai ser reaplicada no fim (feche as abas do Fluidd)."
        else
            info "a organização das macros mudou (fluidd/macros_layout.json): para aplicar, rode 'ultima.sh macros'."
        fi
    fi
    if printf '%s\n' "$files" | grep -qE '^third_party/|^scripts/(install_bunnybox\.sh|install_helixscreen\.sh|prepare_aio\.py)$'; then
        info "as versões fixas de terceiros mudaram (third_party/VERSIONS.md). Elas só valem ao rodar 'ultima.sh aio' de novo,"
        info "que reinstala o BunnyBox (a calibração fica); depois, 'ultima.sh reapply'. Nada disso é feito pelo update."
    fi
    if printf '%s\n' "$files" | grep -qx 'scripts/spoolman_config.py' && spoolman_configured; then
        info "a configuração do Spoolman mudou: para aplicar, rode 'ultima.sh spoolman <URL>' de novo."
    fi
    for m in "${avail[@]+"${avail[@]}"}"; do
        info "mudou, mas não está instalado: $(mod_title "$m")  (ultima.sh install $m)"
    done
    for m in "${MODULES[@]}"; do
        if [ "$known" -eq 1 ] && ! printf '%s\n' "${todo[@]+"${todo[@]}"}" | grep -qx "$m" && state_has "$m"; then
            local st=0; mod_state "$m" || st=$?
            [ "$st" -eq 0 ] || warn "$(mod_title "$m") está $(mod_state_label "$m") e não mudou nesta versão: use 'ultima.sh reapply'."
        fi
    done
    if [ "${#todo[@]}" -eq 0 ]; then
        ok "nenhum módulo instalado mudou"
        if [ "$macros_redo" -eq 1 ] && ask "Reaplicar a organização das macros no Fluidd?" s; then
            run python3 "$REPO_DIR/scripts/fluidd_macros.py" || warn "macros: não aplicou (acima); depois: ultima.sh macros"
        fi
        applied_set
        return 0
    fi
    preflight_modules "${todo[@]}"
    say ""
    say "  Módulos a atualizar (só estes; o resto fica como está):"
    for m in "${todo[@]}"; do say "  - $(mod_title "$m")  [$(mod_state_label "$m")]"; done
    ask "Continuar?" s || { info "cancelado (rode 'ultima.sh update' de novo para aplicar)"; return 0; }
    do_backup update
    local old="" fail=0
    if [ "$known" -eq 1 ]; then
        old=$(mktemp -d)
        git -C "$REPO_DIR" archive "$base" | tar -x -C "$old" || { warn "não consegui extrair a versão anterior; uso só a nova"; rm -rf "$old"; old=""; }
    fi
    for m in "${todo[@]}"; do refresh_module "$m" "$old" || fail=1; done
    [ -z "$old" ] || rm -rf "$old"
    if [ "$macros_redo" -eq 1 ]; then
        run python3 "$REPO_DIR/scripts/fluidd_macros.py" || warn "macros: não aplicou (acima); depois: ultima.sh macros"
    fi
    if [ "$fail" -eq 0 ]; then
        applied_set
        ok "atualização aplicada"
    else
        warn "algum módulo não atualizou (acima). O próximo 'ultima.sh update' tenta de novo; para voltar: 'ultima.sh restore'."
    fi
}

# --- base do sistema -----------------------------------------------------------------------
cmd_base() {
    require_safe
    step "Base do sistema (docs/2-instalador/02-base.md)"
    say "  - /etc/apt/sources.list para deb.debian.org (o espelho da QIDI dá 404; Debian 11 fora de suporte)"
    say "  - bloqueio da nuvem/OTA da QIDI no /etc/hosts"
    ask "Continuar? (vai pedir a senha do sudo)" s || { info "cancelado"; return 0; }
    local src=/etc/apt/sources.list tmp
    if grep -qE '^deb http://(deb|archive)\.debian\.org/debian bullseye main' "$src" 2>/dev/null; then
        ok "sources.list já usa o Debian oficial"
    else
        tmp=$(mktemp)
        cat > "$tmp" <<'EOF'
deb http://deb.debian.org/debian bullseye main contrib non-free
deb http://deb.debian.org/debian bullseye-updates main contrib non-free
# deb http://security.debian.org/debian-security bullseye-security main contrib non-free
EOF
        $SUDO cp -p "$src" "$src.ultima-$STAMP.bak"
        $SUDO cp "$tmp" "$src"; rm -f "$tmp"
        ok "sources.list trocado (backup $src.ultima-$STAMP.bak)"
    fi
    if run $SUDO apt-get update; then ok "apt update"; else
        warn "apt update falhou; se for 404 no deb.debian.org, o bullseye foi para o archive.debian.org (docs/2-instalador/02-base.md)."
    fi
    if command -v git >/dev/null; then ok "git presente"; else run $SUDO apt-get install -y git && ok "git instalado"; fi
    local h=/etc/hosts added=0
    for host in api.qidi3dprinter.com download_aws.qidi3dprinter.com us-mqtt.qidimaker.com; do
        if grep -qE "^[0-9.]+[[:space:]]+$host\b" "$h"; then continue; fi
        [ "$added" -eq 0 ] && $SUDO cp -p "$h" "$h.ultima-$STAMP.bak"
        echo "0.0.0.0 $host" | $SUDO tee -a "$h" >/dev/null
        added=1
    done
    if [ "$added" -eq 1 ]; then ok "nuvem da QIDI bloqueada no /etc/hosts (backup $h.ultima-$STAMP.bak)"; else ok "nuvem da QIDI já bloqueada"; fi
    if default_password; then
        warn "o usuário '$EXPECT_USER' ainda usa a senha de fábrica 'makerbase' (pública, e o '$EXPECT_USER' tem sudo)."
        if [ -t 0 ] && [ "$ASSUME_YES" -eq 0 ] && ask "Trocar a senha agora? (vale para o SSH e para o sudo)" s; then
            passwd || warn "a senha não foi trocada; depois: passwd"
        else
            dim "troque com: passwd   (docs/2-instalador/02-base.md)"
        fi
    fi
    CHANGED=1
}

# 0 = a senha do usuário ainda é a de fábrica (makerbase). Lê o hash com o sudo que o 'base' já usa.
default_password() {
    local h
    h=$($SUDO awk -F: -v u="$EXPECT_USER" '$1 == u {print $2}' /etc/shadow 2>/dev/null) || return 1
    [ -n "$h" ] || return 1
    python3 -c 'import crypt, sys; h = sys.argv[1]; sys.exit(0 if crypt.crypt("makerbase", h) == h else 1)' "$h" 2>/dev/null
}

# --- AIO do superuser (cópia fixa em third_party/) -------------------------------------
cmd_aio() {
    require_safe
    local tp="$REPO_DIR/third_party/qidi-q2-superuser/Q2"
    [ -f "$tp/aio_menu.sh" ] || die "falta $tp/aio_menu.sh (o Ultima-Q2 está completo?)."
    step "AIO do Qidi-Q2-superuser (BunnyBox + HelixScreen + Mainsail), versões fixas"
    say "AIO $(grep -m1 -oE "AIO_VERSION='[^']+'" "$tp/aio_menu.sh" | cut -d"'" -f2) (commit cd5bd95), Happy Hare 5bf0cc4, HelixScreen v1.1.2, Mainsail v2.19.0"
    say "Versões e origem de cada uma: third_party/VERSIONS.md"
    say "(AIO de Camden Winder, GPLv3: https://github.com/Camden-Winder/Qidi-Q2-superuser)"
    say ""
    say "${C_BOLD}Antes:${C_0} tire o filamento da box e do hotend (docs/2-instalador/03-aio-superuser.md)."
    say "${C_BOLD}No menu do AIO, nesta ordem:${C_0}"
    say "   1  Install BunnyBox & HelixScreen"
    say "   7  Mainsail (no prompt do ustreamer o autor respondeu N)"
    say "   9  Health Check"
    say "   0  sair - e volte aqui para os patches"
    ask "Abrir o AIO?" s || { info "cancelado"; return 0; }
    do_backup aio
    local d f sc; d=$(mktemp -d /tmp/ultima_aio.XXXXXX)
    f=$(python3 "$REPO_DIR/scripts/prepare_aio.py" "$REPO_DIR" "$d") || die "não consegui preparar o AIO local (veja a mensagem acima)."
    # o AIO troca o printer.cfg inteiro pelo modelo dele: guarda a calibração (bloco SAVE_CONFIG)
    mkdir -p "$STATE_DIR"; sc="$STATE_DIR/save_config-$STAMP.cfg"
    python3 "$REPO_DIR/scripts/save_config_block.py" save "$CFG_DIR/printer.cfg" "$sc" | sed 's/^/  /' || true
    dim "AIO preparado em $d (downloads trocados pelas cópias de third_party/)"
    _log "abrindo o AIO ($f)"
    ULTIMA_HOME="$REPO_DIR" AIO_REPO_REF=main bash "$f" || warn "o AIO terminou com código $? (veja a tela dele)."
    rm -rf "$d"
    step "Depois do AIO"
    python3 "$REPO_DIR/scripts/save_config_block.py" restore "$CFG_DIR/printer.cfg" "$sc" | sed 's/^/  /' \
        || warn "não consegui devolver o bloco SAVE_CONFIG; ele está em $sc e no backup acima."
    cmd_doctor_quiet
    say ""
    say "Próximo passo: ${C_BOLD}./ultima.sh setup${C_0} (continua a instalação guiada) ou ${C_BOLD}./ultima.sh install recommended${C_0}"
    NEED_FIRMWARE=1; CHANGED=1
}

cmd_aio_fix() {
    require_safe
    step "Desfazer prefixos '## AIO_DISABLED: ' (bug do Revert do AIO RC3.04)"
    local files=() f
    for f in "$CFG_DIR/box1.cfg" "$CFG_DIR/KAMP_Settings.cfg"; do
        [ -f "$f" ] && grep -q '^## AIO_DISABLED: ' "$f" && files+=("$f")
    done
    [ "${#files[@]}" -gt 0 ] || { ok "nenhum prefixo encontrado"; return 0; }
    for f in "${files[@]}"; do say "  - $f ($(grep -c '^## AIO_DISABLED: ' "$f") linha(s))"; done
    if [ -f "$HH_DIR/mmu.py" ]; then
        warn "o Happy Hare (BunnyBox) está instalado: esses prefixos foram postos pelo próprio AIO na instalação,"
        warn "porque o Happy Hare registra as mesmas macros. Reativá-las derruba o Klipper com 'already registered'."
        dim "O 'aio-fix' é só para depois do Revert do AIO (opção 5), sem o Happy Hare (docs/2-instalador/03-aio-superuser.md)."
        [ "$FORCE" -eq 1 ] || { info "nada alterado (use --force só se tiver certeza)"; return 0; }
        warn "--force: removendo mesmo assim"
    fi
    ask "Remover os prefixos?" s || return 0
    for f in "${files[@]}"; do cp -p "$f" "$f.aio_disabled.bak"; sed -i 's/^## AIO_DISABLED: //' "$f"; ok "$f"; done
    NEED_FIRMWARE=1; CHANGED=1
}

# Organização das macros no Fluidd (fluidd/macros_layout.json -> banco do Moonraker)
cmd_macros() {
    require_safe
    step "Organizar as macros no Fluidd"
    case "${1:-}" in
        --check) run python3 "$REPO_DIR/scripts/fluidd_macros.py" --check ;;
        --revert)
            [ -n "${2:-}" ] || die "diga o backup: ultima.sh macros --revert ~/ultima-backups/fluidd-macros-AAAAMMDD-HHMMSS.json"
            ask "Restaurar a organização das macros de $2?" s || { info "cancelado"; return 0; }
            run python3 "$REPO_DIR/scripts/fluidd_macros.py" --revert "$2" ;;
        ""|--)
            run python3 "$REPO_DIR/scripts/fluidd_macros.py" --check || die "não consegui montar o plano (acima)."
            ask "Aplicar esta organização no Fluidd (portas 80 e 81)?" s || { info "cancelado"; return 0; }
            run python3 "$REPO_DIR/scripts/fluidd_macros.py" && echo on > "$MACROS_FILE" ;;
        --export)
            run python3 "$REPO_DIR/scripts/fluidd_macros.py" --export "${2:-}" ;;
        *) die "uso: ultima.sh macros [--check | --export [ARQUIVO] | --revert ARQUIVO]" ;;
    esac
}

cmd_spoolman() {
    local url=${1:-}
    case $url in
        off|nao|não|skip|sem) cmd_spoolman_off; return ;;
    esac
    require_safe
    if [ -z "$url" ]; then
        [ -t 0 ] || die "uso: ultima.sh spoolman http://<IP_DO_SPOOLMAN>:7912   |   ultima.sh spoolman off"
        step "Spoolman (opcional) - agora: $(spoolman_label)"
        say "  O Spoolman controla quantidade, cor e material de cada spool e desconta o consumo."
        say "  A impressora funciona sem ele; só o módulo RFID depende dele."
        say "  1) Configurar / trocar o endereço do Spoolman"
        say "  2) Não uso o Spoolman (pular esta parte)"
        say "  0) voltar"
        local c; read -r -p "> " c || return 0
        case $c in
            1) ;;
            2) cmd_spoolman_off; return ;;
            *) return 0 ;;
        esac
        url=$(python3 "$REPO_DIR/rfid/rfid_config.py" spoolman-url 2>/dev/null || true)
        read -r -p "URL do Spoolman [${url:-http://<IP>:7912}]: " u; url=${u:-$url}
    fi
    [ -n "$url" ] || die "sem URL."
    url=${url%/}
    [[ "$url" =~ ^https?://[^[:space:]/]+(:[0-9]+)?$ ]] || die "endereço inválido: '$url' (esperado: http://<IP_DO_SPOOLMAN>:7912). Nada foi alterado."
    step "Spoolman: $url"
    if curl -s -m 4 "$url/api/v1/health" >/dev/null 2>&1; then ok "Spoolman responde"; else warn "o Spoolman não respondeu em $url/api/v1/health (sigo; confira o endereço)."; fi
    do_backup spoolman
    run python3 "$REPO_DIR/scripts/spoolman_config.py" "$url" || die "falhou; nada além do que aparece acima foi alterado."
    rm -f "$SPOOLMAN_FILE"
    # endereço escolhido explicitamente: o RFID passa a usar o mesmo
    if [ -f "$CFG_DIR/bb_rfid.cfg" ]; then run python3 "$REPO_DIR/rfid/rfid_config.py" set-spoolman "$url" --force || true; fi
    NEED_MOONRAKER=1; NEED_KLIPPER=1; CHANGED=1
}

# Registra que o usuário não usa o Spoolman. Não mexe em nada, a não ser que já
# exista configuração de Spoolman e o usuário peça para removê-la.
cmd_spoolman_off() {
    require_safe
    step "Spoolman: não usado"
    mkdir -p "$STATE_DIR"; echo off > "$SPOOLMAN_FILE"
    ok "registrado: o instalador não vai mais pedir o Spoolman nem acusar a falta dele"
    local st=0; mod_state rfid || st=$?
    if [ "$st" -ne 1 ]; then
        warn "o módulo RFID está instalado e depende do Spoolman: sem ele, as tags são lidas mas nenhum spool é atribuído."
        dim "Para tirar: 'ultima.sh revert rfid'."
    fi
    if spoolman_configured; then
        info "a impressora tem o Spoolman configurado ($(python3 "$REPO_DIR/rfid/rfid_config.py" spoolman-url 2>/dev/null))."
        if ask "Remover essa configuração ([spoolman] do moonraker.conf e spoolman_support: off)?" n; then
            do_backup spoolman-off
            run python3 "$REPO_DIR/scripts/spoolman_config.py" --remove || die "falhou; nada além do que aparece acima foi alterado."
            NEED_MOONRAKER=1; NEED_KLIPPER=1; CHANGED=1
        else
            dim "configuração mantida (só o registro mudou)."
        fi
    fi
    dim "Para voltar a usar: 'ultima.sh spoolman http://<IP>:7912' (menu 6)."
}

# --- diagnóstico ---------------------------------------------------------------------------------
cmd_doctor() {
    step "Diagnóstico (somente leitura)"
    local u; u=$(id -un)
    if [ "$(id -u)" -eq 0 ]; then bad "rodando como root: rode como '$EXPECT_USER'"; elif [ "$u" = "$EXPECT_USER" ]; then ok "usuário $u"; else bad "usuário $u (esperado: $EXPECT_USER)"; fi
    case $(layout) in
        legacy_mks) ok "layout legacy_mks (firmware 1.1.1)" ;;
        qidi) bad "layout 'qidi' (firmware 1.1.2+): fora do escopo; ver docs/1-downgrade/01-por-que-1.1.1.md" ;;
        *) bad "não achei $CFG_DIR" ;;
    esac
    if fw_is_111; then ok "1.1.1 registrada em $(basename "$ISO_FILE")"; else warn "1.1.1 não encontrada em $ISO_FILE (confira na tela)"; fi
    cmd_doctor_quiet
    local free; free=$(df -Pm "$HOME" | awk 'NR==2{print $4}')
    if [ "${free:-0}" -ge 200 ]; then ok "espaço livre: ${free} MB"; else warn "pouco espaço livre: ${free} MB"; fi
    if curl -s -m 4 -o /dev/null https://raw.githubusercontent.com 2>/dev/null; then ok "acesso ao GitHub (para 'aio' e 'update')"; else warn "sem acesso ao GitHub: 'aio' e 'update' não vão funcionar (libere no roteador enquanto instala)"; fi
    if git -C "$REPO_DIR" rev-parse --git-dir >/dev/null 2>&1; then
        ok "Ultima-Q2 $ULTIMA_VERSION em $REPO_DIR ($(git -C "$REPO_DIR" rev-parse --short HEAD))"
    else
        ok "Ultima-Q2 $ULTIMA_VERSION em $REPO_DIR (cópia sem git)"
    fi
}
cmd_doctor_quiet() {
    local ks ps; ks=$(klipper_state); ps=$(print_state)
    if [ "$ks" = ready ]; then ok "Klipper: ready"; else warn "Klipper: $ks"; fi
    case $ps in printing|paused) warn "impressora: $ps (nada será alterado enquanto isso)";; *) ok "impressora: $ps";; esac
    if [ -f "$HH_DIR/mmu.py" ]; then
        if [ "$(hh_version)" = "3.42" ]; then ok "Happy Hare 3.42 (BunnyBox)"; else warn "Happy Hare $(hh_version): os patches são para o 3.42"; fi
    else
        warn "Happy Hare não instalado (rode 'aio')"
    fi
    local p="$CFG_DIR/mmu/base/mmu_parameters.cfg"
    if [ -f "$p" ]; then
        if grep -qE '^gate_homing_endstop\s*:\s*mmu_gate' "$p"; then ok "gate_homing_endstop: mmu_gate"; else warn "gate_homing_endstop não é mmu_gate (docs/2-instalador/03-aio-superuser.md)"; fi
        local ss; ss=$(grep -m1 -oE '^spoolman_support\s*:\s*\w+' "$p" | awk -F: '{gsub(/ /,"",$2);print $2}')
        if spoolman_configured; then
            if [ "$ss" = push ]; then ok "Spoolman: $(spoolman_label), spoolman_support: push"
            else warn "Spoolman configurado, mas spoolman_support: ${ss:-?} (rode 'spoolman <URL>' de novo)"; fi
        elif spoolman_off; then
            ok "Spoolman: não usado (opcional; 'spoolman <URL>' para ativar)"
        else
            dim "Spoolman: não configurado (opcional). 'spoolman <URL>' para usar, 'spoolman off' para não ser mais lembrado."
        fi
    fi
    if grep -qs '^## AIO_DISABLED: ' "$CFG_DIR/box1.cfg" "$CFG_DIR/KAMP_Settings.cfg"; then
        # Com o BunnyBox instalado, o próprio AIO comenta de propósito as macros que o Happy Hare
        # também registra (T0-T3, UNLOAD_T0-T3, BED_MESH_CALIBRATE duplicado): é o esperado.
        # Só depois de um Revert (sem Happy Hare) os prefixos sobram e precisam do 'aio-fix'.
        if [ -f "$HH_DIR/mmu.py" ]; then
            dim "macros duplicadas desativadas pelo AIO ('## AIO_DISABLED: '): normal com o BunnyBox, não rode 'aio-fix'"
        else
            warn "há linhas '## AIO_DISABLED: ' sem o Happy Hare instalado (sobra do Revert: rode 'aio-fix')"
        fi
    fi
    if grep -qs '^\[update_manager happy-hare\]' "$CFG_DIR/moonraker.conf"; then
        warn "o Fluidd/Mainsail oferece atualizar o Happy Hare: NÃO atualize (troca o fork BunnyBox e apaga os patches)"
    fi
}

# --- status ------------------------------------------------------------------------------------------
cmd_status() {
    step "Ultima-Q2 $ULTIMA_VERSION"
    say "  Klipper: $(klipper_state)   Impressora: $(print_state)   Happy Hare: $(hh_version || true)"
    say "  Spoolman: $(spoolman_label)"
    step "Módulos"
    local m mark
    for m in "${MODULES[@]}"; do
        mark=" "; state_has "$m" && mark="*"
        printf -v line '  %-11s %s %-24s %s' "$m" "$mark" "$(mod_state_label "$m")" "$(mod_title "$m")"
        say "$line"
    done
    dim "* = escolhido por você (é o que 'reapply' reinstala depois de uma atualização)"
    local s; s=$(grep -E '^ultima_(mesh|unload)|^mmu_ultima_orca_gate_temp' "$CFG_DIR/saved_variables.cfg" 2>/dev/null | tr '\n' ' ' || true)
    [ -n "$s" ] && dim "opções gravadas: $s"
    step "Serviços e gates"
    bash "$REPO_DIR/scripts/check.sh" 2>/dev/null | sed -n '/^Services/,$p' | tail -n +2 | while IFS= read -r l; do say "$l"; done || true
}

# --- reinício --------------------------------------------------------------------------------------
wait_ready() {
    local i
    for i in $(seq 1 45); do
        [ "$(klipper_state)" = ready ] && { ok "Klipper: ready"; return 0; }
        sleep 2
    done
    warn "o Klipper não ficou 'ready' em 90 s: veja o Fluidd/Mainsail e ~/printer_data/logs/klippy.log"
    return 1
}

finish() {
    [ "$CHANGED" -eq 1 ] || return 0
    local what=""
    [ "$NEED_MOONRAKER" -eq 1 ] && what="Moonraker + "
    if [ "$NEED_KLIPPER" -eq 1 ]; then what="${what}Klipper (serviço)"
    elif [ "$NEED_FIRMWARE" -eq 1 ]; then what="${what}Klipper (FIRMWARE_RESTART)"
    else what=${what% + }; fi
    [ -n "$what" ] || return 0
    step "Reinício necessário: $what"
    if [ "$NO_RESTART" -eq 1 ]; then dim "--no-restart: reinicie você mesmo."; return 0; fi
    if is_busy; then warn "$(busy_msg) Não vou reiniciar agora."; return 0; fi
    ask "Reiniciar agora?" s || { dim "reinicie antes de imprimir."; return 0; }
    if [ "$NEED_MOONRAKER" -eq 1 ]; then run $SUDO systemctl restart moonraker || warn "falhou o restart do Moonraker"; sleep 3; fi
    if [ "$NEED_KLIPPER" -eq 1 ]; then
        run $SUDO systemctl restart klipper || { warn "falhou o restart do Klipper"; return 0; }
    else
        curl -s -m 5 -X POST "$MOONRAKER/printer/firmware_restart" >/dev/null || warn "falhou o FIRMWARE_RESTART pela API"
    fi
    wait_ready || true
}

# --- instalação guiada ---------------------------------------------------------------------------------
# Tudo na ordem do PASSO-A-PASSO (parte 2), num comando só. Retomável: cada passo confere se já
# foi feito e pula. Para na calibração (manual); rodar 'setup' de novo continua dali.
CALIB_FILE="$STATE_DIR/calibrated"
base_done() {
    grep -qE '^deb http://(deb|archive)\.debian\.org/debian bullseye main' /etc/apt/sources.list 2>/dev/null \
        && command -v git >/dev/null \
        && grep -qE '^[0-9.]+[[:space:]]+api\.qidi3dprinter\.com\b' /etc/hosts 2>/dev/null
}
setup_restart() { finish; NEED_KLIPPER=0; NEED_FIRMWARE=0; NEED_MOONRAKER=0; CHANGED=0; }
setup_title() { step "Instalação guiada - passo $1 de 8: $2"; }
cmd_setup() {
    [ -t 0 ] || [ "$ASSUME_YES" -eq 1 ] || die "a instalação guiada precisa de um terminal."
    require_safe
    step "Instalação guiada (PASSO-A-PASSO.md, parte 2)"
    say "  1 base do sistema   2 AIO do superuser (terceiros)   3 patches obrigatórios A, B, C"
    say "  4 calibração (à mão)   5 Spoolman (opcional)   6 módulos opcionais   7 conferência"
    dim "O que já estiver feito é pulado. Pode parar e rodar 'ultima.sh setup' de novo: continua de onde parou."

    setup_title 1 "base do sistema"
    if base_done; then ok "já feito (apt do Debian oficial, git, nuvem da QIDI bloqueada)"
    else cmd_base; setup_restart; base_done || warn "a base não ficou completa (veja acima); sigo assim mesmo"; fi

    setup_title 2 "AIO do Qidi-Q2-superuser (Happy Hare/BunnyBox, HelixScreen, Mainsail)"
    if [ -f "$HH_DIR/mmu.py" ]; then ok "já feito (Happy Hare $(hh_version))"
    else
        cmd_aio; setup_restart
        [ -f "$HH_DIR/mmu.py" ] || die "o Happy Hare não apareceu em $HH_DIR: o AIO não terminou. Rode 'ultima.sh setup' de novo."
    fi
    [ "$(hh_version)" = "3.42" ] || die "Happy Hare $(hh_version): os patches são para o 3.42 (BunnyBox). Pare aqui e veja docs/2-instalador/03-aio-superuser.md."

    setup_title 3 "patches obrigatórios A, B, C"
    local st=0; mod_state core || st=$?
    if [ "$st" -eq 0 ]; then ok "já instalados"; state_add core
    else cmd_install core; setup_restart; fi

    setup_title 4 "calibração (à mão)"
    if [ -f "$CALIB_FILE" ]; then ok "marcada como feita em $(cat "$CALIB_FILE")"
    else
        say "  A calibração é feita por você, no console e na tela (docs/2-instalador/05-calibracao.md):"
        say "   - MMU_SENSORS e carregar um filamento no gate 0: o sensor de gate tem que disparar"
        say "   - engrenagem (gate 0, salvar para todos), bowden, MMU_PRELOAD em cada gate"
        say "   - input shaper, Z tilt, malha, PID da mesa e do bico (SAVE_CONFIG em cada um)"
        if [ "$ASSUME_YES" -eq 1 ] || [ ! -t 0 ]; then
            info "a calibração só é confirmada no terminal (sem --yes). Calibre e rode ${C_BOLD}~/Ultima-Q2/ultima.sh setup${C_0} de novo."
            return 0
        fi
        if ask "A calibração já está feita?" n; then
            date +%F > "$CALIB_FILE"; ok "calibração marcada como feita"
        else
            say ""
            info "Calibre agora e depois rode ${C_BOLD}~/Ultima-Q2/ultima.sh setup${C_0} de novo: ele continua daqui."
            return 0
        fi
    fi

    setup_title 5 "Spoolman (opcional)"
    if spoolman_configured; then ok "$(spoolman_label)"
    elif spoolman_off; then ok "não usado (escolha registrada)"
    else
        say "  O Spoolman guarda os spools (cor, material, quanto resta) e desconta o consumo."
        say "  A impressora funciona sem ele; só o RFID depende dele (docs/2-instalador/06-spoolman.md)."
        if ask "Você usa o Spoolman?" n; then
            local url=""
            if [ -t 0 ]; then read -r -p "URL do Spoolman (ex.: http://192.168.0.10:7912): " url; fi
            if [ -n "$url" ]; then cmd_spoolman "$url"; setup_restart
            else warn "sem URL: configure depois com 'ultima.sh spoolman http://<IP>:7912'"; fi
        else
            mkdir -p "$STATE_DIR"; echo off > "$SPOOLMAN_FILE"; ok "registrado: sem Spoolman"
        fi
    fi

    setup_title 6 "módulos opcionais"
    local want=() pend=() m
    for m in printstart orcatemp runout eject flowguard rfid fluidd nivelar; do
        st=0; mod_state "$m" || st=$?
        if [ "$st" -eq 0 ]; then ok "$(mod_title "$m"): já instalado"; state_add "$m"; continue; fi
        if [ "$m" = rfid ] && ! spoolman_configured; then dim "$(mod_title "$m"): pulado (precisa do Spoolman)"; continue; fi
        pend+=("$m")
    done
    local okm=() exp=()
    for m in "${pend[@]+"${pend[@]}"}"; do
        if is_experimental "$m"; then exp+=("$m"); else okm+=("$m"); fi
    done
    if [ "${#okm[@]}" -gt 0 ]; then
        say "  Validados numa impressão real:"
        for m in "${okm[@]}"; do say "   - $(mod_title "$m")"; done
        if ask "Instalar todos estes de uma vez?" s; then
            want=("${okm[@]}")
        elif ask "Escolher um a um?" n; then
            for m in "${okm[@]}"; do
                dim "$(mod_doc "$m")"
                if ask "Instalar $(mod_title "$m")?" s; then want+=("$m"); fi
            done
        fi
    fi
    if [ "${#exp[@]}" -gt 0 ]; then
        say "  Experimentais (ainda não rodaram numa impressão real; padrão: não instalar):"
        for m in "${exp[@]}"; do say "   - $(mod_title "$m")  ($(mod_doc "$m"))"; done
        if [ "$ASSUME_YES" -eq 1 ] || [ ! -t 0 ]; then
            dim "experimentais não são instalados com --yes: use 'ultima.sh install <módulo>'."
        else
            for m in "${exp[@]}"; do
                if ask "Instalar $(mod_title "$m") (experimental)?" n; then want+=("$m"); fi
            done
        fi
    fi
    if [ "${#want[@]}" -gt 0 ]; then PLAN_CONFIRMED=1 cmd_install "${want[@]}"; setup_restart
    else ok "nada novo para instalar"; fi

    setup_title 7 "macros do Fluidd"
    if [ "$(cat "$MACROS_FILE" 2>/dev/null)" = on ]; then
        ok "organização das macros já aplicada (ultima.sh macros para reaplicar)"
    else
        say "  Organiza o card de macros do Fluidd em categorias e esconde as internas"
        say "  (fluidd/macros_layout.json, docs/2-instalador/14-macros.md). Feche as abas do Fluidd antes."
        if ask "Aplicar a organização das macros?" s; then
            if run python3 "$REPO_DIR/scripts/fluidd_macros.py"; then
                echo on > "$MACROS_FILE"; ok "macros organizadas: recarregue o Fluidd (F5)"
            else
                warn "não consegui aplicar (acima); depois: ultima.sh macros"
            fi
        else
            echo off > "$MACROS_FILE"; ok "registrado: sem organização das macros (ultima.sh macros aplica quando quiser)"
        fi
    fi

    setup_title 8 "conferência"
    cmd_status
    say ""
    applied_set
    info "Parte 2 concluída. Próximo: ${C_BOLD}parte 3, OrcaSlicer${C_0} (docs/3-orcaslicer/01-orcaslicer.md)."
    dim "Volte a bloquear a internet da impressora no roteador quando terminar."
}

# --- menu ------------------------------------------------------------------------------------------------
modules_menu() {
    while true; do
        step "Módulos"
        local i=1 m
        for m in "${MODULES[@]}"; do say "  $i) $(mod_title "$m")  [$(mod_state_label "$m")]"; i=$((i+1)); done
        say "  0) voltar"
        local n; read -r -p "Número do módulo: " n || return 0
        [[ "$n" =~ ^[0-9]+$ ]] || continue
        [ "$n" -eq 0 ] && return 0
        [ "$n" -le "${#MODULES[@]}" ] || continue
        m=${MODULES[$((n-1))]}
        local st=0; mod_state "$m" || st=$?
        if [ "$st" -eq 0 ]; then cmd_revert "$m"; else cmd_install "$m"; fi
        finish; NEED_KLIPPER=0; NEED_FIRMWARE=0; NEED_MOONRAKER=0; CHANGED=0
    done
}

menu() {
    while true; do
        say ""
        say "${C_BOLD}Ultima-Q2 $ULTIMA_VERSION${C_0} - QIDI Q2 (1.1.1)    Klipper: $(klipper_state)    Impressora: $(print_state)"
        say "  i) INSTALAÇÃO GUIADA: tudo, na ordem (base, AIO, patches, Spoolman, módulos)"
        say "  1) Diagnóstico                       6) Spoolman (opcional)"
        say "  2) Base do sistema (apt + nuvem)      7) Reaplicar o que estava instalado"
        say "  3) Instalar o AIO do superuser        8) Atualizar o Ultima-Q2 (só o que mudou)"
        say "  4) Instalar o recomendado (A-C, E, F) 9) Backup agora / restaurar"
        say "  5) Instalar ou remover módulos        a) Acelerômetro (experimental)"
        say "  s) Status    0) Sair"
        local c; read -r -p "> " c || exit 0
        case $c in
            i|I) cmd_setup ;;
            1) cmd_doctor ;;
            2) cmd_base ;;
            3) cmd_aio ;;
            4) cmd_install recommended ;;
            5) modules_menu ;;
            6) cmd_spoolman ;;
            7) cmd_reapply ;;
            8) cmd_update ;;
            9) if ask "Restaurar um backup? (não = só criar um backup agora)" n; then cmd_restore; else require_safe; do_backup manual; fi ;;
            a|A) cmd_acelerometro status
                 say "  Comandos: ultima.sh acelerometro medir | backup | aplicar | reverter (guia: docs/2-instalador/15-acelerometro.md)" ;;
            s|S) cmd_status ;;
            0|q|Q) exit 0 ;;
            *) continue ;;
        esac
        finish; NEED_KLIPPER=0; NEED_FIRMWARE=0; NEED_MOONRAKER=0; CHANGED=0
        STAMP="$(date +%Y%m%d-%H%M%S)"
        pause
    done
}

usage() {
    cat <<EOF
Ultima-Q2 $ULTIMA_VERSION - instalador para a QIDI Q2 no firmware 1.1.1

Uso: ./ultima.sh [comando] [opções]

  (sem comando)            menu
  setup                    instalação guiada: base, AIO, patches, calibração, Spoolman, módulos (retomável)
  doctor                   diagnóstico, não muda nada
  status                   módulos, serviços e gates, não muda nada
  base                     apt (Debian 11 sem suporte) + bloqueio da nuvem da QIDI
  aio                      abre o AIO do Qidi-Q2-superuser (cópia fixa em third_party/)
  aio-fix                  remove os '## AIO_DISABLED: ' deixados pelo Revert do AIO
  install MÓDULOS          instala: core rfid runout printstart orcatemp eject flowguard fluidd nivelar | recommended | all
  revert MÓDULOS           remove: rfid runout printstart orcatemp eject flowguard fluidd nivelar
  reapply                  reaplica o que estava instalado (depois de atualizar o Happy Hare/AIO)
  update                   baixa a versão nova do Ultima-Q2 e atualiza só os módulos cujos arquivos mudaram
  update --check           mostra o que mudou (commits, arquivos, módulos) sem alterar nada
  macros [--check]         organiza as macros do Fluidd em categorias (fluidd/macros_layout.json)
  macros --export [ARQ]    grava a organização atual do Fluidd no formato do macros_layout.json
  macros --revert ARQUIVO  volta a organização anterior (backup em ~/ultima-backups/fluidd-macros-*.json)
  spoolman URL             configura o Spoolman (moonraker.conf + spoolman_support: push)
  spoolman off             não uso o Spoolman: pula essa parte (e, se pedir, remove a configuração)
  acelerometro [SUB]       EXPERIMENTAL, regrava o firmware do cabeçote: corrige o LIS2DW (~390 -> ~1600 Hz)
                           SUB: status | medir | backup | aplicar | reverter   (guia 2.15)
  backup                   cria um backup agora (~/ultima-backups)
  restore [ARQUIVO]        restaura um backup
  version                  versão

Módulos:
  core        patches A, B, C (obrigatórios)              2.4
  printstart  patch E: print start, troca, fim, secagem   2.7
  orcatemp    patch F: temperatura só do OrcaSlicer       2.8
  runout      patch D: imprimir a sobra do tubo           2.9   (experimental: parte nova)
  eject       patch G: ejetar gate livre, até imprimindo  2.10  (experimental)
  flowguard   patch H: FlowGuard com o buffer parado      2.16  (experimental)
  rfid        RFID na box (precisa do Spoolman)           2.11
  fluidd      Fluidd oficial em paralelo (porta 81)       2.12  (experimental)
  nivelar     Assistente de nivelamento da mesa           2.13  (experimental)
  (números = guias em docs/2-instalador/)
  recommended = core printstart orcatemp     all = todos (sem o rfid, se 'spoolman off')
  O Spoolman é opcional: nenhum módulo além do rfid depende dele.

Opções:
  -y, --yes       responde sim às perguntas (vale também para revert e restore: use com cuidado)
  --no-restart    não reinicia o Klipper/Moonraker no fim
  --force         segue mesmo sem confirmar que a impressora está parada (Moonraker fora do ar)

Antes de qualquer mudança: checa usuário, firmware e se a impressora está imprimindo,
e faz um backup em ~/ultima-backups (os $KEEP_BACKUPS mais recentes ficam). Log de cada execução em ~/ultima-backups/logs.
EOF
}

# --- acelerômetro (experimental; fora dos módulos: nunca entra em install all, setup, reapply ou update) ---
cmd_acelerometro() {
    local sub=${1:-status} rc=0
    case $sub in backup|aplicar|reverter) require_safe ;; esac
    _log "\$ acelerometro/acelerometro.sh $*"
    ULTIMA_SUDO="$SUDO" ULTIMA_MOONRAKER="$MOONRAKER" ULTIMA_EXPECT_USER="$EXPECT_USER" \
        bash "$REPO_DIR/acelerometro/acelerometro.sh" "$@" || rc=$?
    [ "$rc" -eq 0 ] || die "acelerometro $sub terminou com código $rc (a saída acima diz o que aconteceu)."
}

# --- main -----------------------------------------------------------------------------------------------
main() {
    local args=() a
    while [ "$#" -gt 0 ]; do
        a=$1; shift
        case $a in
            -y|--yes) ASSUME_YES=1 ;;
            --no-restart) NO_RESTART=1 ;;
            --force) FORCE=1 ;;
            --) ;;
            -h|--help) usage; exit 0 ;;
            *) args+=("$a") ;;
        esac
    done
    set -- "${args[@]+"${args[@]}"}"
    local cmd=${1:-menu}; [ "$#" -gt 0 ] && shift

    case $cmd in
        help) usage; exit 0 ;;
        version) echo "Ultima-Q2 $ULTIMA_VERSION"; exit 0 ;;
        doctor) cmd_doctor; exit 0 ;;
        status) cmd_status; exit 0 ;;
    esac

    mkdir -p "$STATE_DIR"
    exec 9>"$STATE_DIR/lock"
    flock -n 9 || die "outra execução do Ultima-Q2 está rodando."
    start_log "$cmd $*"

    case $cmd in
        menu) [ -t 0 ] || die "o menu precisa de um terminal; use 'ultima.sh help'."; menu ;;
        setup) cmd_setup ;;
        base) cmd_base ;;
        aio) cmd_aio ;;
        aio-fix) cmd_aio_fix ;;
        install) cmd_install "$@" ;;
        revert|remove) cmd_revert "$@" ;;
        reapply) cmd_reapply ;;
        update) cmd_update "$@" ;;
        macros) cmd_macros "$@" ;;
        _apply-update) cmd_apply_update "$@" ;;
        spoolman) cmd_spoolman "$@" ;;
        acelerometro) cmd_acelerometro "$@" ;;
        backup) require_safe; do_backup manual ;;
        restore) cmd_restore "$@" ;;
        *) usage; die "comando desconhecido: $cmd" ;;
    esac
    finish
    say ""
    say "Log desta execução: $LOG"
}

main "$@"
