<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/ultima-q2-logo-dark.png">
    <img src="assets/ultima-q2-logo.png" alt="Ultima-Q2" width="520">
  </picture>
</p>

<p align="center">Klipper (Happy Hare) na box, Spoolman e OrcaSlicer na QIDI Q2 Combo, sem nuvem.</p>

O Ultima-Q2 reúne um instalador, patches e documentação para a **QIDI Q2 Combo**: a box passa a ser controlada pelo Klipper com o Happy Hare, os spools ficam organizados no Spoolman e o fatiamento e o envio são feitos pelo OrcaSlicer, tudo na rede local.

O código foi desenvolvido para o firmware oficial **1.1.1**. Não é uma recomendação de versão: é a versão em que essa integração é possível hoje, pelos motivos abaixo.

> **Aviso.** Regravar a eMMC apaga a impressora. Patches em código do Klipper/Happy Hare se perdem em qualquer atualização. Use por sua conta e risco.

## Por que o código é feito para a 1.1.1

- **É o firmware em que o mod da box instala.** O AIO do [Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser), que põe o Happy Hare e a HelixScreen, só permite instalar no layout `legacy_mks` (usuário `mks`), que é o da 1.1.1. A partir da 1.1.2 o sistema muda (usuário `qidi`, serviço `qidi-client`) e o AIO marca o firmware como "unsupported".
- **Nas versões seguintes, a QIDI tira a configuração da box do Fluidd.** Do 01.01.02.01 em diante, a QIDI passou o controle para o app QIDI Maker e orienta configurar o filamento da box pelo QIDI Studio, não pelo Fluidd. Na 01.01.03.04, a página de edição de filamento do Fluidd foi escondida. É outro modelo de uso, com o qual este projeto não é compatível.

Quem prefere o firmware atual com o QIDI Studio e o QIDI Maker não tem o que usar aqui. Quem usa o projeto fica sem as correções da QIDI lançadas depois da 1.1.1, sem o app e sem suporte oficial, num Debian 11 já fora de suporte. Fontes, perdas e ganhos: **[docs/00-por-que-1.1.1.md](docs/00-por-que-1.1.1.md)**.

## O que se ganha

| Ganho | Estado |
| --- | --- |
| Box no Klipper (Happy Hare): EndlessSpool, sensores e calibração por gate | validado |
| HelixScreen na tela e Mainsail além do Fluidd | validado |
| Spoolman (opcional): consumo descontado do spool certo, spool ativo trocado sozinho | validado; sem Spoolman, `ultima.sh spoolman off` |
| OrcaSlicer sincroniza os 4 gates (cor e material), envia e imprime direto | validado |
| RFID na box sem gravar firmware na box, lido durante o pré-carregamento | validado com NTAG; tags Bambu e o modo sem giro extra ainda não |
| Fim de spool: imprime a sobra do tubo e só pausa no sensor do extrusor (patch D) | validado em 28/11/2026 |
| Malha só na área das peças, opção de pular a sondagem, filamento fica no bico no fim (patch E) | `adaptive` e leave-in-head validados; `saved`/`full` ainda não |
| Aquecer no bin depois da malha; troca no meio do print faca → bin, sem passar antes no bin; mesa desce 70 mm no fim (patch E) | escrito em 01/12/2026, ainda não rodou num print |
| Secagem da box girando só os gates vazios, pelo `SECAR_BOX` ou pelo botão da HelixScreen (patch E) | escrito em 01/12/2026; a primeira versão era recusada pelo Klipper, corrigida no mesmo dia, ainda não rodou |
| Temperatura técnica só do OrcaSlicer, nunca do Spoolman (patch F) | instalado em 28/11/2026, aguardando o primeiro print |
| Ejetar um gate livre com outro carregado, inclusive imprimindo (no próximo infill, com o bico no bin); os gates do print ficam travados (patch G) | v1 testada na impressora em 01/12/2026; v2 (no infill) ainda não rodou na impressora |
| Sem nuvem e sem atualização automática | validado |

## Por onde começar

1. **[docs/00-por-que-1.1.1.md](docs/00-por-que-1.1.1.md)**: por que a 1.1.1, o que muda e o que se perde.
2. **[PASSO-A-PASSO.md](PASSO-A-PASSO.md)**: o manual de instalação, em checklist, na ordem certa.
3. **[docs/13-uso-diario.md](docs/13-uso-diario.md)**: o manual de uso: imprimir, trocar spool, fim de spool, pausas, manutenção.

## Instalador

