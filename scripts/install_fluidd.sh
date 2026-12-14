#!/usr/bin/env bash
# Ultima-Q2: Fluidd oficial em paralelo (opcional) - see docs/2-instalador/12-fluidd.md.
#
# Installs the upstream Fluidd (fluidd-core/fluidd, which has the Happy Hare MMU panel since
# v1.34.0) in ~/fluidd-upstream, served by nginx on its own port (81 by default). The stock
# QIDI Fluidd on port 80 (lighttpd) is not touched.
#
# Usage: ./scripts/install_fluidd.sh            install / update to the pinned version
#        ./scripts/install_fluidd.sh --force    download and reinstall even if the version matches
#        ./scripts/install_fluidd.sh --revert   remove the nginx site and ~/fluidd-upstream
#                                               (nginx itself and the Moonraker data stay)
# Environment:
#   ULTIMA_FLUIDD_VERSION  release tag (default below) or "latest"
#   ULTIMA_FLUIDD_PORT     port (default: the one used before, else 81)
#   ULTIMA_FLUIDD_ZIP      local fluidd.zip to use instead of downloading; without it, ~/fluidd.zip
#                          is used only when the download fails (printer without GitHub)
set -euo pipefail

FLUIDD_VERSION="${ULTIMA_FLUIDD_VERSION:-v1.38.1}"
# sha256 do fluidd.zip da release fixada (conferido em 13/12/2026); outra versão não tem conferência
FLUIDD_PINNED="v1.38.1"
FLUIDD_SHA256="eea2b7e95dbe4b1ddec4fc97547a36fd8aeac411070ad86f6cd77d67ddb57bc6"
DEST="$HOME/fluidd-upstream"
STATE="$HOME/.ultima-q2/fluidd"
# porta: a pedida, senão a da instalação anterior (o 'reapply' não troca a porta), senão 81
PORT="${ULTIMA_FLUIDD_PORT:-$(sed -n 's/^port=//p' "$STATE" 2>/dev/null | head -1 || true)}"
PORT="${PORT:-81}"
BACKUP_DIR="$HOME/ultima-backups"
NGINX_DIR="${ULTIMA_NGINX_DIR:-/etc/nginx}"
SITE_NAME="ultima-fluidd"
SITE_AVAIL="$NGINX_DIR/sites-available/$SITE_NAME"
SITE_ENABLED="$NGINX_DIR/sites-enabled/$SITE_NAME"
MOONRAKER="${ULTIMA_MOONRAKER:-http://127.0.0.1:7125}"
SUDO="${ULTIMA_SUDO:-sudo}"
STAMP="$(date +%Y%m%d-%H%M%S)"

say()  { printf '%s\n' "$*"; }
ok()   { say "[ok] $*"; }
warn() { say "[!!] $*"; }
die()  { say "ERRO: $*"; exit 1; }

[[ "$PORT" =~ ^[0-9]+$ ]] && [ "$PORT" -ge 1 ] && [ "$PORT" -le 65535 ] || die "porta inválida: $PORT"
[ "$PORT" != 80 ] || die "a porta 80 é do Fluidd da QIDI; escolha outra (ULTIMA_FLUIDD_PORT)."

# O nginx fica em /usr/sbin, fora do PATH do usuário mks: 'command -v nginx' não acha
# mesmo com o nginx instalado (e rodando o Mainsail).
# Por isso o caminho completo, também nos comandos com sudo (não depende do secure_path).
nginx_bin() {
    local b; b=$(command -v nginx 2>/dev/null || true)
    for c in "$b" /usr/sbin/nginx /sbin/nginx; do [ -n "$c" ] && [ -x "$c" ] && { echo "$c"; return 0; }; done
    return 1
}
nginx_present() { nginx_bin >/dev/null || [ -n "${ULTIMA_NGINX_DIR:-}" ]; }

nginx_reload() {
    local nx; nx=$(nginx_bin || echo nginx)
    if ! $SUDO "$nx" -t >/dev/null 2>&1; then
        $SUDO "$nx" -t || true
        return 1
    fi
    if systemctl is-active --quiet nginx 2>/dev/null; then
        $SUDO systemctl reload nginx
    else
        $SUDO systemctl enable nginx >/dev/null 2>&1 || true
        $SUDO systemctl start nginx
    fi
}

