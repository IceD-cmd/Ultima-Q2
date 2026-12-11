#!/usr/bin/env bash
# =============================================================================
#  Ultima-Q2 - HelixScreen com versão fixa
#
#  Substitui, na opção 1 do AIO, o "curl releases.helixscreen.org/install.sh",
#  que instala sempre a versão mais nova. Aqui:
#    - a versão é fixa (v1.1.2, a validada na impressora do autor);
#    - o pacote vem da release oficial no GitHub do HelixScreen e é conferido
#      por sha256 (o zip tem ~80 MB, grande demais para ficar no repositório);
#    - o instalador usado é o que vem dentro do próprio pacote, com --local.
#  Sem internet: copie o zip para ~/helixscreen-pi-v1.1.2.zip antes.
#  Argumentos são repassados ao instalador do HelixScreen (o AIO usa
#  --uninstall para remover).
#
#  Licença: GPL-3.0-only (ver LICENSE). HelixScreen: GPL-3.0, prestonbrown/helixscreen.
# =============================================================================
set -Eeuo pipefail

VERSAO="v1.1.2"
ASSET="helixscreen-pi.zip"
URL="https://github.com/prestonbrown/helixscreen/releases/download/$VERSAO/$ASSET"
SHA256="2198af99a124f3abdffd9f60f8fbb7bc4faf7e269be2542ca0a33334f5008c1d"
LOCAL="$HOME/helixscreen-pi-$VERSAO.zip"

falha(){ printf 'ERRO: %s\n' "$*" >&2; exit 1; }

zip_ok() { [ -s "$1" ] && [ "$(sha256sum "$1" | cut -d' ' -f1)" = "$SHA256" ]; }

if ! zip_ok "$LOCAL"; then
    printf '==> Baixando HelixScreen %s (%s)\n' "$VERSAO" "$URL"
    tmp="$LOCAL.part"
    curl -fL --retry 2 -o "$tmp" "$URL" || { rm -f "$tmp"; falha "download falhou. Sem internet: copie $ASSET da release $VERSAO para $LOCAL."; }
    zip_ok "$tmp" || { rm -f "$tmp"; falha "sha256 do pacote não confere; nada foi instalado."; }
    mv "$tmp" "$LOCAL"
fi
printf '==> HelixScreen %s: pacote conferido (sha256)\n' "$VERSAO"

trabalho=$(mktemp -d)
trap 'rm -rf "$trabalho"' EXIT
python3 - "$LOCAL" "$trabalho/install.sh" <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    open(sys.argv[2], "wb").write(z.read("install.sh"))
PY

if [ "$#" -gt 0 ] && [ "$1" = "--uninstall" ]; then
    sh "$trabalho/install.sh" "$@"
else
    sh "$trabalho/install.sh" --local "$LOCAL" "$@"
fi
