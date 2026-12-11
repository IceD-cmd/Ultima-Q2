#!/usr/bin/env python3
# =============================================================================
#  Ultima-Q2 - prepara o AIO do Qidi-Q2-superuser para usar as versões fixas
#
#  A cópia em third_party/qidi-q2-superuser/ fica sem modificação. Este script
#  gera, numa pasta temporária, uma versão modificada do aio_menu.sh e do
#  install-mainsail.sh em que todo download passa a sair de third_party/ ou de
#  uma versão fixa:
#
#    REPO_BASE            branch main no GitHub    -> third_party/qidi-q2-superuser/Q2 (file://)
#    BUNNYBOX_INSTALLER   install-bb-q2.sh (main)  -> scripts/install_bunnybox.sh
#    HELIXSCREEN_INSTALLER install.sh (mais nova)  -> scripts/install_helixscreen.sh (v1.1.2)
#    MAINSAIL_INSTALLER   install-mainsail.sh main -> cópia gerada aqui, com o zip v2.19.0 local
#
#  Cada troca precisa casar exatamente uma vez; se o AIO mudar, o script para
#  sem gerar nada. O curl do AIO aceita file://, então a função fetch() dele não
#  precisa mudar.
#
#  Uso: prepare_aio.py <pasta do Ultima-Q2> <pasta de saída>
#  Licença: GPL-3.0-only. O AIO é GPL-3.0 (Camden Winder); a versão gerada é
#  modificada, como indica o cabeçalho que este script acrescenta nela.
# =============================================================================
import os
import sys

AIO_COMMIT = "cd5bd95"
MAINSAIL_ZIP = "mainsail/mainsail-v2.19.0.zip"


def troca(texto, antigo, novo, nome):
    n = texto.count(antigo)
    if n != 1:
        sys.exit(f"prepare_aio: '{nome}' casou {n} vezes (esperado 1); o AIO mudou? Nada foi gerado.")
    return texto.replace(antigo, novo)


def cabecalho(texto, origem):
    aviso = (
        f"# --- MODIFICADO pelo Ultima-Q2 (scripts/prepare_aio.py) a partir de {origem},\n"
        f"# --- commit {AIO_COMMIT} do Camden-Winder/Qidi-Q2-superuser (GPL-3.0).\n"
        "# --- Mudança: downloads trocados por cópias locais / versões fixas.\n"
    )
    primeira, resto = texto.split("\n", 1)
    if not primeira.startswith("#!"):
        sys.exit(f"prepare_aio: {origem} não começa com #!")
    return primeira + "\n" + aviso + resto


def main():
    if len(sys.argv) != 3:
        sys.exit("uso: prepare_aio.py <pasta do Ultima-Q2> <pasta de saída>")
    ultima = os.path.abspath(sys.argv[1])
    saida = os.path.abspath(sys.argv[2])
    q2 = os.path.join(ultima, "third_party", "qidi-q2-superuser", "Q2")
    zip_mainsail = os.path.join(ultima, "third_party", MAINSAIL_ZIP)
    for p in (os.path.join(q2, "aio_menu.sh"), os.path.join(q2, "install-mainsail.sh"), zip_mainsail,
              os.path.join(ultima, "scripts", "install_bunnybox.sh"),
              os.path.join(ultima, "scripts", "install_helixscreen.sh")):
        if not os.path.isfile(p):
            sys.exit(f"prepare_aio: falta {p}")
    os.makedirs(saida, exist_ok=True)

    # install-mainsail.sh: zip da v2.19.0 que está no repositório
    with open(os.path.join(q2, "install-mainsail.sh"), encoding="utf-8") as f:
        mainsail = f.read()
    mainsail = troca(
        mainsail,
        'MAINSAIL_URL="https://github.com/mainsail-crew/mainsail/releases/latest/download/mainsail.zip"',
        f'MAINSAIL_URL="file://{zip_mainsail}"',
        "MAINSAIL_URL",
    )
    mainsail = cabecalho(mainsail, "Q2/install-mainsail.sh")
    caminho_mainsail = os.path.join(saida, "install-mainsail.sh")
    with open(caminho_mainsail, "w", encoding="utf-8") as f:
        f.write(mainsail)

    # aio_menu.sh
    with open(os.path.join(q2, "aio_menu.sh"), encoding="utf-8") as f:
        aio = f.read()
    aio = troca(
        aio,
        'REPO_BASE="https://raw.githubusercontent.com/Camden-Winder/Qidi-Q2-superuser/refs/heads/${REPO_REF}/Q2"',
        f'REPO_BASE="file://{q2}"',
        "REPO_BASE",
    )
    aio = troca(
        aio,
        "BUNNYBOX_INSTALLER='https://raw.githubusercontent.com/Camden-Winder/Bunny-Box/refs/heads/main/Q2/install-bb-q2.sh'",
        f"BUNNYBOX_INSTALLER='file://{ultima}/scripts/install_bunnybox.sh'",
        "BUNNYBOX_INSTALLER",
    )
    aio = troca(
        aio,
        "HELIXSCREEN_INSTALLER='https://releases.helixscreen.org/install.sh'",
        f"HELIXSCREEN_INSTALLER='file://{ultima}/scripts/install_helixscreen.sh'",
        "HELIXSCREEN_INSTALLER",
    )
    aio = troca(
        aio,
        "MAINSAIL_INSTALLER='https://raw.githubusercontent.com/Camden-Winder/Qidi-Q2-superuser/refs/heads/main/Q2/install-mainsail.sh'",
        f"MAINSAIL_INSTALLER='file://{caminho_mainsail}'",
        "MAINSAIL_INSTALLER",
    )
    aio = cabecalho(aio, "Q2/aio_menu.sh")
    with open(os.path.join(saida, "aio_menu.sh"), "w", encoding="utf-8") as f:
        f.write(aio)
    print(os.path.join(saida, "aio_menu.sh"))


if __name__ == "__main__":
    main()
