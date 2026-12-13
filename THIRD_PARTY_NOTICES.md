# Avisos de terceiros

O Ultima-Q2 é distribuído sob a **GPL-3.0-only** ([LICENSE](LICENSE)). Os programas de terceiros que a instalação usa vêm com **versões fixas**: o AIO do Qidi-Q2-superuser, o Happy Hare (fork BunnyBox), os configs da Q2 e o Mainsail estão em [`third_party/`](third_party/VERSIONS.md); o HelixScreen v1.1.2 e o `bunnybox_macros.cfg` são baixados da fonte original numa versão fixa e conferidos por sha256 (o HelixScreen tem ~80 MB, grande demais para o repositório; o `bunnybox_macros.cfg` não tem licença, então não pode ser redistribuído); o módulo opcional `fluidd` baixa o `fluidd.zip` da release oficial v1.38.1 do Fluidd.

Licenças conferidas nos arquivos `LICENSE`/`COPYING` de cada repositório em 28/11/2026.

## Código de terceiros que está neste repositório (modificado ou portado)

| Arquivo(s) do Ultima-Q2 | Origem | Licença |
| --- | --- | --- |
| `rfid/bb_rfid.py`, `rfid/bb_rfid_formats.py` | [thelegendtubaguy/Valve-Oil](https://github.com/thelegendtubaguy/Valve-Oil) (`installer/klipper/extras/box_rfid.py`): sequências de registradores do FM17550, decodificação de tags, AES, NDEF | GPLv3 |
| `rfid/bb_rfid_catalog.json` | tabelas extraídas do `filament_catalog.py` do Valve-Oil (GPLv3); o próprio arquivo cita as fontes de cada tabela, entre elas [Savion/elegoo-rfid-editor](https://github.com/Savion/elegoo-rfid-editor) (MIT) e o banco do TigerTag-RFID-Guide (CC0) | GPLv3 e as indicadas |
| `runout/hh_runout_remaining.py`, `runout/runout_remains.cfg` | porte do patch 0009 (`runout_use_remaining`) de [cedbossneo/q2-offload](https://github.com/cedbossneo/q2-offload), aplicado sobre o Happy Hare | GPLv3 |
| `printstart/ultima_print_start.cfg` (`G29`) | `G29` do `gcode_macro.cfg` do [Camden-Winder/Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser), modificado | GPLv3 |
| `orca/HH Q2 - 0.4mm nozzle (Henrique).json` | preset "HH Q2 - 0.4mm nozzle" do Qidi-Q2-superuser, modificado (ver [docs/3-orcaslicer/01-orcaslicer.md](docs/3-orcaslicer/01-orcaslicer.md)) | GPLv3 |

Os arquivos modificados ou portados trazem no cabeçalho a origem e a licença.

## Cópias com versão fixa (`third_party/`)

Cópias sem modificação, cada uma no commit validado. Versões, datas e como cada uma foi confirmada: [third_party/VERSIONS.md](third_party/VERSIONS.md).

| Pasta | Projeto | Licença |
| --- | --- | --- |
| `third_party/qidi-q2-superuser/` | [Camden-Winder/Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser) `cd5bd95` (RC3.04) | GPLv3 (`LICENSE` incluído) |
| `third_party/happy-hare/` | [Wazzup77/Happy-Hare](https://github.com/Wazzup77/Happy-Hare) `bunnybox` `5bf0cc4` | GPLv3 (`LICENSE` incluído) |
| `third_party/bunnybox-q2-configs/` | [Wazzup77/Bunny-Box](https://github.com/Wazzup77/Bunny-Box) `4268cc8`, só os arquivos derivados do Happy Hare e do Klipper | GPLv3 |
| `third_party/qidi-q2-accelerometer-fix/` | [rayaanatif/qidi-q2-accelerometer-fix](https://github.com/rayaanatif/qidi-q2-accelerometer-fix) `0e64967` (o `flasher-v111/` é uma cópia modificada pelo mesmo autor do flasher de [thelegendtubaguy/Qidi-Max-4-Optimized](https://github.com/thelegendtubaguy/Qidi-Max-4-Optimized), mudanças em `flasher-v111/CHANGES.diff`) | GPLv3 (`LICENSE` incluído) |
| `third_party/mainsail/mainsail-v2.19.0.zip` | [mainsail-crew/mainsail](https://github.com/mainsail-crew/mainsail) `v2.19.0` | GPLv3 |
| `third_party/bunnybox-q2-configs/klippy-extras/aht10.py` | [Wazzup77/Bunny-Box](https://github.com/Wazzup77/Bunny-Box) `4268cc8`; cabeçalho: Scott Mudge e Lev Voronov, derivado do Klipper | GPLv3 |

O `ultima.sh aio` usa uma versão **modificada** do `aio_menu.sh` e do `install-mainsail.sh`, gerada na hora por [`scripts/prepare_aio.py`](scripts/prepare_aio.py) a partir das cópias acima: só os endereços de download mudam (para `third_party/` e para as versões fixas), e o cabeçalho do arquivo gerado registra a modificação. O instalador do BunnyBox do Bunny-Box (`install-bb-q2.sh`, sem licença) não é usado: no lugar dele, o AIO chama [`scripts/install_bunnybox.sh`](scripts/install_bunnybox.sh), escrito do zero para o Ultima-Q2.

## Código de terceiros que os patches alteram na impressora (não distribuído aqui)

Os scripts aplicam trechos de código sobre arquivos que já estão na impressora:

| Alvo | Projeto | Licença |
| --- | --- | --- |
| `~/Happy-Hare/extras/mmu/*.py` (patches A, B, D, F, G) | [moggieuk/Happy-Hare](https://github.com/moggieuk/Happy-Hare), fork [Wazzup77/Happy-Hare](https://github.com/Wazzup77/Happy-Hare) (branch `bunnybox`) | GPLv3 |
| `~/klipper/klippy/extras/virtual_sdcard.py` (patch C) | Klipper da QIDI, [QIDITECH/QIDI_Q2](https://github.com/QIDITECH/QIDI_Q2), derivado do [Klipper](https://github.com/Klipper3d/klipper) | GPLv3 |
| `~/printer_data/config/gcode_macro.cfg` (2 linhas, patch E) | Qidi-Q2-superuser | GPLv3 |

## Programas usados, não distribuídos aqui

| Projeto | Uso | Licença |
| --- | --- | --- |
| [Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser) | instalador AIO, baixado pelo `ultima.sh aio` | GPLv3 |
| [Happy Hare](https://github.com/moggieuk/Happy-Hare) / [fork BunnyBox](https://github.com/Wazzup77/Happy-Hare) | controle da box, instalado pelo AIO | GPLv3 |
| [HelixScreen](https://github.com/prestonbrown/helixscreen) | tela, instalada pelo AIO | GPLv3 |
| [Klipper Adaptive Meshing & Purging (KAMP)](https://github.com/kyleisah/Klipper-Adaptive-Meshing-Purging) | malha adaptativa, instalada pelo AIO | GPLv3 |
| [Klipper](https://github.com/Klipper3d/klipper), [Moonraker](https://github.com/Arksine/moonraker), [Fluidd](https://github.com/fluidd-core/fluidd), [Mainsail](https://github.com/mainsail-crew/mainsail) | firmware e interfaces (vêm com a impressora ou com o AIO) | GPLv3 |
| [Fluidd](https://github.com/fluidd-core/fluidd) (release oficial, v1.38.1) | interface em paralelo na porta 81, baixada da release pelo módulo `fluidd` ([docs/2-instalador/12-fluidd.md](docs/2-instalador/12-fluidd.md)) | GPLv3 |
| [nginx](https://nginx.org) | servidor web do Fluidd oficial (já vem com o Mainsail do AIO; senão, instalado pelo apt do Debian) | BSD-2-Clause |
| [Spoolman](https://github.com/Donkie/Spoolman) | servidor de spools, roda à parte; o RFID usa a API dele | MIT |
| [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) | fatiador, no computador do usuário | AGPL-3.0 |

## Referências (nenhum código copiado)

| Projeto | Uso | Licença |
| --- | --- | --- |
| [Bambu-Research-Group/RFID-Tag-Guide](https://github.com/Bambu-Research-Group/RFID-Tag-Guide) | documentação do formato das tags Bambu | sem arquivo de licença: nada copiado |
| [spuder/OpenSpool](https://github.com/spuder/OpenSpool) | formato OpenSpool | software Apache-2.0, documentação CC-BY-4.0 |
| [Wazzup77/Bunny-Box](https://github.com/Wazzup77/Bunny-Box) | configs da Q2 citadas no histórico de [docs/03](docs/2-instalador/03-aio-superuser.md) | sem arquivo de licença: nada copiado |

## Marcas

QIDI, QIDI Q2, QIDI Box, Bambu Lab e OrcaSlicer são nomes dos respectivos donos, usados aqui só para indicar com o que o projeto é compatível. O Ultima-Q2 é independente e não é feito, endossado nem suportado pela QIDI nem pelos autores dos projetos acima.
