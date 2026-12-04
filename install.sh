#!/usr/bin/env bash
# Ultima-Q2 - bootstrap: baixa (ou atualiza) o Ultima-Q2 em ~/Ultima-Q2 e abre o instalador.
#
#   bash <(curl -fsSL https://raw.githubusercontent.com/IceD-cmd/Ultima-Q2/main/install.sh)
#
# Usa git se existir (o firmware 1.1.1 vem sem git: o passo "Base do sistema" instala);
# sem git, baixa o pacote .tar.gz do GitHub. Funciona com o repositório público; com ele
# privado, copie a pasta pelo PC:  scp -r Ultima-Q2 mks@<IP_DA_IMPRESSORA>:~/
set -euo pipefail

REPO="${ULTIMA_REPO:-IceD-cmd/Ultima-Q2}"
BRANCH="${ULTIMA_BRANCH:-main}"
DEST="${ULTIMA_DIR:-$HOME/Ultima-Q2}"

say() { printf '%s\n' "$*"; }
die() { say "ERRO: $*"; exit 1; }

[ "$(id -u)" -ne 0 ] || die "não rode como root nem com sudo: rode como 'mks'."
command -v curl >/dev/null || die "curl não encontrado."

if [ -d "$DEST/.git" ]; then
    # Clone existente: só o código é atualizado aqui. O que muda na impressora fica para o
    # 'ultima.sh update', que compara com a versão aplicada (~/.ultima-q2/applied).
    [ -z "$(git -C "$DEST" status --porcelain)" ] \
        || die "há mudanças locais em $DEST (git -C $DEST status). Guarde ou descarte antes."
    state="$HOME/.ultima-q2"
    if [ ! -s "$state/applied" ] && [ -s "$state/modules" ]; then
        # instalação anterior ao 'applied': o que está na impressora veio do commit atual
        git -C "$DEST" rev-parse HEAD > "$state/applied"
    fi
    say ":: atualizando $DEST ($BRANCH)"
    git -C "$DEST" fetch --depth 50 origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH" \
        || die "git fetch falhou em $DEST (sem acesso ao GitHub? a branch '$BRANCH' existe?)."
    git -C "$DEST" checkout -q -B "$BRANCH" "origin/$BRANCH" || die "git checkout falhou em $DEST."
    git -C "$DEST" branch -q --set-upstream-to="origin/$BRANCH" >/dev/null 2>&1 || true
    if [ -s "$state/applied" ] && [ "$(cat "$state/applied")" != "$(git -C "$DEST" rev-parse HEAD)" ]; then
        say ":: código atualizado. Para aplicar na impressora só o que mudou: ~/Ultima-Q2/ultima.sh update"
    fi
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
        || { rm -rf "$tmp"; die "download falhou (sem acesso ao GitHub? libere no roteador)."; }
    tar -xzf "$tmp/u.tar.gz" -C "$tmp"
    src=""
    for d in "$tmp"/*/; do src=${d%/}; break; done
    [ -f "$src/ultima.sh" ] || { rm -rf "$tmp"; die "o pacote baixado não tem ultima.sh."; }
    mv "$src" "$DEST"; rm -rf "$tmp"
    say ":: baixado em $DEST. Sem git, o 'update' não funciona: depois do passo 'Base do sistema' (que instala o git), rode este bootstrap de novo."
fi

chmod +x "$DEST/ultima.sh"
exec "$DEST/ultima.sh" "$@"
