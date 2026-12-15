# Passo a passo

São três partes, nesta ordem:

| Parte | O que é | Onde roda | Tempo |
| --- | --- | --- | --- |
| **1. Downgrade** | regravar a impressora no firmware oficial 1.1.1 | PC (Windows ou Linux) + pendrive | ~1 h |
| **2. Instalador** | tudo o que vai na impressora, num lugar só: base do sistema, AIO do superuser (Happy Hare/BunnyBox, HelixScreen, Mainsail), patches do Ultima-Q2, Spoolman, módulos opcionais | impressora, pelo `ultima.sh` | algumas horas, com a calibração |
| **3. OrcaSlicer** | preset, conexão, sincronização dos gates, primeiro print | PC onde você fatia | ~15 min |

Antes de começar, leia [docs/1-downgrade/01-por-que-1.1.1.md](docs/1-downgrade/01-por-que-1.1.1.md): o que se ganha, o que se perde e por que a impressora fica na 1.1.1. Depois de instalar, o uso diário está em [docs/4-uso/01-uso-diario.md](docs/4-uso/01-uso-diario.md).

**Não pule etapas e não mude configs fora do roteiro**: quase todos os problemas deste projeto vieram de mexer em algo antes da hora.

## O que você vai precisar

- Um **PC com Windows ou Linux** e um **cabo USB-A → USB-C de dados**, para gravar a eMMC.
- Um **pendrive** que possa ser formatado em FAT32.
- Acesso ao **roteador**: bloquear a internet da impressora, liberar o GitHub durante a instalação, fixar o IP dela.
- **OrcaSlicer 2.5.2** no PC onde você fatia.
- Opcional: um servidor com Docker na rede para o **Spoolman** (0.27+); tags NTAG215 para o **RFID** (que depende do Spoolman).

Onde cada comando roda:
- **PC** = o computador usado no flash;
- **SSH** = terminal na impressora (`ssh mks@<IP_DA_IMPRESSORA>`, senha de fábrica `makerbase`, que o passo 1 troca);
- **Console** = console do Fluidd (`http://<IP_DA_IMPRESSORA>`), do Fluidd oficial (`:81`, se instalado) ou do Mainsail (`:100`).

---

# Parte 1 — Downgrade para a 1.1.1

Guia completo: [Windows](docs/1-downgrade/02-downgrade-windows.md) ou [Linux](docs/1-downgrade/02-downgrade-linux.md).

## 1.1 Preparação (firmware atual mais novo que 1.1.1)

- [ ] (Opcional) Bloqueie a internet da impressora no roteador e fixe o IP dela no DHCP.
- [ ] Faça backup das configs (**PC**): `scp -r qidi@<IP_DA_IMPRESSORA>:~/printer_data/config ./q2-backup-$(date +%F)`
- [ ] Anote o z-offset.
- [ ] Baixe a imagem de fábrica e o `Q2_V1.1.1.zip`, mais a ferramenta de gravação: **Windows**, DriverAssistant v5.12 + RKDevTool; **Linux**, `upgrade_tool`.
- [ ] Prepare o pendrive FAT32 com a pasta `QD_Update` (os 3 arquivos do zip).

## 1.2 Gravar e atualizar

- [ ] Conecte o PC à porta USB-C da placa (painel da parede esquerda) e ligue a impressora.
- [ ] **Windows**: RKDevTool, aba de firmware → selecione o `.img` → **Switch** → **Upgrade** até 100%.
- [ ] **ou Linux**: `adb reboot loader` → `sudo ./upgrade_tool ld` → só siga com `Mode=Loader` → `sudo ./upgrade_tool uf <imagem>.img` (nunca `lf`/`ef`).
- [ ] Pendrive → tela: Configurações → Sistema → Verificar atualizações → **Offline**.

## 1.3 Conferir

- [ ] A tela mostra **1.1.1** e o SSH entra como `mks`.
- [ ] Teste a box (carregar/ejetar cada slot) **antes** de qualquer mod.

---

