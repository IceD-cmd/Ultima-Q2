#!/usr/bin/env bash
# Ultima-Q2 - bootstrap: baixa (ou atualiza) o Ultima-Q2 em ~/Ultima-Q2 e abre o instalador.
#
#   bash <(curl -fsSL https://raw.githubusercontent.com/henriquetl/Ultima-Q2/main/install.sh)
#
# Usa git se existir (o firmware 1.1.1 vem sem git: o passo "Base do sistema" instala);
# sem git, baixa o pacote .tar.gz do GitHub. Funciona com o repositório público; com ele
# privado, copie a pasta pelo PC:  scp -r Ultima-Q2 mks@<IP_DA_IMPRESSORA>:~/
set -euo pipefail

REPO="${ULTIMA_REPO:-henriquetl/Ultima-Q2}"
BRANCH="${ULTIMA_BRANCH:-main}"
DEST="${ULTIMA_DIR:-$HOME/Ultima-Q2}"

say() { printf '%s\n' "$*"; }
die() { say "ERRO: $*"; exit 1; }

[ "$(id -u)" -ne 0 ] || die "não rode como root nem com sudo: rode como 'mks'."
command -v curl >/dev/null || die "curl não encontrado."

if [ -d "$DEST/.git" ]; then
    say ":: atualizando $DEST (git pull)"
    git -C "$DEST" pull --ff-only || die "git pull falhou em $DEST."
elif [ -e "$DEST" ] && ! command -v git >/dev/null; then
    say ":: $DEST já existe (sem git) e o git ainda não está instalado: usando como está."
elif command -v git >/dev/null; then
    if [ -e "$DEST" ]; then
        old="$DEST.sem-git-$(date +%Y%m%d-%H%M%S)"
        mv "$DEST" "$old"
        say ":: $DEST (cópia sem git) renomeada para $old; trocando por um clone, para o 'update' funcionar"
    fi
    say ":: clonando https://github.com/$REPO ($BRANCH) em $DEST"
    git clone --depth 1 -b "$BRANCH" "https://github.com/$REPO.git" "$DEST" \
        || die "git clone falhou (sem acesso ao GitHub? repositório privado?)."
else
    say ":: sem git: baixando o pacote de https://github.com/$REPO ($BRANCH)"
    tmp=$(mktemp -d)
    curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" -o "$tmp/u.tar.gz" \
        || { rm -rf "$tmp"; die "download falhou (sem acesso ao GitHub? repositório privado?)."; }
    tar -xzf "$tmp/u.tar.gz" -C "$tmp"
    src=""
    for d in "$tmp"/*/; do src=${d%/}; break; done
    [ -f "$src/ultima.sh" ] || { rm -rf "$tmp"; die "o pacote baixado não tem ultima.sh."; }
    mv "$src" "$DEST"; rm -rf "$tmp"
    say ":: baixado em $DEST. Sem git, o 'update' não funciona: depois do passo 'Base do sistema' (que instala o git), rode este bootstrap de novo."
fi

chmod +x "$DEST/ultima.sh"
exec "$DEST/ultima.sh" "$@"
