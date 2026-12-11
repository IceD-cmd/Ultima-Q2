# 2.9 Fim de spool: imprimir a sobra do tubo (patch D, opcional)

> **Estado: instalado em 25/11/2026 e validado numa impressão real em 28/11/2026** (fim de um spool de PLA no gate 3, sem outro gate no grupo do EndlessSpool). Ver [Teste de 28/11/2026](#teste-de-28112026).
>
> **Fim do print com a sobra no tubo (02/12/2026):** testado fora da impressora (aplica sobre o `mmu.py` do autor com a versão anterior, idempotente, revert byte a byte, independente da ordem com F e G; lógica com Happy Hare simulado em 6 casos). **Ainda não rodou na impressora.**

## O problema

Na configuração padrão do Happy Hare, o runout dispara no **sensor de pré-gate** da box. Isso acontece assim que a ponta do filamento passa pela entrada do slot. Como o EndlessSpool não tem gate alternativo, a impressão pausa e o Happy Hare tenta descarregar a sobra com a engrenagem da box. Só que a ponta já passou da engrenagem, então a box não consegue puxar. Resultado: ~75–85 cm de filamento presos no bowden, que precisam ser tirados à mão. Foi o que aconteceu em 23/11 e de novo em 25/11/2026.

O firmware original da QIDI não pausa nesse momento: continua imprimindo e só purga a ponta pelo bico quando o sensor do toolhead fica vazio. O projeto [cedbossneo/q2-offload](https://github.com/cedbossneo/q2-offload) reproduziu esse comportamento no Happy Hare com a opção `runout_use_remaining` (patch 0009, [PR #35](https://github.com/cedbossneo/q2-offload/pull/35)). Esse patch é para o Happy Hare **v4**, com Klipper mainline rodando num host separado. A migração para o v4 falhou no Klipper 1.1.1 da QIDI em 24/11. Por isso a mesma lógica foi **reescrita para o 3.4.2** do fork BunnyBox.

## O que muda

Com `runout_use_remaining: 1` em `[mmu]`:

1. O pré-gate do slot em uso fica vazio e, logo depois, o sensor do hub (`mmu_gate`) também. **A impressão continua** com o filamento que sobrou no caminho, e o FlowGuard fica desligado para que o buffer não acuse entupimento.
2. Quando o **sensor de entrada do extrusor** fica vazio, a cabeça estaciona em `park_runout` (X85/Y287,5, sobre a calha). O extrusor empurra o resto pelo bico em blocos de `runout_remains_chunk` mm, a `runout_remains_speed` mm/s, e roda `_MMU_RUNOUT_REMAINS_WIPE` entre um bloco e outro. Os ~750 mm levam cerca de 4–5 min a 3 mm/s.
3. Depois disso:
   - se outro gate do **mesmo grupo do EndlessSpool** tiver filamento, ele é carregado e a impressão continua sozinha;
   - se não tiver, a impressão **pausa com o caminho limpo**.
4. Para retomar, ver [Retomar depois da pausa](#retomar-depois-da-pausa).

Uma troca de ferramenta ou um `MMU_UNLOAD` com sobra no caminho empurra a sobra pelo bico do mesmo jeito, **sem cortar**. Fora de impressão, a cabeça vai para a calha com `_MMU_RUNOUT_REMAINS_PARK`, que chama `BOX_MOVE_TO_TRASH`.

Ficam ~77 mm abaixo da engrenagem do extrusor (`toolhead_extruder_to_nozzle` − 10). O próximo load empurra esse pedaço para fora. Se o spool novo for de **outra cor**, aumente a purga.

## Instalação

```bash
cd ~/Ultima-Q2
./scripts/install_runout.sh
sudo systemctl restart klipper
```

O script:
1. aplica o patch em `~/Happy-Hare/extras/mmu/mmu.py` (10 trechos; para se algum trecho esperado não aparecer exatamente uma vez; numa impressora com a versão anterior, só acrescenta os 2 do fim do print);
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
- Requer um sensor de entrada do extrusor e nenhum encoder (é o caso da Q2).

## Fim do print com a sobra no tubo

Desde 02/12/2026, no fim do print (`MMU_END` → `MMU_PRINT_END STATE=complete`), o patch D lê o sensor da box (pré-gate) do gate em uso:

| Sensores no fim | O que acontece |
| --- | --- |
| **box com filamento** | nada: o spool ainda está preso na engrenagem da box e pode ser rebobinado depois. Tudo fica como está (com `UNLOAD=0`, filamento no bico). |
| **box vazia**, filamento no hub e no toolhead, ou só no toolhead | a box não consegue mais puxar de volta. A cabeça vai à calha (`park_runout`), o extrusor empurra a sobra pelo bico em blocos com limpeza, até o sensor do extrusor ficar vazio (~4–5 min para 750 mm a 3 mm/s), e o gate é marcado **vazio**. Depois o fim do print segue (mesa desce etc.). |
| box vazia, filamento já descarregado (`UNLOAD=1`) | o unload já empurrou a sobra; o gate é marcado vazio |

No print seguinte, o carregamento é o normal: gate com filamento, até o toolhead, purga. Se o empurrão falhar (o sensor do extrusor não esvazia), aparece o erro no console, sem pausa (o print já acabou); siga [Esvaziar o tubo à mão](#esvaziar-o-tubo-à-mão-sem-o-patch-ou-se-ele-falhar).

O bico ainda está quente nesse momento: no `PRINT_END` da QIDI, o `MMU_END` vem antes do `M104 S0`.

**Não coloque um spool novo nesse gate enquanto a sobra está no tubo** (durante o print, ou se o empurrão do fim falhar): com filamento no pré-gate, o modo de sobra se desarma e o próximo fim de filamento volta a ser o erro antigo (`Filament runout occured at extruder`), tratado à mão.

## Retomar depois da pausa

A pausa aparece ao mesmo tempo no Fluidd (botões Unlock/Resume) e na tela da impressora (Unlock/Recover). É o mesmo aviso: responda em um só.

1. **Spool novo no gate.** Tire o carretel vazio e empurre a ponta no slot até a box puxar sozinha. O Happy Hare faz o pré-carregamento e estaciona (`Filament detected and parked in gate n`). O RFID **não** lê com o print pausado; atribua o spool à mão (tela, ou `MMU_GATE_MAP GATE=n SPOOLID=id`), senão o consumo continua indo para o spool vazio.
2. **Unlock** (ou `MMU_UNLOCK`). O aquecedor do bico é desligado 10 min depois da pausa; o Unlock volta à temperatura salva no momento da pausa. Espere chegar nela.
3. **Load** do gate (tela, ou `MMU_CHANGE_TOOL TOOL=n`). Carrega ~930 mm até o bico com a cabeça estacionada na calha. **Não use Recover**: ele só reconstrói o estado a partir dos sensores.
4. **Cor diferente?** O Happy Hare trata como troca Tn → Tn e purga só ~2 mm. Se a cor importar, extrude 80–100 mm na calha (`M83` e `G1 E100 F180`) antes de retomar.
5. **Resume.** A cabeça volta à posição salva na pausa (X, Y e Z) e a impressão continua.

A altura Z não se perde: a posição é salva na pausa e os motores continuam energizados. Ela só se perderia se os motores fossem desligados durante a pausa (`M84`, ou idle timeout, que aqui é de 12 h).

## Teste de 28/11/2026

Do `mmu.log` (horas em UTC):

| Hora | Evento |
| --- | --- |
| 17:38:03 | pré-gate 3 vazio → `Printing the filament left in the path before handling the runout` |
| 17:42:44 | hub (`mmu_gate`) vazio, impressão continua |
| 17:45:56 | sensor do extrusor vazio → estaciona na calha, empurra o resto pelo bico |
| 17:46:08 | pausa com o caminho limpo (`UNLOADED`) |
| 17:48:58 | spool novo inserido, pré-carregado e estacionado no gate 3 |
| 17:56:33 | Load de 934,4 mm até o bico |
| ~17:59 | Resume; impressão continuou sem perder Z |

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

Isso remove só o código do patch D; os patches F e G continuam instalados. Depois tire as 3 linhas do `mmu_parameters.cfg` e o include do `printer.cfg` (ou restaure os `.pre_runoutremain.bak`) e rode `sudo systemctl restart klipper`.

## Esvaziar o tubo à mão (sem o patch, ou se ele falhar)

Procedimento usado em 23/11, com bico quente (220 °C para PLA, 245 °C para PETG):

```
MMU_UNLOCK
G28 X Y
BOX_MOVE_TO_TRASH
M83
G1 E100 F120
```

Repita o `G1 E100 F120` até `MMU_SENSORS` mostrar o extrusor vazio. Use velocidade baixa: a 5 mm/s (F300), o extrusor patinou. Depois rode `MMU_RECOVER LOADED=0` e `MMU_PRELOAD GATE=n`.

Se a ponta não sair, solte o PTFE no toolhead, corte o filamento rente à entrada do extrusor e puxe o pedaço do tubo pelo lado do toolhead.
