# 10. Fim de spool: imprimir a sobra do tubo (patch D, opcional)

> **Estado: instalado em 25/11/2026, ainda não testado numa impressão real.** O patch foi aplicado e compilado no código do fork BunnyBox (Happy Hare 3.4.2), e o revert foi conferido byte a byte. O comportamento descrito abaixo é o projetado. Assim que houver teste, atualize esta nota.

## O problema

Na configuração padrão do Happy Hare, o runout dispara no **sensor de pré-gate** da box. Isso acontece assim que a ponta do filamento passa pela entrada do slot. Como o EndlessSpool não tem gate alternativo, a impressão pausa e o Happy Hare tenta descarregar a sobra com a engrenagem da box. Só que a ponta já passou da engrenagem, então a box não consegue puxar. Resultado: ~75–85 cm de filamento presos no bowden, que precisam ser tirados à mão. Foi o que aconteceu em 23/11 e de novo em 25/11/2026.

O firmware original da QIDI não pausa nesse momento: continua imprimindo e só purga a ponta pelo bico quando o sensor do toolhead fica vazio. O projeto [cedbossneo/q2-offload](https://github.com/cedbossneo/q2-offload) reproduziu esse comportamento no Happy Hare com a opção `runout_use_remaining` (patch 0009, [PR #35](https://github.com/cedbossneo/q2-offload/pull/35)). Esse patch é para o Happy Hare **v4**, com Klipper mainline rodando num host separado. A migração para o v4 falhou no Klipper 1.1.1 da QIDI em 24/11. Por isso a mesma lógica foi **reescrita para o 3.4.2** do fork BunnyBox.

## O que muda

Com `runout_use_remaining: 1` em `[mmu]`:

1. O pré-gate do slot em uso fica vazio e, logo depois, o sensor do hub (`mmu_gate`) também. **A impressão continua** com o filamento que sobrou no caminho, e o FlowGuard fica desligado para o buffer não acusar entupimento.
2. Quando o **sensor de entrada do extrusor** fica vazio, a cabeça estaciona em `park_runout` (X85/Y287,5, sobre a calha). O extrusor empurra o resto pelo bico em blocos de `runout_remains_chunk` mm, a `runout_remains_speed` mm/s, e roda `_MMU_RUNOUT_REMAINS_WIPE` entre um bloco e outro. Os ~750 mm levam uns 4–5 min a 3 mm/s.
3. Depois disso:
   - se outro gate do **mesmo grupo do EndlessSpool** tiver filamento, ele é carregado e a impressão continua sozinha;
   - se não tiver, a impressão **pausa com o caminho limpo**.
4. Para retomar: spool novo no gate → **Load** na tela (ou `MMU_CHANGE_TOOL TOOL=n`) → **Resume**.

Uma troca de ferramenta ou um `MMU_UNLOAD` com sobra no caminho empurra a sobra pelo bico do mesmo jeito, **sem cortar**. Fora de impressão, a cabeça vai para a calha com `_MMU_RUNOUT_REMAINS_PARK`, que chama `BOX_MOVE_TO_TRASH`.

Ficam ~77 mm abaixo da engrenagem do extrusor (`toolhead_extruder_to_nozzle` − 10). O próximo load empurra esse pedaço para fora. Se o spool novo for de **outra cor**, aumente a purga.

## Instalação

```bash
cd ~/Ultima-Q2
./scripts/install_runout.sh
sudo systemctl restart klipper
```

O script:
1. aplica o patch em `~/Happy-Hare/extras/mmu/mmu.py` (8 trechos; para se algum trecho esperado não aparecer exatamente uma vez);
2. copia `runout/runout_remains.cfg` para `~/printer_data/config/mmu/addons/`;
3. adiciona `[include mmu/addons/runout_remains.cfg]` ao `printer.cfg`, antes do bloco `SAVE_CONFIG`;
4. adiciona ao `mmu_parameters.cfg`, logo depois de `endless_spool_eject_gate`:

```
runout_use_remaining: 1
runout_remains_speed: 3
runout_remains_chunk: 100
```

Cada arquivo alterado ganha um backup `*.pre_runoutremain.bak`. Rodar o script de novo não duplica nada. Não rode durante uma impressão.

Confira com `./scripts/check.sh`: a linha `D  runout_use_remaining` deve sair `[ok]`.

## Parâmetros (`[mmu]`)

| Parâmetro | Padrão | Função |
| --- | --- | --- |
| `runout_use_remaining` | 0 | 1 = imprimir a sobra e só tratar o runout no sensor do extrusor |
| `runout_remains_speed` | 3 | mm/s de filamento pelo bico ao empurrar a sobra (~7 mm³/s em 1,75 mm) |
| `runout_remains_chunk` | 100 | mm empurrados entre duas limpezas na calha |
| `runout_remains_wipe_macro` | `_MMU_RUNOUT_REMAINS_WIPE` | limpeza entre blocos (X85↔X112 em Y287,5, o limite da macro de calha da QIDI) |
| `runout_remains_park_macro` | `_MMU_RUNOUT_REMAINS_PARK` | estacionamento fora de impressão |

## Cuidados

- **Não coloque o spool novo enquanto a sobra está sendo impressa.** O modo é lido dos sensores, e filamento no pré-gate o desarma. Nesse caso volta o erro antigo (`Filament runout occured at extruder`) e o tratamento é manual.
- **Atualizar o Happy Hare desfaz o patch.** Com o patch desfeito e os 3 parâmetros ainda no `[mmu]`, o Klipper **não sobe** (opção desconhecida). Reaplique com `./scripts/install_runout.sh` ou tire as linhas.
- O sensor do extrusor fica ~6 mm antes das engrenagens. Se a pausa demorar a fazer efeito, a ponta pode passar das engrenagens: alguns milímetros de subextrusão na peça. O q2-offload documenta o mesmo limite.
- Requer sensor de entrada do extrusor e nenhum encoder (é o caso da Q2).

## Testar

Imprima algo simples e corte o filamento **antes da entrada da box**. Acompanhe:

1. a impressão continua depois que o pré-gate e o hub ficam vazios;
2. quando o sensor do extrusor fica vazio: estaciona na calha, empurra em blocos, limpa;
3. pausa com `Spool on gate n ran out and the filament left in the path has been printed`;
4. Load → Resume continua a peça.

Se algo sair diferente, guarde o `~/printer_data/logs/mmu.log`.

## Desfazer

```bash
python3 ~/Ultima-Q2/runout/hh_runout_remaining.py --revert
```

Depois tire as 3 linhas do `mmu_parameters.cfg` e o include do `printer.cfg` (ou restaure os `.pre_runoutremain.bak`) e rode `sudo systemctl restart klipper`.

## Esvaziar o tubo à mão (sem o patch, ou se ele falhar)

Procedimento usado em 23/11, com bico quente (220 °C para PLA, 245 °C para PETG):

```
MMU_UNLOCK
G28 X Y
BOX_MOVE_TO_TRASH
M83
G1 E100 F120
```

Repita o `G1 E100 F120` até `MMU_SENSORS` mostrar o extrusor vazio. Velocidade baixa: a 5 mm/s (F300) o extrusor patinou. Depois rode `MMU_RECOVER LOADED=0` e `MMU_PRELOAD GATE=n`.

Se a ponta não sair, solte o PTFE no toolhead, corte o filamento rente à entrada do extrusor e puxe o pedaço do tubo pelo lado do toolhead.
