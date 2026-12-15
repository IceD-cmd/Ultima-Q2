<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/ultima-q2-logo-dark.png">
    <img src="assets/ultima-q2-logo.png" alt="Ultima-Q2" width="520">
  </picture>
</p>

<p align="center">Klipper (Happy Hare) na box, Spoolman e OrcaSlicer na QIDI Q2 Combo, sem nuvem.</p>

O Ultima-Q2 reúne um instalador, patches e documentação para a **QIDI Q2 Combo**: a box passa a ser controlada pelo Klipper com o Happy Hare, os spools ficam organizados no Spoolman e o fatiamento e o envio são feitos pelo OrcaSlicer, tudo na rede local.

O código foi desenvolvido para o firmware oficial **1.1.1**. Não é uma recomendação de versão: é a versão em que esta integração é possível hoje, pelos motivos abaixo.

> **Aviso.** Regravar a eMMC apaga a impressora. Patches em código do Klipper/Happy Hare se perdem em qualquer atualização. Use por sua conta e risco.

## Por que o código é feito para a 1.1.1

- **É o firmware em que o mod da box instala.** O AIO do [Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser), que instala o Happy Hare e a HelixScreen, só permite instalar no layout `legacy_mks` (usuário `mks`), que é o da 1.1.1. A partir da 1.1.2, o sistema muda (usuário `qidi`, serviço `qidi-client`) e o AIO marca o firmware como "unsupported".
- **Nas versões seguintes, a QIDI tira a configuração da box do Fluidd.** Do 01.01.02.01 em diante, a QIDI passou o controle para o app QIDI Maker e orienta configurar o filamento da box pelo QIDI Studio, não pelo Fluidd. Na 01.01.03.04, a página de edição de filamento do Fluidd foi escondida. É outro modelo de uso, com o qual este projeto não é compatível.

Para quem prefere o firmware atual com o QIDI Studio e o QIDI Maker, este projeto não serve. Quem usa o projeto fica sem as correções da QIDI lançadas depois da 1.1.1, sem o app e sem suporte oficial, num Debian 11 já fora de suporte. Fontes, perdas e ganhos: **[docs/1-downgrade/01-por-que-1.1.1.md](docs/1-downgrade/01-por-que-1.1.1.md)**.

## O que se ganha

| Ganho | Estado |
| --- | --- |
| Box no Klipper (Happy Hare): EndlessSpool, sensores e calibração por gate | validado |
| HelixScreen na tela e Mainsail além do Fluidd | validado |
| Spoolman (opcional): consumo descontado do spool certo, spool ativo trocado sozinho | validado; sem Spoolman, `ultima.sh spoolman off` |
| OrcaSlicer sincroniza os 4 gates (cor e material), envia e imprime direto | validado |
| RFID na box sem gravar firmware na box, lido durante o pré-carregamento | validado com NTAG; tags Bambu e o modo sem giro extra ainda não |
| Fim de spool: imprime a sobra do tubo e só pausa no sensor do extrusor; se o print acabar com a box vazia e sobra no tubo, empurra a sobra pelo bico na calha (patch D) | validado em 28/11/2026; o fim do print (02/12/2026) ainda não rodou |
| Malha só na área das peças, opção de pular a sondagem, filamento fica no bico no fim (patch E) | `adaptive` e leave-in-head validados; `saved`/`full` ainda não |
| Aquecer no bin depois da malha; troca no meio do print faca → bin, sem passar antes no bin; mesa desce 70 mm no fim (patch E) | escrito em 01/12/2026, ainda não rodou num print |
| Secagem da box girando só os gates vazios, pelo `SECAR_BOX` ou pelo botão da HelixScreen (patch E) | escrito em 01/12/2026; a primeira versão era recusada pelo Klipper, corrigida no mesmo dia, ainda não rodou |
| Temperatura técnica só do OrcaSlicer, nunca do Spoolman (patch F) | instalado em 28/11/2026, aguardando o primeiro print |
| Ejetar um gate livre com outro carregado, inclusive imprimindo (no próximo infill, com o bico no bin); os gates do print ficam travados (patch G) | v1 testada na impressora em 01/12/2026; v2 (no infill) ainda não rodou na impressora |
| Fluidd oficial (v1.38.1, com o painel do Happy Hare) em paralelo na porta 81, sem tocar no Fluidd da QIDI (opcional) | escrito em 02/12/2026, testado fora da impressora; não se sabe ainda se o painel funciona com o BunnyBox |
| Assistente de nivelamento da mesa: janela guiada no Fluidd/Mainsail (`ULTIMA_NIVELAR`), medição dos 4 manipulos com o bico ou teste do papel (opcional) | escrito em 04/12/2026, testado fora da impressora |
| Card de macros do Fluidd organizado em categorias, com os M/G/T-codes e macros internas escondidos (passo 7 da instalação guiada; `ultima.sh macros`, editável em `fluidd/macros_layout.json`) | aplicado na impressora em 04/12/2026 |
| Sem nuvem e sem atualização automática | validado |

