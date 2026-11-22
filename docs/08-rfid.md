# 8. RFID na QIDI Box (sem alterar o firmware da box)

A box da Q2 Combo tem **2 leitores FM17550** (ISO14443A); cada um atende 2 slots:

| Leitor | CS | Slots (box) | Gates (Happy Hare) |
| --- | --- | --- | --- |
| 1 | `mmu:PC6` | 1–2 | 0–1 |
| 2 | `mmu:PC7` | 3–4 | 2–3 |

O firmware da QIDI só lê tags no formato QIDI; com o BunnyBox, o RFID fica desligado. O projeto [Valve Oil](https://github.com/thelegendtubaguy/Valve-Oil) lê vários formatos, mas **regrava a box** com um firmware próprio, feito a partir do firmware de box USB `02.03.01.21` da Max 4/Plus 5 ([BOX_FIRMWARE.md](https://github.com/thelegendtubaguy/Valve-Oil/blob/main/firmware/BOX_FIRMWARE.md)). A box da Q2 roda outro firmware (`KLP_MCU_MKS_V2_1.1.3`), então isso não se aplica a ela.

## Por que funciona sem mexer no firmware

1. O pacote oficial [Q2_V1.1.1](https://github.com/QIDITECH/QIDI_Q2/releases/tag/Q2_V1.1.1) contém o firmware exato da box (`home/mks/mcu_box_to_v2_1.1.3.bin`, dentro do `.deb` SOC). O dicionário de comandos embutido nele (81 comandos) inclui o **SPI genérico do Klipper**: `spi_transfer oid=%c data=%*s` e `spi_send`.
2. O módulo da QIDI (`box_rfid.so`, só compilado) cria o barramento com `MCU_SPI_from_config` e registra o leitor com `config_fm17550 oid=%d spi_oid=%d`.
3. Com `spi_transfer`, o Python do Klipper lê/escreve qualquer registrador do FM17550 (mapa compatível com o MFRC522, o mesmo usado pelo Valve Oil).
4. **Pegadinha descoberta no teste:** sem o comando da QIDI (`config_fm17550` + `fm17550_init_cb`), os leitores ficam desligados e respondem `0xFF`. O módulo chama a inicialização da QIDI antes de usar o SPI.

## Arquivos

| Arquivo | Destino |
| --- | --- |
| `rfid/bb_rfid.py` | `~/klipper/klippy/extras/` |
| `rfid/bb_rfid_formats.py` | `~/klipper/klippy/extras/` |
| `rfid/bb_rfid_catalog.json` | `~/printer_data/config/` |
| `rfid/bb_rfid.cfg` | `~/printer_data/config/` + `[include bb_rfid.cfg]` no topo do `printer.cfg` |

```bash
cd ~/Ultima-Q2
./scripts/install_rfid.sh
sudo systemctl restart klipper
```

Edite `spoolman_url` em `~/printer_data/config/bb_rfid.cfg` para o seu servidor.

## Configuração (`bb_rfid.cfg`)

```ini
[bb_rfid 1]
cs_pin: mmu:PC6
gates: 0,1
spoolman_url: http://<IP_DO_SPOOLMAN>:7912
catalog: ~/printer_data/config/bb_rfid_catalog.json
auto: True            # ler sozinho ao inserir filamento
auto_seconds: 60      # (turn: hand) tempo para girar o spool à mão
auto_create: True     # criar vendor/filamento/spool no Spoolman para tags de marca novas
turn: feed            # feed = avança o filamento para girar o spool; hand = você gira
turn_length: 600      # mm máximos de avanço (abaixo do bowden calibrado, 752.7)
```

(O mesmo para `[bb_rfid 2]` com `mmu:PC7` e `gates: 2,3`.)

## Comandos

| Comando | Para quê |
| --- | --- |
| `BB_RFID_INFO READER=n` | registradores do leitor (esperado: `Version=a1 TxControl=83`) |
| `BB_RFID_SCAN READER=n [TRIES=]` | só UID/ATQA/SAK |
| `BB_RFID_READ READER=n [TRIES=]` | lê e decodifica; salva `bb_rfid_<UID>_<hora>.json` em logs |
| `BB_RFID_LINK READER=n GATE=g` | vincula a tag ao spool que está mapeado no gate (Spoolman) |
| `BB_RFID_ASSIGN READER=n GATE=g [CREATE=1]` | lê a tag, acha o spool no Spoolman, `MMU_GATE_MAP` |
| `BB_RFID_AUTO READER=n GATE=g [TURN=feed\|hand]` | leitura automática (também disparada pela inserção) |

## Formatos

| Formato | Tipo de tag | Como lê | Testado com tag real |
| --- | --- | --- | --- |
| NTAG em branco | NTAG213/215/216 | UID → Spoolman | **sim** (NTAG215) |
| Bambu Lab | MIFARE Classic | senha por setor = HKDF-SHA256(UID) | não (senha conferida contra 2 implementações) |
| Creality | MIFARE Classic | senha AES do UID, dados AES | não |
| Anycubic, Elegoo, TigerTag, OpenTag3D | NTAG | layouts do Valve Oil | não |
| OpenSpool | NTAG (NDEF `application/json`) | JSON | não |
| OpenPrintTag | NFC-V | **não suportado** (o FM17550 não fala NFC-V) | — |

## Integração com Spoolman (API de tags do 0.27)

1. `POST /api/v1/tag/scan` → `matched_spool_id` (e transmite a leitura para a interface do Spoolman).
2. Bambu: se a tag não estiver vinculada, procura `GET /api/v1/spool?lot_nr=<tray_uid>` (o UID de bandeja, igual nas duas tags do mesmo spool) e vincula esta tag também.
3. Tag de marca sem spool: com `auto_create`/`CREATE=1`, cria vendor, filamento (densidade típica por material) e spool (`lot_nr` = tray UID na Bambu) e vincula a tag.
4. `MMU_GATE_MAP GATE=g SPOOLID=id` → com o [patch B](04-patches.md) o Orca recebe na sincronização.

## Fluxo automático

1. Você insere o filamento; o Happy Hare faz o **pré-carregamento normal**.
2. Só se o pré-carregamento terminar com sucesso (gate status 1/2), o `bb_rfid` **avança o filamento** em passos de 15 mm (até `turn_length`), lendo o leitor entre passos. Puxar o filamento gira o spool. É o mesmo princípio do `READ_RFID` da QIDI na box da Max 4, que, segundo a [engenharia reversa do Valve Oil](https://github.com/thelegendtubaguy/Valve-Oil/blob/main/openspec/observations/qidi-box/material-metadata.md), leva o filamento do slot em direção ao hub enquanto o leitor está ligado.
3. Achou a tag: para, **recua exatamente o que avançou** e atribui o spool ao gate.
4. Proteções: um disparo por inserção (o sensor de pré-gate oscila ao inserir), 15 s de intervalo mínimo por gate, ignora a tag do spool do outro gate do mesmo leitor, nunca roda imprimindo, não roda com filamento carregado no extrusor.

Validado em 22/11/2026: inserção → pré-carregamento → tag lida após 150 mm → recuo de 150 mm → `gate 3 <- spool 17`.

## Tags para spools sem RFID (recomendado)

O chip em branco vira só um identificador; os dados ficam no Spoolman.

1. Cadastre o spool no Spoolman.
2. Cole o chip na lateral do spool **virada para dentro da box** (tags do lado oposto ao leitor nunca são lidas).
3. Carregue o spool num gate e `MMU_GATE_MAP GATE=<g> SPOOLID=<id>`.
4. `BB_RFID_LINK READER=<n> GATE=<g>` (uma vez).

Daí em diante o spool é reconhecido em qualquer slot. Para reaproveitar o chip, vincule-o a outro spool.

## Limitações conhecidas

- A tag precisa ficar na face voltada para o leitor.
- Com o filamento carregado, só o avanço gira o spool (com o spool solto nos roletes, girar o motor para trás também gira, segundo as observações do Valve Oil; não usado aqui).
- Uma atualização do Klipper da QIDI apaga os `.py` de `extras/`: rode `install_rfid.sh` de novo.

## Referências

- [Valve Oil — box_rfid.py, firmware/BOX_FIRMWARE.md, observações de hardware da QIDI Box](https://github.com/thelegendtubaguy/Valve-Oil)
- [Bambu-Research-Group/RFID-Tag-Guide](https://github.com/Bambu-Research-Group/RFID-Tag-Guide)
- [OpenSpool](https://github.com/spuder/OpenSpool)
- [Spoolman](https://github.com/Donkie/Spoolman)