# --- revert -------------------------------------------------------------------------------
if [ "${1:-}" = "--revert" ]; then
    changed=0
    if [ -e "$SITE_ENABLED" ] || [ -L "$SITE_ENABLED" ] || [ -e "$SITE_AVAIL" ]; then
        $SUDO rm -f "$SITE_ENABLED" "$SITE_AVAIL"
        changed=1
        if nginx_present; then
            nginx_reload || warn "o nginx -t acusou um problema em outro site (veja acima); o site do Ultima-Q2 já foi removido."
        fi
        ok "site do nginx removido ($SITE_NAME)"
    fi
    if [ -d "$DEST" ]; then rm -rf "$DEST"; changed=1; ok "removido $DEST"; fi
    rm -f "$STATE"
    [ "$changed" -eq 1 ] || ok "nada para remover"
    say "O nginx continua instalado (o Mainsail usa o mesmo). As configurações do Fluidd no Moonraker"
    say "(namespace 'fluidd') ficam: são as mesmas do Fluidd da porta 80."
    exit 0
fi
FORCE=0; [ "${1:-}" = "--force" ] && FORCE=1
[ -z "${1:-}" ] || [ "$FORCE" -eq 1 ] || die "opção desconhecida: $1"

command -v python3 >/dev/null || die "python3 não encontrado."
command -v curl >/dev/null || die "curl não encontrado."

installed_version() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$DEST/release_info.json" 2>/dev/null || true; }

# --- porta ---------------------------------------------------------------------------------
# Livre, ou já é a do nosso site. Sem 'ss' (testes), não dá para conferir: segue.
port_busy() { ss -ltnH 2>/dev/null | awk '{print $4}' | grep -qE "[:.]$PORT\$"; }
if command -v ss >/dev/null 2>&1; then
    # um 'reload' recente do nginx (ex.: revert logo antes) deixa o processo antigo na porta por um instante
    if port_busy; then sleep 3; fi
    if port_busy; then
        # o site é do root e, em instalações até a 1.8.1, sem leitura para o mks (modo 600 do mktemp)
        if ! grep -qsE "^\s*listen\s+$PORT;" "$SITE_AVAIL" && ! $SUDO grep -qsE "^\s*listen\s+$PORT;" "$SITE_AVAIL"; then
            die "a porta $PORT já está em uso por outro serviço (ss -ltnp). Escolha outra: ULTIMA_FLUIDD_PORT=8081 ./ultima.sh install fluidd"
        fi
    fi
fi

# --- 1. arquivos do Fluidd ------------------------------------------------------------------
cur=$(installed_version)
if [ "$FORCE" -eq 0 ] && [ -f "$DEST/index.html" ] && [ "$FLUIDD_VERSION" != latest ] && [ "$cur" = "$FLUIDD_VERSION" ]; then
    ok "Fluidd $cur já está em $DEST"
else
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    # ordem: ULTIMA_FLUIDD_ZIP (pedido explícito) > download da versão fixada > ~/fluidd.zip (sem GitHub)
    zip="${ULTIMA_FLUIDD_ZIP:-}"
    if [ -n "$zip" ]; then
        [ -f "$zip" ] || die "não achei $zip"
        say ":: usando o pacote local $zip"
        cp "$zip" "$tmp/fluidd.zip"
    else
        if [ "$FLUIDD_VERSION" = latest ]; then
            url="https://github.com/fluidd-core/fluidd/releases/latest/download/fluidd.zip"
        else
            url="https://github.com/fluidd-core/fluidd/releases/download/$FLUIDD_VERSION/fluidd.zip"
        fi
        say ":: baixando $url"
        if ! curl -fsSL -m 300 -o "$tmp/fluidd.zip" "$url"; then
            if [ -f "$HOME/fluidd.zip" ]; then
                zip="$HOME/fluidd.zip"
                warn "o download falhou; usando o pacote local $zip"
                cp "$zip" "$tmp/fluidd.zip"
            else
                die "o download falhou (GitHub liberado no roteador?). Sem GitHub: baixe no PC $url, copie para ~/fluidd.zip na impressora (scp fluidd.zip mks@<IP>:~/) e rode de novo."
            fi
        fi
    fi
    # sha256: obrigatório para a versão fixada (download ou ~/fluidd.zip); um ULTIMA_FLUIDD_ZIP
    # pedido explicitamente só gera aviso (pode ser outra versão de propósito)
    if [ "$FLUIDD_VERSION" = "$FLUIDD_PINNED" ]; then
        sha=$(sha256sum "$tmp/fluidd.zip" | cut -d' ' -f1)
        if [ "$sha" = "$FLUIDD_SHA256" ]; then
            ok "sha256 do fluidd.zip $FLUIDD_PINNED conferido"
        elif [ -n "${ULTIMA_FLUIDD_ZIP:-}" ]; then
            warn "sha256 de $ULTIMA_FLUIDD_ZIP não é o do $FLUIDD_PINNED oficial ($sha); sigo porque você escolheu este zip."
        else
            die "sha256 do fluidd.zip não confere ($sha, esperado $FLUIDD_SHA256); nada foi instalado."
        fi
    fi
    # extrai com o python (o firmware 1.1.1 pode vir sem unzip) e confere o conteúdo
    python3 - "$tmp/fluidd.zip" "$tmp/x" <<'PY' || die "o pacote não é um zip válido do Fluidd (página de erro salva no lugar do zip?)."