## Como instalar

O [**PASSO-A-PASSO.md**](PASSO-A-PASSO.md) tem três partes:

1. **Downgrade** para a 1.1.1, pelo PC ([Windows](docs/1-downgrade/02-downgrade-windows.md) ou [Linux](docs/1-downgrade/02-downgrade-linux.md)).
2. **Instalador**: tudo o que vai na impressora, num lugar só. Na impressora, como `mks`:

   ```bash
   bash <(curl -fsSL https://raw.githubusercontent.com/IceD-cmd/Ultima-Q2/main/install.sh)
   ```

   e, no menu, **`i` (instalação guiada)**: base do sistema, AIO do superuser (Happy Hare/BunnyBox, HelixScreen e Mainsail, com versões fixas, ver [third_party/VERSIONS.md](third_party/VERSIONS.md)), patches obrigatórios, calibração (à mão; o instalador espera), Spoolman (opcional) e módulos opcionais. Retomável: rodar de novo continua de onde parou. Sem GitHub na impressora: `scp -r Ultima-Q2 mks@<IP_DA_IMPRESSORA>:~/` e `~/Ultima-Q2/ultima.sh`.
3. **OrcaSlicer**: importar o preset de [`orca/`](orca/), conectar pelo agente Moonraker, sincronizar os gates.

Depois: [uso no dia a dia](docs/4-uso/01-uso-diario.md).

## Estado final validado

| Item | Valor |
| --- | --- |
| Impressora | QIDI Q2 Combo, firmware oficial **1.1.1** (layout `legacy_mks`, usuário `mks`) |
| Sistema | Debian 11 bullseye, Python 3.9.2 (klippy-env) |
| Box | MCU STM32F401, firmware `KLP_MCU_MKS_V2_1.1.3` (stock), 2 leitores FM17550 |
| Mod | Qidi-Q2-superuser AIO **RC3.04** (`cd5bd95`), opção 1 (BunnyBox = Happy Hare 3.4.2 fork, `5bf0cc4`) + HelixScreen **v1.1.2** + Mainsail **v2.19.0** |
| Patches deste repositório | A, B, C (obrigatórios); D, E, F, G e RFID (opcionais) |
| Spoolman | 0.27.0 (docker), modo `push` |
| Slicer | OrcaSlicer 2.5.2, Printer Agent **Moonraker** |
| Endereços | `<IP_DA_IMPRESSORA>` e `<IP_DO_SPOOLMAN>:7912` nos arquivos: troque pelos da sua rede |

## Documentos

