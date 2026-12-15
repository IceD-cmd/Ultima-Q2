# 2.3 Qidi-Q2-superuser AIO (BunnyBox + HelixScreen + Mainsail)

Fonte oficial: [Q2 Install Guide](https://github.com/Camden-Winder/Qidi-Q2-superuser/wiki/Q2-Install-Guide). Versão usada: **RC3.04** (commit `cd5bd95`), fixada em [`third_party/`](../../third_party/VERSIONS.md).

## Regras

- Instale a partir de um estado limpo e **não mexa em configs antes de terminar**. Os diagnósticos devem partir do estado que o desenvolvedor previu.
- Tire o filamento da box e do hotend antes de instalar.
- Rode como `mks`, **sem `sudo`** (o script pede sudo quando precisa).

```bash
~/Ultima-Q2/ultima.sh aio
```

O `ultima.sh aio` abre o AIO da cópia fixa, com os downloads trocados pelas versões fixas:

| Etapa do AIO | Original (sempre a versão mais nova) | No Ultima-Q2 |
| --- | --- | --- |
| macros, `printer.cfg`, KAMP, presets | branch `main` do superuser | `third_party/qidi-q2-superuser/Q2` (`cd5bd95`) |
| BunnyBox | `install-bb-q2.sh` do Bunny-Box, que faz `git pull` do Happy Hare a cada execução | [`scripts/install_bunnybox.sh`](../../scripts/install_bunnybox.sh): Happy Hare `5bf0cc4` e configs da Q2 `4268cc8` de `third_party/`; `bunnybox_macros.cfg` baixado do commit `4268cc8` e conferido por sha256 |
| HelixScreen | `releases.helixscreen.org/install.sh` (mais nova) | [`scripts/install_helixscreen.sh`](../../scripts/install_helixscreen.sh): release **v1.1.2** do GitHub, conferida por sha256 |
| Mainsail | release `latest` | `third_party/mainsail/mainsail-v2.19.0.zip` |

Sem internet na impressora: copie para a pasta pessoal (`~`) o `bunnybox_macros.cfg` do commit `4268cc8` e o `helixscreen-pi.zip` da release v1.1.2 (como `helixscreen-pi-v1.1.2.zip`). Os dois são conferidos por sha256 do mesmo jeito.

O AIO troca o `printer.cfg` inteiro pelo modelo dele (`macros/printer-BunnyBox.cfg`), e o bloco `SAVE_CONFIG` do fim (input shaper, PIDs, malha) iria junto. O `ultima.sh aio` faz backup antes, guarda esse bloco e o põe de volta no fim. Atenção: o modelo do AIO já traz um bloco `SAVE_CONFIG` próprio, com a calibração da impressora do autor do AIO (shaper `zv` 49.0 / `mzv` 45.4 e malhas `kamp` e `default`). Desde a 1.6.2, o bloco do modelo é **trocado** pelo seu; se o seu `printer.cfg` não tinha bloco, o do modelo é tirado. Em ambos os casos, ele fica guardado em `~/.ultima-q2/save_config-*.cfg.modelo-aio`. Na 1.6.1, o bloco do modelo ficava e o seu era descartado: se você rodou o `aio` nessa versão, confira com `grep -A5 input_shaper ~/printer_data/config/printer.cfg` (se aparecer `zv` 49.0, recoloque o seu bloco a partir do backup em `~/ultima-backups`); o resto das suas mudanças no `printer.cfg` volta com `ultima.sh reapply` (includes dos módulos).

O HelixScreen tem atualização própria: a versão fixa vale para a instalação, mas o aplicativo pode oferecer atualização depois.

## Opções usadas

| Opção | O que faz | Observação |
| --- | --- | --- |
| **1** Install BunnyBox & HelixScreen | Happy Hare (fork BunnyBox) + HelixScreen; desativa o `qidi-client` (sem QIDI Studio/nuvem) | só funciona em `legacy_mks` (1.1.1) |
| **7** Mainsail | interface web na **porta 100** (Fluidd continua na 80) | no prompt do ustreamer, o autor respondeu **N** |
| **9** Health Check | verificadores | rode no fim |

Depois: `FIRMWARE_RESTART` no console.

### Câmera no Mainsail (sem ustreamer)

URLs absolutas na configuração da câmera:

- stream: `http://<ip>/webcam/?action=stream`
- snapshot: `http://<ip>/webcam/?action=snapshot`

## Arquivos criados

- `~/printer_data/config/mmu/base/mmu_hardware.cfg` — pinos (gate `^!mmu:PB1`, pre-gates, extruder `!THR:PA1`)
- `~/printer_data/config/mmu/base/mmu_parameters.cfg` — `gate_homing_endstop: mmu_gate`
- código em `~/Happy-Hare/`

## Prefixos `## AIO_DISABLED: ` numa instalação nova são normais

Ao instalar o BunnyBox (opção 1), o próprio AIO comenta com `## AIO_DISABLED: ` as macros que o Happy Hare também registra: T0–T3 e UNLOAD_T0–T3 do `box1.cfg`, `EXTRUSION_AND_FLUSH` do `gcode_macro.cfg`, `TOOL_CHANGE_START/END` do `bunnybox_macros.cfg` e cópias duplicadas de `BED_MESH_CALIBRATE` (função `fix_known_klipper_conflicts` do `aio_menu.sh`). Sem isso, o Klipper não sobe (`already registered`). **Não remova esses prefixos com o BunnyBox instalado.** O `ultima.sh` (1.10.1+) só sugere o `aio-fix` quando o Happy Hare não está instalado, e o `aio-fix` se recusa a rodar com ele instalado (a não ser com `--force`).

## Cuidado com a opção 5 (Revert)

Na RC3.04, o Revert:

- restaura um snapshot **antigo** (`~/aio_config_backup`, tirado na primeira execução);
- deixa as macros T0–T3 de `box1.cfg` e linhas do `KAMP_Settings.cfg` **comentadas** com o prefixo `## AIO_DISABLED: `.

Depois do Revert (sem o Happy Hare), a correção é `ultima.sh aio-fix`, ou à mão (com backup):

```bash
cd ~/printer_data/config
cp box1.cfg box1.cfg.aio_disabled.bak
cp KAMP_Settings.cfg KAMP_Settings.cfg.aio_disabled.bak
sed -i 's/^## AIO_DISABLED: //' box1.cfg KAMP_Settings.cfg
```

Se precisar reinstalar: Revert → conferir esses prefixos → instalação completa de novo.

## Histórico (instalação de outubro, versão anterior do AIO)

Na primeira instalação (26/10/2026), o instalador entregou `mmu_parameters.cfg` e `mmu_macro_vars.cfg` genéricos do Happy Hare (`gate_homing_endstop: encoder` e posição de corte errada), o que fazia `MMU_CHECK_GATES` falhar e o T0 purgar na mesa. A correção foi substituir pelos arquivos Q2 do repositório [Wazzup77/Bunny-Box](https://github.com/Wazzup77/Bunny-Box). **Na RC3.04 (21/11) isso não aconteceu** — confira mesmo assim: `grep gate_homing_endstop ~/printer_data/config/mmu/base/mmu_parameters.cfg` deve dar `mmu_gate`.

Próximo: [04-patches-obrigatorios.md](04-patches-obrigatorios.md) (obrigatório).
