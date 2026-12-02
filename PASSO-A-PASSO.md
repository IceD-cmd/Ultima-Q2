# Passo a passo (manual de instalação)

Roteiro na ordem certa, do firmware novo da QIDI até a impressora pronta para uso. Cada etapa aponta para o documento com os detalhes. **Não pule etapas e não mude configs fora do roteiro**: os problemas deste projeto quase sempre vieram de mexer antes da hora.

Antes de começar, leia [docs/00-por-que-1.1.1.md](docs/00-por-que-1.1.1.md): o que se ganha, o que se perde e por que a impressora fica na 1.1.1. Depois da instalação, o uso diário está em [docs/13-uso-diario.md](docs/13-uso-diario.md).

## O que você vai precisar

- Um **PC com Windows ou Linux** para o flash da eMMC ([Windows](docs/01-downgrade-windows.md): RKDevTool; [Linux](docs/01-downgrade-linux.md): `upgrade_tool`, o que o autor usou) e um **cabo USB-A → USB-C de dados**.
- Um **pendrive** que possa ser formatado em FAT32.
- Acesso ao **roteador**, para bloquear a internet da impressora e fixar o IP dela.
- Opcional: um **servidor com Docker** na rede local para o Spoolman (0.27+).
- **OrcaSlicer 2.5.2** no computador onde você fatia.
- Opcional, para o RFID: tags NTAG215 (duas por spool sem tag de fábrica).
- Tempo: o downgrade e o AIO levam algumas horas; a calibração, mais uma tarde.

Etapas obrigatórias: 1 a 8 (a 7, Spoolman, é opcional). Opcionais: 9 a 13, em qualquer ordem, depois da 8.

**Com o instalador** ([docs/14-instalador.md](docs/14-instalador.md)): depois da etapa 2, as etapas 3, 4, 5, 7 e 9–13 viram comandos do `ultima.sh` (indicados em cada etapa como **Instalador**). As checagens manuais de cada etapa continuam valendo.

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IceD-cmd/Ultima-Q2/main/install.sh)
# sem GitHub na impressora: scp -r Ultima-Q2 mks@<IP_DA_IMPRESSORA>:~/  e depois  ~/Ultima-Q2/ultima.sh
```

Onde cada comando roda:
- **PC** = o computador usado no flash;
- **SSH** = terminal na impressora (`ssh mks@<IP_DA_IMPRESSORA>`, senha `makerbase`);
- **Console** = console do Fluidd (`http://<IP_DA_IMPRESSORA>`) ou do Mainsail (`:100`).

---

## Etapa 1 — Preparação (firmware atual, ainda intocado)

- [ ] Bloqueie a internet da impressora no roteador e fixe o IP dela no DHCP.
- [ ] Faça backup das configs (**PC**): `scp -r qidi@<IP_DA_IMPRESSORA>:~/printer_data/config ./q2-backup-$(date +%F)`
- [ ] Anote o z-offset.
- [ ] Baixe a imagem de fábrica e o `Q2_V1.1.1.zip`, mais a ferramenta de gravação: **Windows**, DriverAssistant v5.12 + RKDevTool; **Linux**, `upgrade_tool`.
- [ ] Prepare o pendrive FAT32 com a pasta `QD_Update` (os 3 arquivos do zip).

Detalhes: [docs/01-downgrade-windows.md](docs/01-downgrade-windows.md), seções 0–3, ou [docs/01-downgrade-linux.md](docs/01-downgrade-linux.md), seções 0–3.

## Etapa 2 — Downgrade para a 1.1.1

- [ ] Conecte o PC na porta USB-C da placa (painel da parede esquerda), ligue a impressora.
- [ ] **Windows**: RKDevTool, aba de firmware → selecione o `.img` → **Switch** → **Upgrade** até 100%.
- [ ] **ou Linux**: `adb reboot loader` → `sudo ./upgrade_tool ld` → só siga com `Mode=Loader` → `sudo ./upgrade_tool uf <imagem>.img` (nunca `lf`/`ef`).
- [ ] Pendrive → tela: Configurações → Sistema → Verificar atualizações → **Offline**.
- [ ] Confira: tela mostra **1.1.1** e o SSH entra como `mks`.
- [ ] Teste a box (carregar/ejetar cada slot) **antes** de qualquer mod.

