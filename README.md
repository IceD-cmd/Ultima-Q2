# Ultima-Q2

Registro, passo a passo e com os arquivos usados, de como uma **QIDI Q2 Combo** saiu do firmware novo da QIDI (01.01.02+, usuário `qidi`) e chegou a:

- firmware oficial **1.1.1** (downgrade feito por **Linux**, sem Windows);
- **BunnyBox / Happy Hare** + **HelixScreen** + **Mainsail** (Qidi-Q2-superuser AIO RC3.04), com 3 correções locais;
- **Spoolman** com troca automática de spool ativo;
- **OrcaSlicer 2.5.2** sincronizando os 4 gates e enviando/imprimindo direto;
- **fim de spool como no firmware da QIDI** (patch D, opcional): a impressão continua com a sobra do tubo e só trata o runout no sensor do extrusor, empurrando o resto pelo bico na calha. **Validado numa impressão real em 28/11/2026**;
- **print start revisado** (patch E, opcional): modos de malha `adaptive`/`saved`/`full`, filamento fica no bico no fim do print (padrão) e duas correções no `gcode_macro.cfg` do AIO. **`adaptive` e leave-in-head validados num print real em 28/11/2026; `saved` e `full` ainda não**;
- **temperatura só do OrcaSlicer** (patch F, opcional): quando o Happy Hare aquece sozinho, usa a última temperatura do Orca para o gate, ou 215 °C; nunca a do Spoolman. **Testado fora da impressora**;
- **leitura RFID na QIDI Box**, **sem alterar o firmware da box**, feita durante o pré-carregamento (sem giro extra desde 28/11/2026, ainda não testado assim): validada com tags NTAG em branco vinculadas ao Spoolman. Os decodificadores de Bambu, Creality, Anycubic, Elegoo, TigerTag, OpenTag3D e OpenSpool estão implementados, mas **ainda não foram testados com tags reais**.

É o caminho que funcionou em **uma** impressora (a do autor, entre 26/10 e 28/11/2026), com estas versões exatas. Outras versões de firmware, AIO, Happy Hare ou Orca podem exigir ajustes. O que não foi testado está marcado como tal nos documentos.

> **Aviso.** Regravar a eMMC apaga a impressora. Patches em código do Klipper/Happy Hare se perdem em qualquer atualização. Use por sua conta e risco.

## Estado final validado

| Item | Valor |
| --- | --- |
| Impressora | QIDI Q2 Combo, firmware oficial **1.1.1** (layout `legacy_mks`, usuário `mks`) |
| Sistema | Debian 11 bullseye, Python 3.9.2 (klippy-env) |
| Box | MCU STM32F401, firmware `KLP_MCU_MKS_V2_1.1.3` (stock), 2 leitores FM17550 |
| Mod | Qidi-Q2-superuser AIO **RC3.04**, opção 1 (BunnyBox = Happy Hare 3.4.2 fork) + HelixScreen 1.0.10 + Mainsail |
| Spoolman | 0.27.0 (docker), modo `push` |
| Slicer | OrcaSlicer 2.5.2, Printer Agent **Moonraker** |
| Endereços | `<IP_DA_IMPRESSORA>` e `<IP_DO_SPOOLMAN>:7912` nos arquivos: troque pelos da sua rede |

## Ordem de execução

**Comece pelo [PASSO-A-PASSO.md](PASSO-A-PASSO.md)**: o roteiro em checklist, com o momento exato de aplicar os patches. A tabela abaixo leva aos detalhes de cada fase.

