# 2.11 RFID na QIDI Box (sem alterar o firmware da box)

> **Precisa do Spoolman.** O módulo identifica o spool no Spoolman e o atribui ao gate; sem Spoolman, as tags são lidas, mas nada é atribuído. Com `ultima.sh spoolman off`, o instalador recusa `install rfid` e o `install all` deixa este módulo de fora ([2.6](06-spoolman.md)).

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
4. **Armadilha descoberta no teste:** sem o comando da QIDI (`config_fm17550` + `fm17550_init_cb`), os leitores ficam desligados e respondem `0xFF`. O módulo chama a inicialização da QIDI antes de usar o SPI.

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
turn: none            # sem tag no pré-carregamento: none = nada (padrão); feed = avança o filamento para girar o spool; hand = você gira
turn_length: 600      # (TURN=feed) mm máximos de avanço (abaixo do bowden calibrado, 752.7)
turn_speed: 40        # (TURN=feed) mm/s do avanço de leitura (10–120)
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
| `BB_RFID_AUTO READER=n GATE=g [TURN=none\|feed\|hand]` | leitura automática (também disparada pela inserção); à mão, `TURN=feed` gira o spool de novo e `TURN=none` só lê o que está na frente do leitor (3 s) |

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
4. `MMU_GATE_MAP GATE=g SPOOLID=id` → com o [patch B](04-patches-obrigatorios.md), o Orca recebe o spool na sincronização.

## Fluxo automático

1. Você insere o filamento. O Happy Hare faz o **pré-carregamento normal**, e o `bb_rfid` lê o leitor **durante** o pré-carregamento, que já puxa filamento e gira o spool.
2. **Se a tag passou pelo leitor nesse tempo**, o spool é atribuído ao gate na hora (`gate N <- spool X (..., during preload)`), sem nenhum movimento extra.
3. **Se não passou**, com `turn: none` (padrão desde 28/11/2026; instalado na impressora em 28/11, ainda não testado com um spool real) nada mais se move: o console mostra `no tag read for gate N during the preload; gate mapping unchanged` e o mapeamento fica como estava. Para tentar de novo girando o spool: `BB_RFID_AUTO READER=<n> GATE=<g> TURN=feed`.
   Com `turn: feed` (o padrão até 28/11/2026), se o pré-carregamento terminou bem (gate status 1/2), o `bb_rfid` avança o filamento de forma contínua até `turn_length` (blocos de `turn_step` = 100 mm, enfileirados direto na função de movimento do Happy Hare para o motor não parar), lendo enquanto o spool gira, com progresso no console a cada ~150 mm. Ao achar a tag, ele para; no fim, **recua exatamente o que avançou**. Tirar o filamento interrompe. Puxar o filamento para girar o spool é o mesmo princípio do `READ_RFID` da QIDI na box da Max 4, que, segundo a [engenharia reversa do Valve Oil](https://github.com/thelegendtubaguy/Valve-Oil/blob/main/openspec/observations/qidi-box/material-metadata.md), leva o filamento do slot em direção ao hub com o leitor ligado.
4. Ao fim de cada leitura, a antena do leitor é desligada.

Proteções: um disparo por inserção (o sensor de pré-gate oscila ao inserir), 15 s de intervalo mínimo por gate, nunca roda imprimindo, não roda com filamento carregado no extrusor. A tag do spool do **outro gate do mesmo leitor** (o leitor enxerga os dois) é ignorada, exceto quando aquele gate está vazio ou teve o filamento retirado desde a atribuição; assim, trocar spools entre os dois gates de um leitor funciona. Essa informação de "retirado" fica só na memória: depois de reiniciar o Klipper com spools trocados, rode `BB_RFID_AUTO READER=<n> GATE=<g>`.

Validado na impressora do autor em 22/11/2026:
- inserção → tag lida durante o avanço (150 mm) → recuo de 150 mm → `gate 3 <- spool 17`;
- spool sem tag: leitura no pré-carregamento (14,8 s) sem tag → avanço de 600 mm em 16 s → recuo → mapeamento mantido;
- `BB_RFID_SCAN` volta a achar a tag depois do desligamento da antena.

Ainda não testado em hardware: atribuição durante o pré-carregamento e troca de spools entre os gates de um leitor (testadas só em simulação).

## Uma tag em cada face do spool

Cada leitor atende dois slots vizinhos (1–2 e 3–4), e só lê a tag que está na face do spool **voltada para ele**. Confirmado na impressora: a mesma tag lida no slot 4 não era lida no slot 3 sem virar o spool. Por isso os spools da Bambu têm tag nas duas faces. A posição física exata do leitor não está documentada pela QIDI.

**Use duas tags por spool, uma em cada face.** O Spoolman guarda uma lista de tags por spool.

## Tags para spools sem RFID (recomendado)

O chip em branco vira só um identificador; os dados ficam no Spoolman.

1. Cadastre o spool no Spoolman.
2. Cole um chip NTAG em **cada face** do spool.
3. Carregue o spool num gate e rode `MMU_GATE_MAP GATE=<g> SPOOLID=<id>`.
4. Com uma face voltada para o leitor: `BB_RFID_LINK READER=<n> GATE=<g>`. Se não achar a tag, gire o spool um pouco com a mão e repita.
5. Vire o spool (ou leve-o ao outro slot do mesmo leitor) e repita o passo 4 para o segundo chip.

Daí em diante, o spool é reconhecido em qualquer slot. Para reaproveitar o chip, vincule-o a outro spool.

## Limitações conhecidas

- Só a tag na face voltada para o leitor é lida (por isso, duas tags por spool).
- Com o filamento carregado, só o avanço gira o spool (com o spool solto nos roletes, girar o motor para trás também gira, segundo as observações do Valve Oil; não usado aqui).
- Uma atualização do Klipper da QIDI apaga os `.py` de `extras/`: rode `install_rfid.sh` de novo.

## Referências

- [Valve Oil — box_rfid.py, firmware/BOX_FIRMWARE.md, observações de hardware da QIDI Box](https://github.com/thelegendtubaguy/Valve-Oil)
- [Bambu-Research-Group/RFID-Tag-Guide](https://github.com/Bambu-Research-Group/RFID-Tag-Guide)
- [OpenSpool](https://github.com/spuder/OpenSpool)
- [Spoolman](https://github.com/Donkie/Spoolman)