Detalhes: [docs/01-downgrade-windows.md](docs/01-downgrade-windows.md), seções 4–7, ou [docs/01-downgrade-linux.md](docs/01-downgrade-linux.md), seções 4–7.

## Etapa 3 — Base do sistema

**Instalador:** `ultima.sh base` (menu 2).

- [ ] **SSH**: corrija o `/etc/apt/sources.list` e rode `sudo apt update && sudo apt install -y git`.
- [ ] **SSH**: bloqueie a nuvem da QIDI no `/etc/hosts`.
- [ ] Libere temporariamente o acesso da impressora ao GitHub no roteador (precisa até o fim da etapa 5).

Detalhes: [docs/02-base.md](docs/02-base.md).

## Etapa 4 — AIO do superuser

**Instalador:** `ultima.sh aio` (menu 3): baixa o AIO da fonte original e abre o menu dele; depois, `ultima.sh doctor`.

- [ ] Tire o filamento da box e do hotend.
- [ ] **SSH** (como `mks`, sem `sudo`): `bash <(curl -fsSL https://raw.githubusercontent.com/Camden-Winder/Qidi-Q2-superuser/main/Q2/aio_menu.sh)`
- [ ] Opção **1** (BunnyBox + HelixScreen) → opção **7** (Mainsail) → opção **9** (Health Check).
- [ ] **Console**: `FIRMWARE_RESTART`.
- [ ] **SSH**: `grep gate_homing_endstop ~/printer_data/config/mmu/base/mmu_parameters.cfg` → tem que dar `mmu_gate`.

Detalhes: [docs/03-superuser-aio.md](docs/03-superuser-aio.md).

## Etapa 5 — ⚠️ Patches (agora, antes de calibrar)

**Instalador:** `ultima.sh install core` (ou `install recommended`, que já inclui E e F).

**Momento certo:** logo depois do AIO e **antes** de qualquer calibração, Spoolman ou Orca. Motivo:

| Patch | Sem ele, falha em |
| --- | --- |
| A — `MMU_SENSORS` | etapa 6 (o teste de sensores derruba o Klipper) |
| B — `lane_data` | etapas 7–8 (o Orca recebe gate `UNKNOWN`/sem cor) |
| C — `virtual_sdcard` | etapa 8 (o Orca envia mas não imprime) |

- [ ] **SSH**:

```bash
git clone https://github.com/IceD-cmd/Ultima-Q2.git ~/Ultima-Q2
cd ~/Ultima-Q2
./scripts/apply_patches.sh
sudo systemctl restart klipper
```

- [ ] Resultado esperado: três `[ok] applied`. Se aparecer `[FAIL]`, **pare**: sua versão do Happy Hare ou do Klipper é diferente da testada e o patch precisa ser adaptado à mão ([docs/04-patches.md](docs/04-patches.md)).
- [ ] Confirme: `./scripts/check.sh` → as três linhas de patch com `[ok]`.

> `FIRMWARE_RESTART` não carrega código Python novo. Depois de patch, sempre `sudo systemctl restart klipper`.

**Reaplique os patches** (o mesmo comando, é seguro rodar de novo) sempre que:
- rodar o **Revert** ou reinstalar o AIO;
- atualizar o BunnyBox/Happy Hare;
- atualizar o firmware da QIDI.

Se a impressora não puder acessar o GitHub, copie a pasta pelo PC: `scp -r Ultima-Q2 mks@<IP_DA_IMPRESSORA>:~/`

## Etapa 6 — Calibração

Na ordem:

- [ ] **Console**: `MMU_SENSORS` e carregue um filamento no slot 1: o sensor de gate deve disparar. Não troque pinos.
- [ ] Calibre a engrenagem (gate 0, salvar para todos) e o bowden.
- [ ] `MMU_PRELOAD` em cada gate.
- [ ] Input shaper, Z tilt, malha, PID da mesa e do bico (`SAVE_CONFIG` em cada um).