| # | Fase | Documento |
| --- | --- | --- |
| 1 | Downgrade para 1.1.1 por Linux (eMMC + pendrive) | [docs/01-downgrade-linux.md](docs/01-downgrade-linux.md) |
| 2 | Base: apt (Debian EOL) e bloqueio da nuvem QIDI | [docs/02-base.md](docs/02-base.md) |
| 3 | Instalar o AIO do superuser (BunnyBox + HelixScreen + Mainsail) | [docs/03-superuser-aio.md](docs/03-superuser-aio.md) |
| 4 | **Patches obrigatórios** — logo após o AIO, antes de calibrar | [docs/04-patches.md](docs/04-patches.md) |
| 5 | Calibração | [docs/05-calibracao.md](docs/05-calibracao.md) |
| 6 | Spoolman | [docs/06-spoolman.md](docs/06-spoolman.md) |
| 7 | OrcaSlicer | [docs/07-orcaslicer.md](docs/07-orcaslicer.md) |
| 8 | RFID na QIDI Box | [docs/08-rfid.md](docs/08-rfid.md) |
| 9 | Fim de spool: imprimir a sobra do tubo (opcional) | [docs/10-runout.md](docs/10-runout.md) |
| 10 | Print start: malha e fim de print (opcional) | [docs/11-print-start.md](docs/11-print-start.md) |
| 11 | Temperatura só do OrcaSlicer (opcional) | [docs/12-temperatura-orca.md](docs/12-temperatura-orca.md) |
| — | Problemas encontrados e soluções | [docs/09-problemas.md](docs/09-problemas.md) |

## Atalhos

```bash
# na impressora (ssh mks@<ip>), depois do AIO instalado e com acesso ao GitHub liberado:
git clone https://github.com/henriquetl/Ultima-Q2.git ~/Ultima-Q2
cd ~/Ultima-Q2
./scripts/apply_patches.sh     # patches A, B e C (idempotente, com backup)
./scripts/install_rfid.sh      # módulo RFID + include no printer.cfg
./scripts/install_runout.sh    # patch D (opcional): imprimir a sobra do tubo no fim do spool
./scripts/install_printstart.sh  # patch E (opcional): print start (malha, leave-in-head, 2 correções)
./scripts/install_orcatemp.sh    # patch F (opcional): Happy Hare aquece com a temperatura do Orca, nunca a do Spoolman
sudo systemctl restart klipper
```

## Conteúdo do repositório

```
docs/        guias passo a passo (PT-BR)
scripts/     apply_patches.sh, install_rfid.sh, install_runout.sh, install_printstart.sh, install_orcatemp.sh, check.sh
rfid/        bb_rfid.py, bb_rfid_formats.py, bb_rfid_catalog.json, bb_rfid.cfg
runout/      hh_runout_remaining.py, install_runout.py, runout_remains.cfg (patch D)
printstart/  ultima_print_start.cfg, install_printstart.py (patch E)
orcatemp/    hh_orca_temp.py, install_orcatemp.py (patch F)
orca/        preset de impressora do OrcaSlicer
```

## Créditos

- [cedbossneo/q2-offload](https://github.com/cedbossneo/q2-offload) — `runout_use_remaining` (patch 0009), base do patch D
- [Camden-Winder/Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser) — instalador AIO, `gcode_macro.cfg` e KAMP de que o patch E parte
- [RuntimeRangerVS/WarRig-Firmware-QidiQ2-](https://github.com/RuntimeRangerVS/WarRig-Firmware-QidiQ2-) — ideia das opções de print start por impressão (nenhum código usado)
- [Wazzup77/Happy-Hare (branch bunnybox)](https://github.com/Wazzup77/Happy-Hare) e [moggieuk/Happy-Hare](https://github.com/moggieuk/Happy-Hare)
- [thelegendtubaguy/Valve-Oil](https://github.com/thelegendtubaguy/Valve-Oil) — decodificadores de tags, catálogo de códigos e observações de hardware da QIDI Box (GPLv3)
- [Bambu-Research-Group/RFID-Tag-Guide](https://github.com/Bambu-Research-Group/RFID-Tag-Guide) — layout das tags Bambu
- [spuder/OpenSpool](https://github.com/spuder/OpenSpool) — formato OpenSpool
- [Donkie/Spoolman](https://github.com/Donkie/Spoolman) — API de tags (0.27)
- [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) — agentes Moonraker/Qidi
- [QIDITECH/QIDI_Q2](https://github.com/QIDITECH/QIDI_Q2) — firmware e pacote 1.1.1
- [qidi-community/q2-wiki](https://github.com/qidi-community/q2-wiki) e [wiki QIDI](https://wiki.qidi3d.com/en/Memo/flash-emmc)

## Licença

GPL-3.0-only (ver [LICENSE](LICENSE)), a mesma do Valve Oil, de onde vem parte do código e o catálogo em `rfid/`.