| Parte | Documento |
| --- | --- |
| **1. Downgrade** | [1.1 Por que a 1.1.1; ganhos e custos](docs/1-downgrade/01-por-que-1.1.1.md) · [1.2 Downgrade por Windows](docs/1-downgrade/02-downgrade-windows.md) · [1.2 Downgrade por Linux](docs/1-downgrade/02-downgrade-linux.md) |
| **2. Instalador** | [2.1 O instalador `ultima.sh`](docs/2-instalador/01-instalador.md) |
| | [2.2 Base: apt e bloqueio da nuvem](docs/2-instalador/02-base.md) · [2.3 AIO do superuser](docs/2-instalador/03-aio-superuser.md) · [2.4 Patches obrigatórios A, B, C](docs/2-instalador/04-patches-obrigatorios.md) · [2.5 Calibração](docs/2-instalador/05-calibracao.md) · [2.6 Spoolman (opcional)](docs/2-instalador/06-spoolman.md) |
| | Opcionais: [2.7 Print start, troca, fim do print e secagem (E)](docs/2-instalador/07-print-start.md) · [2.8 Temperatura só do Orca (F)](docs/2-instalador/08-temperatura-orca.md) · [2.9 Fim de spool (D)](docs/2-instalador/09-fim-de-spool.md) · [2.10 Ejetar gate livre (G)](docs/2-instalador/10-ejetar-gate-livre.md) · [2.11 RFID](docs/2-instalador/11-rfid.md) · [2.12 Fluidd oficial em paralelo](docs/2-instalador/12-fluidd.md) · [2.13 Nivelamento da mesa](docs/2-instalador/13-nivelar.md) · [2.14 Macros no Fluidd](docs/2-instalador/14-macros.md) · [2.15 Acelerômetro do cabeçote (experimental)](docs/2-instalador/15-acelerometro.md) · [2.16 FlowGuard com o buffer parado (H, experimental)](docs/2-instalador/16-flowguard.md) |
| **3. OrcaSlicer** | [3.1 Preset, conexão e sincronização](docs/3-orcaslicer/01-orcaslicer.md) |
| **Uso** | [4.1 Uso no dia a dia e manutenção](docs/4-uso/01-uso-diario.md) · [4.2 Problemas e soluções](docs/4-uso/02-problemas.md) |

## Sem o instalador (scripts avulsos)

O `ultima.sh` chama estes mesmos scripts; eles continuam funcionando sozinhos.

```bash
# na impressora (ssh mks@<ip>), depois do AIO instalado e com acesso ao GitHub liberado:
git clone https://github.com/IceD-cmd/Ultima-Q2.git ~/Ultima-Q2
cd ~/Ultima-Q2
./scripts/apply_patches.sh       # patches A, B e C (idempotente, com backup)
./scripts/install_printstart.sh  # patch E (opcional): malha, aquecer no bin, troca faca → bin, mesa no fim, secagem
./scripts/install_orcatemp.sh    # patch F (opcional): Happy Hare aquece com a temperatura do Orca, nunca a do Spoolman
./scripts/install_runout.sh      # patch D (opcional): imprimir a sobra do tubo no fim do spool
./scripts/install_eject.sh       # patch G (opcional): ejetar gate livre com outro carregado, inclusive imprimindo
./scripts/install_rfid.sh        # RFID (opcional, precisa do Spoolman): módulo + include no printer.cfg
./scripts/install_fluidd.sh      # Fluidd oficial em paralelo na porta 81 (opcional; não mexe no Klipper)
./scripts/install_nivelar.sh     # assistente de nivelamento da mesa (opcional): include no printer.cfg
sudo systemctl restart klipper
```

## Conteúdo do repositório