Valores de referência: [docs/05-calibracao.md](docs/05-calibracao.md).

## Etapa 7 — Spoolman (opcional)

O Spoolman é opcional: a impressora, o Happy Hare e o Orca funcionam sem ele. Só o RFID (etapa 9) depende dele.

**Sem Spoolman:** `ultima.sh spoolman off` (menu 6 → 2). O instalador para de pedir e de acusar a falta dele, e o `install all` deixa o RFID de fora. Pule para a etapa 8; as cores e materiais de cada gate você define na tela ou com `MMU_GATE_MAP GATE=<n> MATERIAL=<m> COLOR=<hex>`.

**Com Spoolman:** `ultima.sh spoolman http://<IP_DO_SPOOLMAN>:7912` (menu 6 → 1) faz a parte da impressora; o servidor e o CORS continuam à mão.

- [ ] Suba o Spoolman (0.27+) num servidor e libere o CORS.
- [ ] **SSH**: acrescente `[spoolman]` ao `moonraker.conf` e `spoolman_support: push` ao `mmu_parameters.cfg`.
- [ ] **SSH**: `sudo systemctl restart moonraker` → **Console**: `FIRMWARE_RESTART`.
- [ ] **Console**: `MMU_GATE_MAP GATE=<n> SPOOLID=<id>` para cada gate.
- [ ] Confira `http://<IP_DA_IMPRESSORA>/server/database/item?namespace=lane_data`: cada lane com `material` e `color` (isso depende do patch B).

Detalhes: [docs/06-spoolman.md](docs/06-spoolman.md).

## Etapa 8 — OrcaSlicer

- [ ] Importe o preset de `orca/` e troque o `print_host` pelo IP da impressora.
- [ ] Printer settings → Printer Agent = **Moonraker**.
- [ ] Aba Device → conectar por IP, Access Code em branco.
- [ ] Prepare → sincronizar filamentos: A1–A4 com as cores certas.
- [ ] Envie uma impressão de teste: ela tem que **começar** (isso depende do patch C).

Detalhes: [docs/07-orcaslicer.md](docs/07-orcaslicer.md).

## Etapa 9 — RFID (opcional)

**Instalador:** `ultima.sh install rfid` (menu 5); o endereço do Spoolman é preenchido sozinho a partir do `moonraker.conf`.

Pré-requisitos: etapas 6–8 funcionando (pré-carregamento OK em todos os gates, **Spoolman conectado**: o RFID identifica o spool no Spoolman, então não serve sem ele).

- [ ] **SSH**:

```bash
cd ~/Ultima-Q2
./scripts/install_rfid.sh
nano ~/printer_data/config/bb_rfid.cfg     # troque <IP_DO_SPOOLMAN> nas duas seções
sudo systemctl restart klipper
```

- [ ] **Console**: `BB_RFID_INFO READER=1` e `READER=2` → `Version=a1 TxControl=83`.
- [ ] Para cada spool sem tag de fábrica: cole **um chip NTAG em cada face** (o leitor só lê a face voltada para ele), carregue o spool, `MMU_GATE_MAP GATE=<g> SPOOLID=<id>`, e `BB_RFID_LINK READER=<n> GATE=<g>` uma vez para cada chip (vire o spool entre um e outro).
- [ ] Teste: tire e recoloque um spool com tag. A tag é lida durante o pré-carregamento, que já gira o spool. Se ela não passar pelo leitor nesse tempo, nada mais se move e o mapeamento fica como estava; para girar o spool e ler de novo: `BB_RFID_AUTO READER=<n> GATE=<g> TURN=feed`.

Reinstale com o mesmo script depois de qualquer atualização do Klipper da QIDI.

Detalhes: [docs/08-rfid.md](docs/08-rfid.md).

## Etapa 10 — Fim de spool: imprimir a sobra do tubo (opcional)

**Instalador:** `ultima.sh install runout` (menu 5).

