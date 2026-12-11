# 4.1 Uso no dia a dia

Manual de operação depois de tudo instalado ([PASSO-A-PASSO.md](../../PASSO-A-PASSO.md)). Onde cada comando roda:
- **Console** = console do Fluidd (`http://<IP_DA_IMPRESSORA>`) ou do Mainsail (`:100`);
- **SSH** = `ssh mks@<IP_DA_IMPRESSORA>`;
- **Tela** = HelixScreen, na impressora.

## Regra das fontes de dados

| Dado | Fonte |
| --- | --- |
| Temperaturas, velocidades, retração, purga: tudo o que é técnico | OrcaSlicer |
| Quantidade, cor, material, organização dos spools | Spoolman |
| Qual spool está em qual gate | Happy Hare (gate map), via RFID ou `MMU_GATE_MAP` |

Não preencha temperatura no Spoolman esperando que ela seja usada: com o [patch F](../2-instalador/08-temperatura-orca.md), o Happy Hare nunca a usa.

## Imprimir

1. **Opcional:** mande `M140 S<temperatura da mesa>` (Console) enquanto fatia. A mesa leva 3–6 min para chegar a 80 °C, e esse é o maior tempo do print start.
2. No Orca, sincronize os filamentos (aba Prepare → "Synchronize filament list from AMS") e envie.
3. O print start faz: home → bico a 140 °C → Z tilt → espera a mesa → malha → bico na temperatura do Orca → load/troca de filamento → linha de purga.

### Opções de print start (patch E)

| Console | Efeito |
| --- | --- |
| `ULTIMA_PRINT_OPTS` | mostra as opções atuais |
| `ULTIMA_PRINT_OPTS MESH=saved ONCE=1` | só no próximo print: carrega a malha salva, sem sondar (~155 s a menos) |
| `G29 MESH=full` | refaz a malha `default` da mesa inteira (mesa na temperatura de uso, ~10 min antes) |
| `ULTIMA_PRINT_OPTS UNLOAD=1` | volta a descarregar o filamento no fim do print |

Padrão: malha `adaptive` (só a área das peças) e filamento fica no bico no fim.

## Trocar ou colocar um spool (impressora parada)

1. Tire o spool antigo do slot, se houver. Se o filamento **desse gate** estiver carregado até o bico, descarregue antes (Tela → slot → Unload). Um gate que não é o da cabeça sai com **Eject** (Tela → slot → Eject), sem descarregar a cabeça ([patch G](../2-instalador/10-ejetar-gate-livre.md)).
2. Empurre a ponta do spool novo no slot até a box puxar sozinha. O Happy Hare pré-carrega e estaciona (`Filament detected and parked in gate n`).
3. **Com tag RFID:** o spool é atribuído ao gate durante o pré-carregamento (`gate n <- spool X (..., during preload)`). Se a tag não passou pelo leitor, aparece `no tag read for gate n during the preload`; para tentar de novo girando o spool: `BB_RFID_AUTO READER=<n> GATE=<g> TURN=feed` (leitor 1 = gates 0–1, leitor 2 = gates 2–3).
4. **Sem tag:** atribua à mão, com `MMU_GATE_MAP GATE=<g> SPOOLID=<id>` ou pela Tela.

## Tirar um spool durante o print (patch G)

É possível tirar um spool que o print **não usa**: Tela → slot → **Eject** (ou `MMU_EJECT GATE=<n>`).

- Gate usado pelo print: recusado ("Gate n is used by this print").
- G-code do Orca com a linha `_ULTIMA_ROLE ROLE={extrusion_role}` (preset do repositório): a ejeção espera o próximo infill esparso; o bico vai ao bin, a engrenagem recua (~16 s), o bico volta e o print segue. Mensagem: "Gate n will be ejected at the next sparse infill". Sem infill até o fim, ejeta quando o print termina.
- Sem essa linha no G-code, ou com `MMU_EJECT GATE=<n> NOW=1`: ejeta na hora, com o print parado onde estiver durante o recuo.
- Cancelar o que ficou agendado: `_ULTIMA_ROLE CLEAR=1`.

Detalhes: [../2-instalador/10-ejetar-gate-livre.md](../2-instalador/10-ejetar-gate-livre.md).

## Fim de spool durante o print (patch D)

A impressão continua com a sobra do tubo. Quando o sensor do extrusor fica vazio, a cabeça vai para a calha, empurra o resto pelo bico e pausa com o caminho limpo. O aviso aparece no Fluidd e na Tela: responda em um só.

1. Spool novo no slot; a box puxa e estaciona sozinha.
2. Atribua o spool novo: `MMU_GATE_MAP GATE=<g> SPOOLID=<id>` ou pela Tela. O RFID não lê com o print pausado.
3. **Unlock** (`MMU_UNLOCK`): o bico volta à temperatura da pausa. Espere chegar.
4. **Load** do gate (`MMU_CHANGE_TOOL TOOL=<n>`). Não use **Recover**.
5. Cor diferente, e a cor importa? Extrude 80–100 mm na calha: `M83` e depois `G1 E100 F180`.
6. **Resume.** A cabeça volta à posição salva, Z incluído.

Detalhes: [../2-instalador/09-fim-de-spool.md](../2-instalador/09-fim-de-spool.md).

## Pausa longa

