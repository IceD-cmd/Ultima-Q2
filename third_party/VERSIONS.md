# Versões fixadas (third_party/)

Cópias de projetos de terceiros, cada uma no commit ou release validado na impressora do autor em 21/11/2026 (AIO RC3.04, instalação BunnyBox). O instalador deve usar estas cópias, e não a branch `main` de cada projeto, para que toda instalação receba exatamente o mesmo código.

| Pasta | Projeto | Versão fixada | Data do commit | Como foi confirmada | Licença |
| --- | --- | --- | --- | --- | --- |
| `qidi-q2-superuser/` | [Camden-Winder/Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser) (pasta `Q2/` + `LICENSE`) | `cd5bd95`, AIO **RC3.04** | 17/10/2026 | `~/printer_data/config/aoi.ini` da impressora: `install_version=RC3.04`, `install_date=2026-11-21`; `cd5bd95` era o topo da `main` nessa data (o commit seguinte, `b7d88e7`, é de 25/11/2026) | GPL-3.0 |
| `happy-hare/` | [Wazzup77/Happy-Hare](https://github.com/Wazzup77/Happy-Hare), branch `bunnybox` (fork de [moggieuk/Happy-Hare](https://github.com/moggieuk/Happy-Hare)) | `5bf0cc47bf8d8bb887a0b95da07e7e263c242139` | 08/08/2026 | `git -C ~/Happy-Hare log -1` na impressora | GPL-3.0 |
| `bunnybox-q2-configs/` | [Wazzup77/Bunny-Box](https://github.com/Wazzup77/Bunny-Box), pasta `Q2/config_hh-standalone` | `4268cc8` | 01/09/2026 | é o que o `install-bb-q2.sh` baixa quando roda pelo AIO (o `main.zip` desse repositório); `4268cc8` era o topo da `main` em 21/11/2026 | GPL-3.0 (arquivos derivados do Happy Hare e do Klipper; ver abaixo) |
| `mainsail/mainsail-v2.19.0.zip` | [mainsail-crew/mainsail](https://github.com/mainsail-crew/mainsail), release `v2.19.0` | `v2.19.0` | — | `~/mainsail/release_info.json` da impressora | GPL-3.0 |

## O que ficou de fora, e por quê

Três arquivos do Bunny-Box são escritos pelos próprios autores do BunnyBox e não têm licença (nem arquivo `LICENSE` no repositório, nem cabeçalho). Sem licença, não podem ser redistribuídos, então **não estão aqui**:

| Arquivo | Repositório e commit | Situação |
| --- | --- | --- |
| `Q2/install-bb-q2.sh` (instalador que o AIO chama) | Camden-Winder/Bunny-Box `9a541bb` (12/07/2026) | pendente: substituir por instalador próprio do Ultima-Q2, ou obter licença dos autores |
| `Q2/config_hh-standalone/bunnybox_macros.cfg` | Wazzup77/Bunny-Box `4268cc8` | pendente: baixar desse commit na instalação (sem redistribuir), reescrever, ou obter licença |
| `Q2/config_hh-standalone/README.md`, `slicer_machine_gcodes_hh.md` | Wazzup77/Bunny-Box `4268cc8` | documentação; não é necessária para a instalação |

Os demais arquivos de `bunnybox-q2-configs/` ou trazem o cabeçalho GPLv3 do Happy Hare, ou têm o mesmo nome de um arquivo de `config/` do próprio Happy Hare (GPL-3.0), do qual derivam. O `LICENSE` da pasta é o do Happy Hare.

## Ainda falta fixar

| Componente | Situação |
| --- | --- |
| HelixScreen | versão instalada a confirmar (`~/helixscreen/release_info.json` na impressora); o AIO a baixa de `releases.helixscreen.org` |

## Ainda não usado pelo instalador

Estas cópias ainda **não** são usadas: o `ultima.sh aio` continua baixando o AIO da `main` do superuser. A troca vem num próximo passo.