Sem isso, quando um spool acaba a impressão pausa e ~80 cm de filamento ficam presos no tubo.

- [ ] **SSH** (fora de impressão):

```bash
cd ~/Ultima-Q2
./scripts/install_runout.sh
sudo systemctl restart klipper
```

- [ ] Teste numa peça simples cortando o filamento antes da entrada da box.

Reaplique depois de qualquer atualização do Happy Hare. Com o patch perdido e os parâmetros ainda no `[mmu]`, o Klipper não sobe.

Detalhes: [docs/10-runout.md](docs/10-runout.md).

## Etapa 11 — Print start (opcional)

**Instalador:** `ultima.sh install printstart` (menu 5).

Malha `adaptive`/`saved`/`full` por print, aquecer no bin depois da malha, troca no meio do print direto para a faca, mesa desce 70 mm no fim, filamento fica no bico no fim do print (padrão), secagem da box girando os gates vazios (também pelo botão da HelixScreen) e correção do exaustor no idle shutdown.

- [ ] **SSH** (fora de impressão):

```bash
cd ~/Ultima-Q2
./scripts/install_printstart.sh
sudo systemctl restart klipper
```

- [ ] **Console**: `ULTIMA_PRINT_OPTS` → mostra as opções atuais.
- [ ] Mesa na temperatura de uso por ~10 min, depois `G29 MESH=full` para ter uma malha `default` atual.

Reaplique depois de reinstalar o AIO.

Detalhes: [docs/11-print-start.md](docs/11-print-start.md).

## Etapa 12 — Temperatura só do OrcaSlicer (opcional)

**Instalador:** `ultima.sh install orcatemp` (menu 5).

Quando o Happy Hare aquece o bico sozinho (load/unload pela tela com o bico frio), usa a última temperatura do Orca para aquele gate, ou 215 °C; nunca a do Spoolman.

- [ ] **SSH** (fora de impressão):

```bash
cd ~/Ultima-Q2
./scripts/install_orcatemp.sh
sudo systemctl restart klipper
```

Reaplique depois de qualquer atualização do Happy Hare.

Detalhes: [docs/12-temperatura-orca.md](docs/12-temperatura-orca.md).

## Etapa 13 — Ejetar gate livre, inclusive imprimindo (opcional)

**Instalador:** `ultima.sh install eject` (menu 5).

Eject de um gate que não é o da cabeça, sem descarregar a cabeça. Durante o print, só gates que o print não usa; com a linha `_ULTIMA_ROLE ROLE={extrusion_role}` no Orca (já no preset), a ejeção espera o próximo infill e é feita com o bico no bin.

- [ ] **SSH** (fora de impressão):

```bash
cd ~/Ultima-Q2
./scripts/install_eject.sh
sudo systemctl restart klipper
```

- [ ] Teste parado: filamento na cabeça, `MMU_EJECT GATE=<outro gate>` → só esse gate recua.

Reaplique depois de qualquer atualização do Happy Hare.

Detalhes: [docs/15-ejetar-gate-livre.md](docs/15-ejetar-gate-livre.md).

## Etapa 14 — Fechamento

- [ ] **SSH**: `~/Ultima-Q2/ultima.sh status` (ou `scripts/check.sh`) → os módulos escolhidos `instalado`, Klipper `ready`, Spoolman conectado.
- [ ] Volte a bloquear a internet da impressora no roteador.
- [ ] Orca: File → Export → Export Preset Bundle (backup).
- [ ] **Não atualize** firmware, AIO ou BunnyBox sem planejar reaplicar a etapa 5 (e a 9, se usar RFID, a 10, se usar o patch D, a 11, se usar o patch E, a 12, se usar o patch F, e a 13, se usar o patch G: `ultima.sh reapply` faz todas).

Pronto para usar: [docs/13-uso-diario.md](docs/13-uso-diario.md) (imprimir, trocar spool, fim de spool, pausas, o que reaplicar depois de cada atualização).

Deu problema? [docs/09-problemas.md](docs/09-problemas.md).
