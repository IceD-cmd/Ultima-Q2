# Versões fixadas (third_party/)

Cópias de projetos de terceiros, cada uma no commit ou release validado na impressora do autor em 21/11/2026 (AIO RC3.04, instalação BunnyBox). O `ultima.sh aio` usa estas cópias, e não a branch `main` de cada projeto, para que toda instalação receba exatamente o mesmo código.

| Pasta | Projeto | Versão fixada | Data do commit | Como foi confirmada | Licença |
| --- | --- | --- | --- | --- | --- |
| `qidi-q2-superuser/` | [Camden-Winder/Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser) (pasta `Q2/` + `LICENSE`) | `cd5bd95`, AIO **RC3.04** | 17/10/2026 | `~/printer_data/config/aoi.ini` da impressora: `install_version=RC3.04`, `install_date=2026-11-21`; `cd5bd95` era o topo da `main` nessa data (o commit seguinte, `b7d88e7`, é de 25/11/2026) | GPL-3.0 |
| `happy-hare/` | [Wazzup77/Happy-Hare](https://github.com/Wazzup77/Happy-Hare), branch `bunnybox` (fork de [moggieuk/Happy-Hare](https://github.com/moggieuk/Happy-Hare)) | `5bf0cc47bf8d8bb887a0b95da07e7e263c242139` | 08/08/2026 | `git -C ~/Happy-Hare log -1` na impressora | GPL-3.0 |
| `bunnybox-q2-configs/` | [Wazzup77/Bunny-Box](https://github.com/Wazzup77/Bunny-Box), pasta `Q2/config_hh-standalone` | `4268cc8` | 01/09/2026 | é o que o `install-bb-q2.sh` baixa quando roda pelo AIO (o `main.zip` desse repositório); `4268cc8` era o topo da `main` em 21/11/2026 | GPL-3.0 (arquivos derivados do Happy Hare e do Klipper; ver abaixo) |
| `qidi-q2-accelerometer-fix/` | [rayaanatif/qidi-q2-accelerometer-fix](https://github.com/rayaanatif/qidi-q2-accelerometer-fix): `LICENSE`, `README.md`, `flasher-v111/` e `tools/` (sem os guias) | `0e649671c9d56b7dc7200c0b8311265821082574` | 26/10/2026 | topo da `main` em 13/12/2026; **não** validado na impressora do autor do Ultima-Q2 (experimental, ver [2.15](../docs/2-instalador/15-acelerometro.md)) | GPL-3.0 |
| `mainsail/mainsail-v2.19.0.zip` | [mainsail-crew/mainsail](https://github.com/mainsail-crew/mainsail), release `v2.19.0` | `v2.19.0` | — | `~/mainsail/release_info.json` da impressora | GPL-3.0 |

## Baixados na instalação, em versão fixa (não estão no repositório)

| Arquivo | Origem | Versão | Conferência | Por que não está aqui |
| --- | --- | --- | --- | --- |
| `helixscreen-pi.zip` | release do [prestonbrown/helixscreen](https://github.com/prestonbrown/helixscreen/releases/tag/v1.1.2) no GitHub | `v1.1.2` (a da impressora: `~/helixscreen/release_info.json`) | sha256 `2198af99a124f3abdffd9f60f8fbb7bc4faf7e269be2542ca0a33334f5008c1d` ([`scripts/install_helixscreen.sh`](../scripts/install_helixscreen.sh)) | ~80 MB, grande demais para o git (GPL-3.0 permitiria) |
| `bunnybox_macros.cfg` | [Wazzup77/Bunny-Box](https://github.com/Wazzup77/Bunny-Box) | commit `4268cc8` | sha256 `6efcdf013bb5bcad3f6a851c72d0dbb5ce2759720a320dd819fc773e658caef1` ([`scripts/install_bunnybox.sh`](../scripts/install_bunnybox.sh)) | sem licença: não pode ser redistribuído |

Sem internet na impressora, os dois podem ser copiados antes para a pasta pessoal (`~/helixscreen-pi-v1.1.2.zip` e `~/bunnybox_macros.cfg`); o sha256 é conferido do mesmo jeito.

## O que ficou de fora, e por quê

O instalador do Bunny-Box (`Q2/install-bb-q2.sh`, Camden-Winder/Bunny-Box `9a541bb`) não tem licença. Ele **não é usado**: o AIO modificado chama [`scripts/install_bunnybox.sh`](../scripts/install_bunnybox.sh), escrito do zero para o Ultima-Q2, que faz o mesmo trabalho com as cópias fixas (configs da Q2, Happy Hare instalado pelo instalador do próprio Happy Hare com `-z`, sem `git pull`, ajuste do `klippy.py` da QIDI, sensor AHT10).

Também não estão aqui `Q2/config_hh-standalone/README.md` e `slicer_machine_gcodes_hh.md` do Bunny-Box (documentação, sem licença, não necessária).

Os demais arquivos de `bunnybox-q2-configs/` ou trazem o cabeçalho GPLv3 do Happy Hare ou do Klipper, ou têm o mesmo nome de um arquivo de `config/` do próprio Happy Hare (GPL-3.0), do qual derivam. O `LICENSE` da pasta é o do Happy Hare. `klippy-extras/aht10.py` vem do commit `4268cc8` (cabeçalho GPLv3).

## Como o AIO é modificado

A cópia em `qidi-q2-superuser/` não tem modificação. O [`scripts/prepare_aio.py`](../scripts/prepare_aio.py) gera, a cada `ultima.sh aio`, uma versão numa pasta temporária em que só quatro endereços mudam: `REPO_BASE`, `BUNNYBOX_INSTALLER`, `HELIXSCREEN_INSTALLER` e `MAINSAIL_INSTALLER` (e, no `install-mainsail.sh`, o `MAINSAIL_URL`). Cada troca precisa casar exatamente uma vez; se não casar, nada é gerado.

Única chamada externa que sobrou no AIO: o instalador de GIFs da tela da QIDI (`thelegendtubaguy/QidiMax4CommunityWiki`), que só roda no layout `q2_112` (firmware 1.1.2 em diante), que o Ultima-Q2 não suporta.

## Atualizar uma versão fixa

1. Trocar a cópia em `third_party/` (ou o sha256 e a versão no script correspondente).
2. Atualizar esta tabela.
3. Testar na impressora antes de publicar.