import json, os, sys, zipfile
try:
    z = zipfile.ZipFile(sys.argv[1])
    bad = z.testzip()
except (zipfile.BadZipFile, OSError) as e:
    sys.exit("zip ilegível: %s" % e)
if bad: sys.exit("arquivo corrompido no zip: %s" % bad)
names = z.namelist()
if "index.html" not in names or "release_info.json" not in names: sys.exit("zip sem index.html/release_info.json")
for n in names:
    if n.startswith("/") or ".." in n.split("/"): sys.exit("caminho inseguro no zip: %s" % n)
info = json.loads(z.read("release_info.json"))
if info.get("project_name") != "fluidd": sys.exit("release_info.json não é do Fluidd")
z.extractall(sys.argv[2])
PY
    new=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$tmp/x/release_info.json")
    if [ "$FLUIDD_VERSION" != latest ] && [ -z "${zip:-}" ] && [ "$new" != "$FLUIDD_VERSION" ]; then
        die "o pacote baixado é $new, não $FLUIDD_VERSION."
    fi
    # backup das configurações do Fluidd no Moonraker (namespace 'fluidd', o mesmo do Fluidd da
    # porta 80: a versão nova pode migrar o layout), antes da primeira abertura desta versão
    mkdir -p "$BACKUP_DIR"
    db="$BACKUP_DIR/fluidd-db-$STAMP.json"
    if curl -s -m 5 -f "$MOONRAKER/server/database/item?namespace=fluidd" -o "$db" 2>/dev/null && [ -s "$db" ]; then
        ok "backup das configurações do Fluidd (Moonraker): $db"
    else
        rm -f "$db"
        warn "não consegui ler o namespace 'fluidd' do Moonraker para o backup (Moonraker parado ou namespace vazio); sigo."
    fi
    rm -rf "$DEST.new"; mv "$tmp/x" "$DEST.new"
    chmod -R u+rwX,go+rX "$DEST.new"
    if [ -d "$DEST" ]; then mv "$DEST" "$DEST.old"; fi
    mv "$DEST.new" "$DEST"; rm -rf "$DEST.old"
    ok "Fluidd $new em $DEST${cur:+ (antes: $cur)}"
fi
# o nginx (usuário www-data) precisa atravessar o home até a pasta
if [ "$(stat -c %A "$HOME" | cut -c10)" != x ] && [ "$(stat -c %A "$HOME" | cut -c10)" != t ]; then
    chmod o+x "$HOME" && ok "permissão de passagem (o+x) em $HOME, para o nginx ler $DEST"
fi

# --- 2. nginx ------------------------------------------------------------------------------
if ! nginx_present; then
    say ":: instalando o nginx (apt)"
    # Sem deixar o nginx subir sozinho na porta 80 (é do Fluidd da QIDI): policy-rc.d
    # impede o start automático do pacote; o site padrão é desligado antes do primeiro start.
    pol=/usr/sbin/policy-rc.d
    had_pol=0; [ -e "$pol" ] && had_pol=1
    if [ "$had_pol" -eq 0 ]; then printf '#!/bin/sh\nexit 101\n' | $SUDO tee "$pol" >/dev/null; $SUDO chmod 755 "$pol"; fi
    rc=0
    DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y nginx >/dev/null 2>&1 || rc=$?
    [ "$had_pol" -eq 1 ] || $SUDO rm -f "$pol"
    [ "$rc" -eq 0 ] && nginx_present \
        || die "não consegui instalar o nginx. Rode o passo 'base' antes ('./ultima.sh base'), ou 'sudo apt-get install -y nginx' para ver o erro."
    if [ -e "$NGINX_DIR/sites-enabled/default" ]; then
        $SUDO rm -f "$NGINX_DIR/sites-enabled/default"
        ok "site padrão do nginx desligado (ele ocuparia a porta 80)"
    fi
    ok "nginx instalado"