# Parte 2 — Instalador (`ultima.sh`)

Tudo o que vai na impressora sai do instalador: o que é de terceiros (o AIO do Qidi-Q2-superuser, que traz o Happy Hare/BunnyBox, a HelixScreen e o Mainsail, todos em versões fixas: [third_party/VERSIONS.md](third_party/VERSIONS.md)) e os patches do Ultima-Q2. Guia do instalador: [docs/2-instalador/01-instalador.md](docs/2-instalador/01-instalador.md).

## 2.1 Abrir o instalador

- [ ] Libere o acesso da impressora ao GitHub no roteador (até o fim desta parte).
- [ ] **SSH**, como `mks` (nunca root):

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IceD-cmd/Ultima-Q2/main/install.sh)
```

Sem GitHub na impressora: no PC, `scp -r Ultima-Q2 mks@<IP_DA_IMPRESSORA>:~/`; na impressora, `~/Ultima-Q2/ultima.sh`.

## 2.2 Instalação guiada

- [ ] No menu, **`i` (instalação guiada)**, ou direto: `~/Ultima-Q2/ultima.sh setup`.

Ela faz os passos abaixo, nesta ordem. O que já estiver feito é pulado; se parar no meio (ou na calibração), rode `ultima.sh setup` de novo, e ela continua dali. Antes de cada mudança, faz backup em `~/ultima-backups`.

| Passo | O que acontece | Você faz | Detalhes |
| --- | --- | --- | --- |
| 1. Base do sistema | apt para o Debian oficial (o espelho da QIDI dá 404), git, bloqueio da nuvem da QIDI, troca da senha de fábrica | digitar a senha do sudo (`makerbase`) e trocar a senha de fábrica | [2.2](docs/2-instalador/02-base.md) |
| 2. AIO do superuser | abre o AIO a partir da cópia fixa em `third_party/` | **tirar o filamento da box e do hotend antes**; no menu do AIO: **1** (BunnyBox + HelixScreen), **7** (Mainsail), **9** (Health Check), **0** (sair) | [2.3](docs/2-instalador/03-aio-superuser.md) |
| 3. Patches obrigatórios A, B, C | `MMU_SENSORS` sem derrubar o Klipper, gates com cor no Orca, Orca consegue imprimir | aceitar o reinício do Klipper | [2.4](docs/2-instalador/04-patches-obrigatorios.md) |
| 4. Calibração | **para aqui** e mostra o que calibrar | calibrar à mão (abaixo) e rodar `setup` de novo | [2.5](docs/2-instalador/05-calibracao.md) |
| 5. Spoolman (opcional) | `[spoolman]` no `moonraker.conf` + `spoolman_support: push`; ou registra que você não usa | dizer se usa e o endereço | [2.6](docs/2-instalador/06-spoolman.md) |
| 6. Módulos opcionais | lista os que faltam: E (print start, troca, fim do print, secagem), F (temperatura só do Orca), D (fim de spool), G (ejetar gate livre), H (FlowGuard com o buffer parado), RFID (só com Spoolman), Fluidd oficial em paralelo na porta 81 (com o painel do Happy Hare), assistente de nivelamento da mesa | **uma confirmação** instala todos (ou escolher um a um) | [2.7](docs/2-instalador/07-print-start.md) · [2.8](docs/2-instalador/08-temperatura-orca.md) · [2.9](docs/2-instalador/09-fim-de-spool.md) · [2.10](docs/2-instalador/10-ejetar-gate-livre.md) · [2.16](docs/2-instalador/16-flowguard.md) · [2.11](docs/2-instalador/11-rfid.md) · [2.12](docs/2-instalador/12-fluidd.md) · [2.13](docs/2-instalador/13-nivelar.md) |
| 7. Macros do Fluidd | organiza o card de macros em categorias e esconde as internas (`fluidd/macros_layout.json`) | **fechar as abas do Fluidd** e confirmar; depois F5 | [2.14](docs/2-instalador/14-macros.md) |
| 8. Conferência | mostra módulos, serviços e gates | conferir | — |

### Calibração (passo 4, à mão)

Na ordem, depois dos patches A, B, C (sem o patch A, o `MMU_SENSORS` derruba o Klipper):

- [ ] **Console**: `MMU_SENSORS` e carregue um filamento no gate 0: o sensor de gate deve disparar. Não troque pinos.
- [ ] Calibre a engrenagem (gate 0, salvar para todos) e o bowden.
- [ ] `MMU_PRELOAD` em cada gate.
- [ ] Input shaper, Z tilt, malha, PID da mesa e do bico (`SAVE_CONFIG` em cada um).
- [ ] **SSH**: `~/Ultima-Q2/ultima.sh setup` de novo → responda **s** em "A calibração já está feita?".

Valores de referência: [docs/2-instalador/05-calibracao.md](docs/2-instalador/05-calibracao.md).

### Fora da instalação guiada (só se usar)

- **Spoolman, lado do servidor:** subir o Spoolman (0.27+) e liberar o CORS para o IP da impressora; depois, `MMU_GATE_MAP GATE=<n> SPOOLID=<id>` para cada gate ([2.6](docs/2-instalador/06-spoolman.md)).
- **RFID:** colar as tags e ligar cada uma ao spool com `BB_RFID_LINK` ([2.11](docs/2-instalador/11-rfid.md)).
- **Print start:** com a mesa na temperatura de uso por ~10 min, `G29 MESH=full` para ter uma malha `default` atual ([2.7](docs/2-instalador/07-print-start.md)).
- **Acelerômetro do cabeçote (experimental, regrava o cabeçote):** `ultima.sh acelerometro medir`; se der ~390 Hz, `backup` e `aplicar`, e depois refaça o input shaper ([2.15](docs/2-instalador/15-acelerometro.md)).

## 2.3 Conferir e fechar

- [ ] **SSH**: `~/Ultima-Q2/ultima.sh status` → os módulos escolhidos `instalado`, Klipper `ready` e, se usar, Spoolman conectado.
- [ ] Volte a bloquear a internet da impressora no roteador.

---

# Parte 3 — OrcaSlicer

Guia completo: [docs/3-orcaslicer/01-orcaslicer.md](docs/3-orcaslicer/01-orcaslicer.md).

- [ ] Importe o preset [`orca/HH Q2 - 0.4mm nozzle (Henrique).json`](orca/) e troque o `print_host` pelo IP da impressora. Ele já traz o start/end G-code do Happy Hare e a linha do patch G (`_ULTIMA_ROLE ROLE={extrusion_role}` em Change extrusion role G-code).
- [ ] Printer settings → Basic information → Advanced → **Printer Agent = Moonraker** → salvar.
- [ ] Aba **Device** → conectar por IP, Access Code em branco.
- [ ] Aba **Prepare** → sincronizar filamentos: A1–A4 com as cores e materiais certos.
- [ ] Envie uma impressão de teste: ela precisa **começar** (isso depende do patch C).
- [ ] File → Export → Export Preset Bundle (backup).

---

# Depois

- **Uso no dia a dia** (imprimir, trocar spool, fim de spool, secagem, pausas): [docs/4-uso/01-uso-diario.md](docs/4-uso/01-uso-diario.md).
- **Atualizações:** não atualize firmware, AIO ou BunnyBox sem planejar. Depois de qualquer uma delas, `~/Ultima-Q2/ultima.sh reapply` reinstala os patches que você escolheu. Para organizar o card de macros do Fluidd em categorias: `ultima.sh macros` ([2.14](docs/2-instalador/14-macros.md)). Para atualizar o próprio Ultima-Q2: `ultima.sh update` (só os módulos cujos arquivos mudaram; `update --check` mostra antes, sem alterar nada).
- **Deu problema?** [docs/4-uso/02-problemas.md](docs/4-uso/02-problemas.md).
- **Sem o instalador:** cada guia em `docs/2-instalador/` traz os comandos à mão, script por script.
