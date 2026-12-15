# 4.2 Problemas encontrados e soluções

Lição principal: **diagnosticar sempre a partir da instalação limpa**, sem trocar pinos ou configs antes de confirmar.

| Sintoma | Causa | Solução |
| --- | --- | --- |
| Firmware novo não aceita o pacote 1.1.1 por pendrive | formatos de pacote diferentes | regravar eMMC + pendrive ([Windows](../1-downgrade/02-downgrade-windows.md) ou [Linux](../1-downgrade/02-downgrade-linux.md)) |
| RKDevTool no Windows não detecta a placa | não investigado (drivers ou cabo) | `upgrade_tool` no Linux |
| AIO falha com 404 no `apt` | espelho ustc quebrado; Debian 11 EOL | [2.2](../2-instalador/02-base.md) |
| AIO falha: `git` ausente | firmware sem git | `sudo apt install -y git` |
| `MMU_CHECK_GATES` procura encoder; T0 purga na mesa (out/2026) | AIO antigo entregou configs genéricas do Happy Hare | configs Q2 do Wazzup77/Bunny-Box ([2.3](../2-instalador/03-aio-superuser.md)) |
| Sensor do hub parecia travado | instalação anterior ruim | Revert + reinstalação limpa; pino original `^!mmu:PB1` funciona |
| Revert deixou T0–T3 comentados | bug do Revert RC3.04 | remover `## AIO_DISABLED: ` ([2.3](../2-instalador/03-aio-superuser.md)) |
| `doctor`/`setup` mandava rodar `aio-fix` logo depois de instalar o BunnyBox (até a 1.10.0) | o check via `## AIO_DISABLED: ` e não diferenciava os prefixos postos pelo AIO na instalação (necessários) dos que sobram do Revert | corrigido na 1.10.1: com o Happy Hare instalado é só informação, e o `aio-fix` recusa ([2.3](../2-instalador/03-aio-superuser.md)) |
| `MMU_SENSORS` derruba o Klipper | bug no BunnyBox | [patch A](../2-instalador/04-patches-obrigatorios.md) |
| Orca: gate `UNKNOWN`/sem cor | `lane_data` gravado antes dos dados do Spoolman | [patch B](../2-instalador/04-patches-obrigatorios.md) |
| Orca: "Failed to send the print job", erro 0 | Klipper da QIDI só abre `.temp/` | [patch C](../2-instalador/04-patches-obrigatorios.md) |
| Orca: sincronizar não faz nada | nenhuma impressora na aba Device, ou agente `qidi` | [3.1](../3-orcaslicer/01-orcaslicer.md) |
| Orca pede access code | agente Qidi/Bambu | agente Moonraker, code em branco |
| Fluidd não se comunica com o Spoolman | CORS | [2.6](../2-instalador/06-spoolman.md) |
| Push para o Spoolman com erro logo após configurar | Moonraker não reiniciado | reiniciar o Moonraker + `FIRMWARE_RESTART` |
| Klipper da QIDI aceita comando inexistente em silêncio | comportamento do fork da QIDI | conferir com `/printer/gcode/help` |
| Klipper não sobe: `Option 'auto' is not valid in section 'bb_rfid 1'` | `bb_rfid.cfg` novo com `bb_rfid.py` antigo | copiar o `.py` novo para `extras/` |
| Leitores RFID respondem `0xFF` | leitor desligado sem `config_fm17550`/`fm17550_init_cb` | já tratado no `bb_rfid.py` |
| RFID: várias leituras seguidas ao inserir | sensor de pré-gate oscila na inserção | disparo único + intervalo (já no código) |
| RFID rodou após pré-carregamento falho | faltava checagem | só roda com gate status 1/2 (já no código) |
| RFID: spool sem tag girava ~75 s | avanço em passos de 15 mm com `MMU_TEST_MOVE`, que sempre espera o movimento | leitura durante o pré-carregamento + avanço contínuo (já no código) |
| RFID: spool trocado de gate não era reconhecido | tag ignorada como se fosse do spool do gate vizinho (mapeamento antigo) | vizinho vazio ou retirado não conta mais (já no código) |
| RFID: tag lida num slot e não no outro do mesmo leitor | só a face voltada para o leitor é lida | uma tag em cada face do spool |
| Fim de spool: pausa no pré-gate e ~80 cm ficam presos no bowden; Unload bloqueado, a box não puxa de volta | Happy Hare trata o runout no pré-gate; a ponta já passou da engrenagem da box | [patch D](../2-instalador/09-fim-de-spool.md); à mão: empurrar pelo bico devagar (`G1 E100 F120`) ou cortar no toolhead e puxar ([2.9](../2-instalador/09-fim-de-spool.md)) |
| Aviso "Automatically heating extruder to mmu default temp (200.0°C)" no fim de um print de PLA | `WIPE` do `PRINT_END` esfria o bico para alvo − 35 °C (210 → 175), igual ao `min_extrude_temp`; o unload do fim pede reaquecimento | [patch E](../2-instalador/07-print-start.md): filamento fica no bico no fim; [patch F](../2-instalador/08-temperatura-orca.md): reaquece com a temperatura do Orca |
| Exaustor da câmara continua ligado depois do idle shutdown | `M206 P3 S0` no `_IDLE_SHUTDOWN` do `gcode_macro.cfg` do AIO (corrigido no upstream em 04/11/2026) | [patch E](../2-instalador/07-print-start.md) troca por `M106 P3 S0` |
| "PRINT_START: Printer ready for printing" aparece logo no início do print | `action_respond_info` roda quando a macro é montada | [patch E](../2-instalador/07-print-start.md) troca por `RESPOND` |
| Print start demorado (~4–9 min) | aquecimento (35–325 s) + malha com célula de carga (~5 s/ponto, ~155 s em 6×5); o KAMP funciona, mas peças grandes quase não reduzem a área | modo `saved` do [patch E](../2-instalador/07-print-start.md); [sonda mais rápida](../2-instalador/07-print-start.md#opcional-sonda-mais-rápida) é teste opcional |
| Um arquivo `printer-AAAAMMDD_HHMMSS.cfg` novo a cada print | `G29` salva a malha `kamp` com `SAVE_CONFIG_QD` (necessário para o power-loss resume) | normal; apague os antigos à mão |
| Gate gira, mas não traciona (eject 1500 mm sem soltar o pré-gate; preload 5×1500 mm sem chegar ao hub) | filamento fora do aperto engrenagem/rolete (causa não confirmada) | reencaixar o filamento; testar `MMU_TEST_MOVE MOVE=30` |
| "Malformed command" no `klippy.log`, com `;` dentro do `MSG=` de um `RESPOND`, e a macro não roda (botão de secagem da HelixScreen, `SECAR_BOX`, 01/12/2026) | o Klipper lê `;` como começo de comentário, mesmo dentro de aspas: a linha fica com a aspa aberta | nada de `;` (nem `#`) em mensagens; `tests/test_macros.py` confere ([2.7](../2-instalador/07-print-start.md)) |
| Secagem pela HelixScreen não gira nenhum spool ("Spool rotation not enabled" no `mmu.log`) | a tela manda só `MMU_HEATER DRY=1 TEMP= TIMER=` (giro só no Happy Hare 4.2+) | patch E: a macro `MMU_HEATER` acrescenta os gates vazios com `ROTATE=1` ([4.1](01-uso-diario.md#secar-os-filamentos-na-box)) |
| Eject de outro gate com filamento na cabeça: "Operation not possible. Filament is loaded" | Happy Hare 3.4.2 exige sensor depois de cada engrenagem, que a box da Q2 não tem | [patch G](../2-instalador/10-ejetar-gate-livre.md) |
| Eject durante o print para o print ~16 s | o recuo vai até o filamento sair do sensor de entrada (~1,4 m) | patch G v2: com a linha do Orca, a ejeção espera o infill e é feita no bin ([2.10](../2-instalador/10-ejetar-gate-livre.md)) |
| `ultima.sh install eject` ou `reapply`: "Already patched" e `[xx]` | o script do patch G v2 de 01/12/2026 tratava "já instalado" como erro | corrigido: reinstalar segue sem erro |
| Fluidd/Mainsail marcam o Happy Hare como inválido em Atualizações (instalação pelo Ultima-Q2 1.2.0+) | o `~/Happy-Hare` é a cópia fixa de `third_party/`, sem `.git`, de propósito | normal; não atualize o Happy Hare pela interface ([third_party/VERSIONS.md](../../third_party/VERSIONS.md)) |

## Verificação rápida

- [ ] `http://<ip>/printer/info` → `state: ready`
- [ ] `MMU_SENSORS` responde sem derrubar o Klipper
- [ ] `http://<ip>/server/spoolman/status` → `spoolman_connected: true`
- [ ] `lane_data` com material e cor nos 4 lanes
- [ ] `BB_RFID_INFO READER=1` e `READER=2` → `Version=a1 TxControl=83`
- [ ] Orca: Device conectado; sincronização traz A1–A4 com as cores certas
- [ ] Orca: envio inicia a impressão

Ou rode `./scripts/check.sh` na impressora.

## Backups na impressora

- `/etc/apt/sources.list.bak`, `/etc/hosts.bak`
- `~/Happy-Hare/extras/mmu/*.bak`
- `~/klipper/klippy/extras/virtual_sdcard.py.*bak`
- `~/printer_data/config/moonraker.conf.pre_spoolman.bak`, `mmu/base/mmu_parameters.cfg.pre_spoolman.bak`
- `~/printer_data/config/printer.cfg.pre_bbrfid.bak`