fi
[ -d "$NGINX_DIR/sites-available" ] && [ -d "$NGINX_DIR/sites-enabled" ] \
    || die "não achei $NGINX_DIR/sites-available e sites-enabled."

site=$(mktemp)
cat > "$site" <<EOF
# Ultima-Q2: Fluidd oficial em paralelo (docs/2-instalador/12-fluidd.md).
# Gerado por scripts/install_fluidd.sh. O Fluidd da QIDI continua na porta 80.
# Sem 'map \$connection_upgrade' aqui: o site do Mainsail já define esse map, e repetir dá erro.
server {
    listen $PORT;
    server_name _;
    root $DEST;
    index index.html;
    access_log /var/log/nginx/ultima-fluidd-access.log;
    error_log  /var/log/nginx/ultima-fluidd-error.log;

    gzip on;
    gzip_vary on;
    gzip_proxied any;
    gzip_types text/plain text/css text/xml text/javascript application/javascript application/json application/xml;

    client_max_body_size 1024m;

    location / {
        try_files \$uri \$uri/ /index.html;
    }

    location = /index.html {
        add_header Cache-Control "no-store, no-cache, must-revalidate";
    }

    location /websocket {
        proxy_pass http://127.0.0.1:7125/websocket;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$http_host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_read_timeout 86400;
    }

    location ~ ^/(printer|api|access|machine|server)/ {
        proxy_pass http://127.0.0.1:7125;
        proxy_http_version 1.1;
        proxy_set_header Host \$http_host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Scheme \$scheme;
    }
}
EOF
if [ -f "$SITE_AVAIL" ] && $SUDO cmp -s "$site" "$SITE_AVAIL" && [ -L "$SITE_ENABLED" ]; then
    rm -f "$site"
    $SUDO chmod 644 "$SITE_AVAIL"
    ok "site do nginx já está certo (porta $PORT)"
else
    [ -f "$SITE_AVAIL" ] && $SUDO cp -p "$SITE_AVAIL" "$SITE_AVAIL.ultima-$STAMP.bak"
    $SUDO cp "$site" "$SITE_AVAIL"; rm -f "$site"
    $SUDO chmod 644 "$SITE_AVAIL"   # o mktemp cria 600; o cp mantém, e o mks deixaria de ler o site
    $SUDO ln -sfn "$SITE_AVAIL" "$SITE_ENABLED"
    if ! nginx_reload; then
        $SUDO rm -f "$SITE_ENABLED"
        nginx_reload >/dev/null 2>&1 || true
        die "o nginx recusou a configuração (veja acima); o site do Ultima-Q2 foi desligado e os outros sites seguem como estavam."
    fi
    ok "site do nginx: $SITE_AVAIL (porta $PORT)"
fi

mkdir -p "$(dirname "$STATE")"
printf 'version=%s\nport=%s\n' "$(installed_version)" "$PORT" > "$STATE"

# --- 3. conferência ------------------------------------------------------------------------
if [ -z "${ULTIMA_NGINX_DIR:-}" ]; then
    sleep 1
    if curl -s -m 5 "http://127.0.0.1:$PORT/release_info.json" | grep -q '"fluidd"'; then ok "Fluidd responde na porta $PORT"
    else warn "o Fluidd não respondeu em http://127.0.0.1:$PORT (veja /var/log/nginx/ultima-fluidd-error.log)"; fi
    if curl -s -m 5 "http://127.0.0.1:$PORT/server/info" | grep -q '"klippy_state"'; then ok "o proxy para o Moonraker funciona"
    else warn "o proxy para o Moonraker não respondeu em http://127.0.0.1:$PORT/server/info"; fi
fi
ip=$(hostname -I 2>/dev/null | awk '{print $1}')
say ""
say "Abra: http://${ip:-<IP_DA_IMPRESSORA>}:$PORT   (o Fluidd da QIDI continua em http://${ip:-<IP_DA_IMPRESSORA>})"
say "O card MMU (Happy Hare) aparece sozinho no painel quando o Fluidd acha o objeto 'mmu' no Klipper."