```
ultima.sh    o instalador (menu e comandos)
install.sh   bootstrap: baixa o Ultima-Q2 em ~/Ultima-Q2 e abre o ultima.sh
docs/        guias (PT-BR), na ordem do passo a passo: 1-downgrade, 2-instalador, 3-orcaslicer, 4-uso
scripts/     apply_patches.sh, install_rfid.sh, install_runout.sh, install_printstart.sh, install_orcatemp.sh, install_eject.sh,
             install_fluidd.sh, install_nivelar.sh, install_bunnybox.sh, install_helixscreen.sh, prepare_aio.py,
             fluidd_macros.py, spoolman_config.py, check.sh
rfid/        bb_rfid.py, bb_rfid_formats.py, bb_rfid_catalog.json, bb_rfid.cfg, rfid_config.py
runout/      hh_runout_remaining.py, install_runout.py, runout_remains.cfg (patch D)
printstart/  ultima_print_start.cfg, install_printstart.py (patch E)
orcatemp/    hh_orca_temp.py, install_orcatemp.py (patch F)
eject/       hh_eject_free_gate.py (patch G)
nivelar/     ultima_nivelar.cfg, install_nivelar.py (assistente de nivelamento da mesa)
fluidd/      macros_layout.json (organização das macros no Fluidd)
orca/        preset de impressora do OrcaSlicer
tests/       test_macros.py: renderiza as macros e passa cada linha pelo parser de comandos do Klipper
             test_runout_recovery.py: lógica do patch D v3 (recuperação do filamento remanescente) num caminho simulado
             test_flowguard_arming.py: patch H em casos sintéticos e reproduzindo o mmu.log real
third_party/ código de terceiros em versão fixa (AIO, Happy Hare, configs da Q2, Mainsail): ver VERSIONS.md
```

## Créditos

- u/BBQShapesNumba1, no r/QidiTech3D ("How to revert QIDI Q2 to V1.1.1 if you're like me and hate the update..."), com a dica de u/Own-Procedure3178 — procedimento do downgrade por Windows ([docs/1-downgrade/02-downgrade-windows.md](docs/1-downgrade/02-downgrade-windows.md))
- [QIDITECH/QIDI_Q2](https://github.com/QIDITECH/QIDI_Q2) — procedimento de calibração da plataforma da QIDI (`M4031`, `M4030`, `move_screwN`), base do assistente de nivelamento
- [Klipper3d/klipper](https://github.com/Klipper3d/klipper) — `SCREWS_TILT_CALCULATE` e o critério de nivelamento (docs Manual_Level), base do assistente de nivelamento
- [fluidd-core/fluidd](https://github.com/fluidd-core/fluidd) — Fluidd oficial com o painel do Happy Hare, baixado da release original pelo módulo `fluidd`
- [cedbossneo/q2-offload](https://github.com/cedbossneo/q2-offload) — `runout_use_remaining` (patch 0009), base do patch D
- [Camden-Winder/Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser) — instalador AIO, `gcode_macro.cfg` e KAMP, dos quais parte o patch E
- [Wazzup77/Happy-Hare (branch bunnybox)](https://github.com/Wazzup77/Happy-Hare) e [moggieuk/Happy-Hare](https://github.com/moggieuk/Happy-Hare)
- [thelegendtubaguy/Valve-Oil](https://github.com/thelegendtubaguy/Valve-Oil) — decodificadores de tags, catálogo de códigos e observações de hardware da QIDI Box (GPLv3)
- [Bambu-Research-Group/RFID-Tag-Guide](https://github.com/Bambu-Research-Group/RFID-Tag-Guide) — layout das tags Bambu
- [spuder/OpenSpool](https://github.com/spuder/OpenSpool) — formato OpenSpool
- [Donkie/Spoolman](https://github.com/Donkie/Spoolman) — API de tags (0.27)
- [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) — agentes Moonraker/Qidi
- [QIDITECH/QIDI_Q2](https://github.com/QIDITECH/QIDI_Q2) — firmware e pacote 1.1.1; [histórico de firmware da QIDI](https://wiki.qidi3d.com/en/Q2/firmware-release-history) e [notas no QIDI Maker](https://www.qidimaker.com/en/downloads/firmware/Q2)
- [qidi-community/q2-wiki](https://github.com/qidi-community/q2-wiki) e [wiki QIDI](https://wiki.qidi3d.com/en/Memo/flash-emmc)

## Licença

GPL-3.0-only (ver [LICENSE](LICENSE)), a mesma do Valve Oil, do qual vêm parte do código e o catálogo em `rfid/`. O código de terceiros vem com versões fixas, quase todo dentro de `third_party/`. Licença de cada componente, o que foi portado e de onde: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Projeto independente: não é feito, endossado nem suportado pela QIDI nem pelos autores dos projetos citados.