- O aquecedor do bico desliga 10 min depois de uma pausa do Happy Hare; o Unlock religa.
- Depois de **20 h** de pausa (`timeout_pause: 72000`), desligam bico, mesa, câmara e ventiladores. Os motores **não** desligam: a posição se mantém. O risco é a peça soltar da mesa fria.
- **Nunca rode `G28` com uma peça na mesa:** o home do Z sonda com o bico no centro da mesa. Se a impressora reiniciar com um print pela metade, não improvise: o caminho é o power-loss resume (`RESUME_INTERRUPTED`) ou `SET_KINEMATIC_POSITION Z=<altura>` + home só de X e Y, e nenhum dos dois foi testado com o Happy Hare.

## Fim do print

- O filamento fica no bico. O próximo print só troca se começar com outra ferramenta.
- O idle shutdown desliga aquecedores, ventiladores (exaustor incluído) e motores 5 min depois, quando as temperaturas estiverem seguras.

## Secar os filamentos na box

Quem seca é o Happy Hare (`MMU_HEATER`), com o aquecedor e o sensor de umidade da box. Há duas formas:

- **Tela (HelixScreen):** na tela da box, toque no indicador de umidade (a gota com %). Abre a tela de umidade do filamento: predefinição por material, temperatura, minutos e Iniciar/Parar. No Happy Hare 3.4.2 (BunnyBox) ela **não mostra a opção de girar** (a HelixScreen só oferece giro em Happy Hare 4.2+ ou com eSpooler) e manda só `MMU_HEATER DRY=1 TEMP= TIMER=`. Com o patch E, esse comando passa por uma macro que acrescenta `GATES=<vazios> ROTATE=1`: **o botão da tela também gira os gates vazios**, igual ao `SECAR_BOX`. O console mostra "Secagem: gira os gates vazios (0)". Sem gate vazio, seca sem giro. Para desligar esse acréscimo: `ULTIMA_PRINT_OPTS DRY_ROTATE=off` (volta com `auto`).
- **Com giro: `SECAR_BOX`** (patch E). Seca a box inteira e **gira só os gates vazios**: num gate vazio, a engrenagem gira o spool direto; num gate com filamento, o Happy Hare faria só um vai-e-vem para não soltar a ponta, e a macro deixa esses parados. Sem gate vazio, seca sem giro. Pela lista de macros da HelixScreen ou pelo console:

```
SECAR_BOX                       ; 45 °C por 300 min
SECAR_BOX TEMP=60 TIMER=360     ; PETG
MMU_HEATER                      ; status
MMU_HEATER STOP=1               ; parar (ou Parar na tela de umidade)
```

Para girar um spool, tire o filamento do gate e prenda a ponta no spool. Limites do `mmu_parameters.cfg`: no máximo 65 °C (`heater_max_temp`: o Happy Hare recusa valores acima disso, então ABS e nylon não chegam à temperatura da tabela); giro a cada 5 min (`heater_rotate_interval`); meta de umidade 5% (`heater_default_humidity`), na prática, a secagem vai até o fim do tempo.

## Avisos comuns

| Aviso | Significado | O que fazer |
| --- | --- | --- |
| "Alert: Automatically heating extruder to mmu default temp" | o Happy Hare precisou aquecer sozinho (bico abaixo de 175 °C numa operação de filamento) | nada; com o patch F, usa a última temperatura do Orca do gate ou 215 °C |
| "Spool on gate n ran out and the filament left in the path has been printed" | fim de spool tratado pelo patch D | [Fim de spool](#fim-de-spool-durante-o-print-patch-d) |
| "no tag read for gate n during the preload" | a tag não passou pelo leitor no pré-carregamento | `BB_RFID_AUTO ... TURN=feed` ou atribuir à mão |

Mais casos: [02-problemas.md](02-problemas.md).

## Manutenção

Rode `~/Ultima-Q2/ultima.sh status` (SSH) depois de qualquer mudança: módulos, serviços, Spoolman e o mapa de gates.

**Com o instalador**, depois de qualquer item da tabela abaixo: `~/Ultima-Q2/ultima.sh reapply`. Ele sabe o que você instalou (o `status` marca com `*`) e reinstala só isso, com backup antes. Para atualizar o próprio Ultima-Q2: `ultima.sh update`.

Sem o instalador, à mão:

| Depois de… | Reaplique |
| --- | --- |
| atualizar ou reinstalar o Happy Hare / BunnyBox | `apply_patches.sh` (A, B), `install_runout.sh` (D), `install_orcatemp.sh` (F), `install_eject.sh` (G) |
| reinstalar o AIO ou rodar o Revert | todos: `apply_patches.sh`, `install_runout.sh`, `install_printstart.sh`, `install_orcatemp.sh`, `install_eject.sh`, e confira o `bb_rfid.cfg` |
| atualizar o Klipper (só acontece com firmware da QIDI) | `apply_patches.sh` (C), `install_rfid.sh` |
| atualizar o firmware da QIDI | não faça; ver [../1-downgrade/01-por-que-1.1.1.md](../1-downgrade/01-por-que-1.1.1.md) |

Patch em Python (A, B, C, D, F, G, RFID) → `sudo systemctl restart klipper`. Só config (E, `bb_rfid.cfg`, `mmu_parameters.cfg`) → `FIRMWARE_RESTART` basta.

Backups: o instalador guarda os 10 mais recentes em `~/ultima-backups` e os restaura com `ultima.sh restore`.

Limpeza ocasional (SSH, em `~/printer_data/config`): o `SAVE_CONFIG_QD` cria um `printer-AAAAMMDD_HHMMSS.cfg` por print. Para manter só os 3 mais recentes: `ls -1t printer-2026*.cfg | tail -n +4 | xargs -r rm` (confira antes com `ls -1t printer-2026*.cfg`).