Depois do downgrade para a 1.1.1, o resto da instalação é feito pelo **`ultima.sh`**, na impressora, como `mks`:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IceD-cmd/Ultima-Q2/main/install.sh)
```

Menu com diagnóstico, base do sistema, AIO do superuser (baixado da fonte original), patches, RFID, Spoolman (opcional: dá para dizer que não usa), reaplicação depois de atualizações, backup e restauração. Antes de mudar qualquer coisa, ele confere o firmware, o usuário, as permissões e se a impressora está imprimindo, e faz um backup. Sem menu: `./ultima.sh help`. Detalhes: **[docs/14-instalador.md](docs/14-instalador.md)**.

Se a impressora não tiver acesso ao GitHub, copie a pasta pelo PC (`scp -r Ultima-Q2 mks@<IP_DA_IMPRESSORA>:~/`) e rode `~/Ultima-Q2/ultima.sh`.

## Estado final validado

| Item | Valor |
| --- | --- |
| Impressora | QIDI Q2 Combo, firmware oficial **1.1.1** (layout `legacy_mks`, usuário `mks`) |
| Sistema | Debian 11 bullseye, Python 3.9.2 (klippy-env) |
| Box | MCU STM32F401, firmware `KLP_MCU_MKS_V2_1.1.3` (stock), 2 leitores FM17550 |
| Mod | Qidi-Q2-superuser AIO **RC3.04**, opção 1 (BunnyBox = Happy Hare 3.4.2 fork) + HelixScreen 1.0.10 + Mainsail |
| Patches deste repositório | A, B, C (obrigatórios); D, E, F, G e RFID (opcionais) |
| Spoolman | 0.27.0 (docker), modo `push` |
| Slicer | OrcaSlicer 2.5.2, Printer Agent **Moonraker** |
| Endereços | `<IP_DA_IMPRESSORA>` e `<IP_DO_SPOOLMAN>:7912` nos arquivos: troque pelos da sua rede |

## Documentos

| # | Fase | Documento |
| --- | --- | --- |
| 0 | Por que a 1.1.1; ganhos e custos | [docs/00-por-que-1.1.1.md](docs/00-por-que-1.1.1.md) |
| 1 | Downgrade para 1.1.1 (eMMC + pendrive), por Windows ou por Linux | [docs/01-downgrade-windows.md](docs/01-downgrade-windows.md) · [docs/01-downgrade-linux.md](docs/01-downgrade-linux.md) |
| 2 | Base: apt (Debian EOL) e bloqueio da nuvem QIDI | [docs/02-base.md](docs/02-base.md) |
| 3 | Instalar o AIO do superuser (BunnyBox + HelixScreen + Mainsail) | [docs/03-superuser-aio.md](docs/03-superuser-aio.md) |
| 4 | **Patches obrigatórios A, B, C**: logo após o AIO, antes de calibrar | [docs/04-patches.md](docs/04-patches.md) |
| 5 | Calibração | [docs/05-calibracao.md](docs/05-calibracao.md) |
| 6 | Spoolman (opcional) | [docs/06-spoolman.md](docs/06-spoolman.md) |
| 7 | OrcaSlicer | [docs/07-orcaslicer.md](docs/07-orcaslicer.md) |
| 8 | RFID na QIDI Box (opcional) | [docs/08-rfid.md](docs/08-rfid.md) |
| 9 | Fim de spool: imprimir a sobra do tubo (patch D, opcional) | [docs/10-runout.md](docs/10-runout.md) |
| 10 | Print start, troca de filamento, fim de print e secagem da box (patch E, opcional) | [docs/11-print-start.md](docs/11-print-start.md) |
| 11 | Temperatura só do OrcaSlicer (patch F, opcional) | [docs/12-temperatura-orca.md](docs/12-temperatura-orca.md) |
| 12 | Ejetar gate livre, inclusive imprimindo (patch G, opcional) | [docs/15-ejetar-gate-livre.md](docs/15-ejetar-gate-livre.md) |
| — | Uso no dia a dia e manutenção | [docs/13-uso-diario.md](docs/13-uso-diario.md) |
| — | O instalador `ultima.sh` | [docs/14-instalador.md](docs/14-instalador.md) |
| — | Problemas encontrados e soluções | [docs/09-problemas.md](docs/09-problemas.md) |

## Atalhos (scripts avulsos, sem o instalador)

O `ultima.sh` chama estes mesmos scripts; eles continuam funcionando sozinhos.

```bash
# na impressora (ssh mks@<ip>), depois do AIO instalado e com acesso ao GitHub liberado:
git clone https://github.com/IceD-cmd/Ultima-Q2.git ~/Ultima-Q2
cd ~/Ultima-Q2
./scripts/apply_patches.sh     # patches A, B e C (idempotente, com backup)
./scripts/install_rfid.sh      # RFID (opcional): módulo + include no printer.cfg
./scripts/install_runout.sh    # patch D (opcional): imprimir a sobra do tubo no fim do spool
./scripts/install_printstart.sh  # patch E (opcional): malha, aquecer no bin, troca faca → bin, mesa no fim, secagem
./scripts/install_orcatemp.sh    # patch F (opcional): Happy Hare aquece com a temperatura do Orca, nunca a do Spoolman
./scripts/install_eject.sh       # patch G (opcional): ejetar gate livre com outro carregado, inclusive imprimindo
sudo systemctl restart klipper
```

## Conteúdo do repositório

```
ultima.sh    o instalador (menu e comandos)
install.sh   bootstrap: baixa o Ultima-Q2 em ~/Ultima-Q2 e abre o ultima.sh
docs/        guias (PT-BR): 00 por que a 1.1.1, 01–12 e 15 instalação, 13 uso no dia a dia, 14 instalador
scripts/     apply_patches.sh, install_rfid.sh, install_runout.sh, install_printstart.sh, install_orcatemp.sh, install_eject.sh, spoolman_config.py, check.sh
rfid/        bb_rfid.py, bb_rfid_formats.py, bb_rfid_catalog.json, bb_rfid.cfg, rfid_config.py
runout/      hh_runout_remaining.py, install_runout.py, runout_remains.cfg (patch D)
printstart/  ultima_print_start.cfg, install_printstart.py (patch E)
orcatemp/    hh_orca_temp.py, install_orcatemp.py (patch F)
eject/       hh_eject_free_gate.py (patch G)
orca/        preset de impressora do OrcaSlicer
tests/       test_macros.py: renderiza as macros e passa cada linha pelo parser de comandos do Klipper
```

## Créditos

- u/BBQShapesNumba1, no r/QidiTech3D ("How to revert QIDI Q2 to V1.1.1 if you're like me and hate the update..."), com a dica de u/Own-Procedure3178 — procedimento do downgrade por Windows ([docs/01-downgrade-windows.md](docs/01-downgrade-windows.md))
- [cedbossneo/q2-offload](https://github.com/cedbossneo/q2-offload) — `runout_use_remaining` (patch 0009), base do patch D
- [Camden-Winder/Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser) — instalador AIO, `gcode_macro.cfg` e KAMP de que o patch E parte
- [RuntimeRangerVS/WarRig-Firmware-QidiQ2-](https://github.com/RuntimeRangerVS/WarRig-Firmware-QidiQ2-) — ideia das opções de print start por impressão (nenhum código usado)
- [Wazzup77/Happy-Hare (branch bunnybox)](https://github.com/Wazzup77/Happy-Hare) e [moggieuk/Happy-Hare](https://github.com/moggieuk/Happy-Hare)
- [thelegendtubaguy/Valve-Oil](https://github.com/thelegendtubaguy/Valve-Oil) — decodificadores de tags, catálogo de códigos e observações de hardware da QIDI Box (GPLv3)
- [Bambu-Research-Group/RFID-Tag-Guide](https://github.com/Bambu-Research-Group/RFID-Tag-Guide) — layout das tags Bambu
- [spuder/OpenSpool](https://github.com/spuder/OpenSpool) — formato OpenSpool
- [Donkie/Spoolman](https://github.com/Donkie/Spoolman) — API de tags (0.27)
- [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) — agentes Moonraker/Qidi
- [QIDITECH/QIDI_Q2](https://github.com/QIDITECH/QIDI_Q2) — firmware e pacote 1.1.1; [histórico de firmware da QIDI](https://wiki.qidi3d.com/en/Q2/firmware-release-history) e [notas no QIDI Maker](https://www.qidimaker.com/en/downloads/firmware/Q2)
- [qidi-community/q2-wiki](https://github.com/qidi-community/q2-wiki) e [wiki QIDI](https://wiki.qidi3d.com/en/Memo/flash-emmc)

## Licença

GPL-3.0-only (ver [LICENSE](LICENSE)), a mesma do Valve Oil, de onde vem parte do código e o catálogo em `rfid/`. O Ultima-Q2 distribui só o próprio código; o que é de terceiros é baixado da fonte original na instalação. Licença de cada componente, o que foi portado e de onde: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Projeto independente: não é feito, endossado nem suportado pela QIDI nem pelos autores dos projetos citados.
