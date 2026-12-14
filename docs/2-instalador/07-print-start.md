# 2.7 Print start (patch E, opcional)

> **1.8.1 (13/12/2026):** até a 1.8.0, `G29 MESH=adaptive|saved|full` dava erro ("recebido: =") e não fazia nada: o Klipper trata o `G29` como G-code tradicional e separa os parâmetros letra por letra. O macro agora lê o `MESH=` do texto digitado (`rawparams`). Isso também consertou o botão **Concluir e refazer a malha** do [nivelar](13-nivelar.md).
>
> **1.7.0 (13/12/2026):** `HEAT`, `CUT` e `WIPE_SPEED` passam a ter como padrão o comportamento do AIO (`bed`, `bin`, 100), porque ainda não rodaram num print. Para usar os novos: `ULTIMA_PRINT_OPTS HEAT=bin CUT=direct WIPE_SPEED=120`. Quem já gravou uma opção com `ULTIMA_PRINT_OPTS` continua com ela (fica no `saved_variables.cfg`).
>
> **Item 10 (`WIPE_SPEED`), 07/12/2026:** a limpeza do bico no `PRINT_END` passa a rodar a 120% da velocidade do AIO (F6000 em vez de F5000). Escolha do autor pelo barulho da limpeza, ainda sem medição na impressora. Testado fora da impressora: macro renderizada com o Jinja do Klipper e saída comparada linha a linha com o `WIPE` do AIO (a 100%, idêntica). **Ainda não rodou na impressora.**
>
> **Itens 8 e 9 (`SECAR_BOX` e botão de secagem da HelixScreen), 01/12/2026:** a primeira versão tinha `;` dentro das mensagens `RESPOND`, que o Klipper lê como comentário: a macro inteira era recusada ("Malformed command" no `klippy.log` do autor). Corrigido no mesmo dia. O [`tests/test_macros.py`](../../tests/test_macros.py) passa a saída de todas as macros pelo parser de comandos do Klipper (detecta esse erro na versão antiga e dá 0 falhas na atual). **A versão corrigida ainda não rodou na impressora.**
>
> **Itens 5, 6 e 7 (`HEAT`, `CUT`, `END_DROP`), 01/12/2026:** escritos depois da leitura do `BOX_CUSTOM_PARK` da impressora do autor. Testados fora da impressora: instalador (instalar, repetir, reverter) numa cópia do `gcode_macro.cfg` do AIO e macros renderizadas com Jinja em 10 cenários. **Ainda não rodaram num print.**
>
> **Estado:** instalado em 28/11/2026. Antes, testado fora da impressora: as macros foram renderizadas com o Jinja do Klipper em 7 cenários, o instalador foi rodado duas vezes e revertido numa cópia das configs reais, e a árvore de includes foi lida com o `configfile.py` da 1.1.1. **Em impressão real (28/11/2026):** modo `adaptive` validado (malha KAMP 3×3 numa peça pequena, salva normalmente) e leave-in-head validado (sem descarga no fim). Os modos `saved` e `full` ainda não rodaram num print.

## Onde vai o tempo do print start

Medido no `klippy.log` de 27/11/2026, em 4 impressões (AIO RC3.04, KAMP ligado):

| Fase | Tempo |
| --- | --- |
| Início até o fim do `Z_TILT_ADJUST` (G28, esfriar o bico a 140 °C, tilt) | 60–92 s |
| Fim do tilt até começar a malha (aquecer mesa/câmara + `G28` dentro do `G29`) | 35–325 s |
| Malha adaptativa do KAMP (6×5 pontos) | 150–160 s |
| `SAVE_CONFIG_QD` | ~4 s |

O que isso mostra:

- **O KAMP funciona.** Em todas as impressões ele achou os objetos e adaptou a área. Como as peças ocupavam quase a mesa toda (X 16–260, Y 43–225), a malha caiu só de 6×6 para 6×5 pontos.
- **A sonda é uma célula de carga** (`WEIGHT:CS1237 ZERO` no log): ela faz tara em cada ponto e tira 2 amostras a 5 mm/s. São cerca de 5 s por ponto. É isso que pesa, não o KAMP.
- **O Z tilt custa 10–20 s.** Não vale pular: a malha é medida depois do tilt.
- **A espera de aquecimento varia muito** (35–325 s) e não depende da malha.

## O que o patch E muda

1. **`G29` novo**, em `ultima_print_start.cfg`, incluído no `printer.cfg` depois do `gcode_macro.cfg`. O Klipper aplica a seção posterior por cima da anterior, então o `gcode_macro.cfg` do AIO não é editado para isso.
   - Três modos de malha: `adaptive` (padrão, igual a hoje), `saved` (carrega a malha `default`, sem sondar) e `full` (mesa inteira, salva como `default`).
   - `adaptive` sem objetos no G-code passa a carregar a malha `default`. Antes, o KAMP esperava 5 s e sondava a mesa inteira.
   - Novo home só do Z dentro do `G29`, porque a mesa está quente e o PRINT_START já fez home completo. O `G28` completo só acontece se a máquina ainda não tiver feito home (G29 rodado à mão).
   - Sai o `G4 P5000` antes do `SAVE_CONFIG_QD`.
   - **Corrige um bug do G29 do AIO:** com `G32` e sem malha `default`, ele chamava `BED_MESH_CALIBRATE PROFILE=default`, que o KAMP reduz à área das peças. A `default` ficava parcial. O modo `full` usa `_BED_MESH_CALIBRATE`, a versão original sem o KAMP.
2. **`ULTIMA_PRINT_OPTS`**, para escolher os modos sem editar arquivo (gravado em `saved_variables.cfg`).
3. **Leave-in-head como padrão:** no fim do print o filamento fica no bico. Sem descarga, sem corte e sem reaquecimento. Com PLA a 210 °C, o `WIPE` do `PRINT_END` esfria o bico para alvo − 35 = 175 °C, exatamente o `min_extrude_temp`, e o Happy Hare reaquecia a 200 °C para cortar a ponta (alerta "Automatically heating extruder to mmu default temp" em 28/11/2026). O próximo print só troca o filamento se começar com outra ferramenta, já com o bico na temperatura do Orca. Para voltar a descarregar: `ULTIMA_PRINT_OPTS UNLOAD=1`. O patch muda `unload_tool` do `_MMU_SOFTWARE_VARS` no boot e em tempo de execução, sem editar o `mmu_macro_vars.cfg`.
4. **Duas correções no `gcode_macro.cfg` do AIO:**
   - `_IDLE_SHUTDOWN`: `M206 P3 S0` → `M106 P3 S0`. O exaustor da câmara não desligava no idle shutdown. O upstream corrigiu em 04/11/2026 (commit `8f01483`), mas a instalação de 21/11 veio sem a correção. O Klipper da QIDI aceita o comando errado em silêncio.
   - `PRINT_START`: a mensagem "Printer ready for printing" usava `action_respond_info`, que roda quando a macro é montada, então saía no **início** do print. Agora é `RESPOND`, que sai no fim.

5. **Aquecer no bin depois da malha** (`HEAT=bin`, opcional; padrão desde a 1.7.0: `HEAT=bed`, como no AIO, até ser validado num print). No `PRINT_START` do AIO, o `M109 S{hotendtemp}` final rodava onde a malha terminava, sobre a mesa, e o filamento escorria na placa. O instalador insere `_ULTIMA_HEAT_AT_BIN` logo antes do `M118 Set hotend`: a cabeça vai ao bin (`park_toolchange` do `_MMU_SEQUENCE_VARS`, 85/287,5) pela mesma rota que o Happy Hare usa (`BOX_CUSTOM_PARK` do `bunnybox_macros.cfg`, que entra no bin por `BOX_MOVE_TO_TRASH`; sem ela, `MOVE_TO_TRASH`) e aquece lá. A carga e a descarga iniciais (`MMU_START_LOAD_INITIAL_TOOL`) já estacionam no bin, então passam a acontecer sem ir e voltar. Se a ferramenta inicial for outra, o corte continua sendo na faca: não há como cortar no bin.
6. **Troca no meio do print: faca → bin** (`CUT=direct`, opcional; padrão desde a 1.7.0: `CUT=bin`, como no AIO, até ser validado num print). No Happy Hare do AIO, `pre_unload_position`, `post_form_tip_position` e `pre_load_position` são todos o bin, e a faca fica no canto frontal esquerdo (X−0,5/Y0,5). A troca era print → bin → faca → bin, duas travessias da mesa. Agora `pre_unload_position` vira `-999, -999, 0`, o "não mover" do Happy Hare: a cabeça sai do print direto para a faca e só depois estaciona no bin para descarregar, carregar e purgar. As outras duas posições não mudam.
   - **Lift:** antes do corte, só durante a impressão, a cabeça sobe `lift` mm (1 mm, variável de `_ULTIMA_CUT_LIFT`) e essa altura vira o plano de movimento do Happy Hare (`_MMU_PARK toolchange_z`) até o fim da troca. Antes não havia lift nenhum: a ida ao bin era na altura da camada.
   - **Por que não `-999, -999, 1`:** com z_hop > 0, o `_MMU_PRE_UNLOAD` chama `_MMU_PARK`, que chama `BOX_CUSTOM_PARK X=-999 Y=-999`, e essa macro faria `G1 X-999 Y-999`, fora do curso.
   - Mudança em tempo de execução (`SET_GCODE_VARIABLE` no boot, como o `unload_tool`): o `mmu_macro_vars.cfg` não é editado. Se `user_pre_unload_extension` já tinha alguma macro, ela continua rodando, depois do lift.
   - Vale também para `MMU_UNLOAD` fora de print: a cabeça vai de onde estiver direto à faca e depois ao bin.

7. **Fim do print: mesa desce 70 mm** (`END_DROP`, padrão 70). O `PRINT_END` do AIO fazia `G1 Z{256 - 5}`: descia sempre até Z251, qualquer que fosse a altura do print, e num print com mais de 251 mm esse movimento **subiria** a mesa contra a cabeça. O instalador troca essa linha por `_ULTIMA_END_LOWER_BED`, que leva a mesa para altura final + `END_DROP`, sem passar de Z251 (o mesmo limite do AIO, variável `limit`) nem do curso máximo, e só se isso for para baixo. A altura final é lida quando o `PRINT_END` começa, antes do `WIPE` e do `MMU_END`.

8. **`SECAR_BOX`**: secagem da box pelo Happy Hare girando só os gates vazios (a HelixScreen não oferece giro no Happy Hare 3.4.2). Uso em [../4-uso/01-uso-diario.md](../4-uso/01-uso-diario.md#secar-os-filamentos-na-box).
9. **Botão de secagem da HelixScreen gira os vazios** (`DRY_ROTATE=auto`, padrão): uma macro `MMU_HEATER` (`rename_existing: _ULTIMA_MMU_HEATER_BASE`) acrescenta `GATES=<vazios> ROTATE=1` a um `MMU_HEATER DRY=1` que chegue sem `ROTATE`, `GATES`, `GATE` ou `STOP`. Qualquer outro uso passa igual. `ULTIMA_PRINT_OPTS DRY_ROTATE=off` desliga.
10. **Limpeza do bico mais rápida** (`WIPE_SPEED`, opcional; padrão desde a 1.7.0: 100, como no AIO). O `WIPE` do AIO (chamado pelo `PRINT_END`) esfria o bico para alvo − 35 °C e esfrega o bico no limpador do bin com 17 idas e voltas em X (90↔103 e 100↔114, em Y286) a F5000 (83,3 mm/s), aceleração 5000. O `ultima_print_start.cfg` redefine `[gcode_macro WIPE]` (mesmo mecanismo do `G29`: vem depois do `gcode_macro.cfg`) com tudo igual, menos a velocidade das idas e voltas: F5000 × `WIPE_SPEED`/100. Padrão 100% = F5000 (o do AIO). `ULTIMA_PRINT_OPTS WIPE_SPEED=120` = F6000 (100 mm/s); aceita de 50 a 150. O `gcode_macro.cfg` não é editado.
    Nas **trocas de filamento** a limpeza não é o `WIPE`: o `_MMU_POST_LOAD` do Happy Hare chama `BOX_CLEAN_NOZZLE`, que esfria o bico até alvo − 30 °C, roda `BOX_CLEAR_FLUSH` (as mesmas 17 idas e voltas, via `_WIGGLE` a F5000) e reaquece. O `ultima_print_start.cfg` também redefine `BOX_CLEAR_FLUSH` com a mesma `WIPE_SPEED`; os deslocamentos até a lixeira continuam a F5000. O `bunnybox_macros.cfg` não é editado.

### O que o patch E não muda (e por quê)

- **O `SAVE_CONFIG_QD` depois da malha adaptativa continua.** O power-loss resume (`RESUME_INTERRUPTED` em `plr.cfg`) faz `BED_MESH_PROFILE LOAD={profile_name}` a partir do `printer.cfg`. Sem salvar, o resume carregaria a malha `kamp` do print anterior. O efeito colateral é um backup `printer-AAAAMMDD_HHMMSS.cfg` por print; o `check.sh` mostra quantos existem. Apague os antigos à mão de vez em quando.
- **O Z tilt continua sempre ligado** (ver a medição acima).
- **A sonda não foi mexida.** Ver [Opcional: sonda mais rápida](#opcional-sonda-mais-rápida).

## Ganho esperado

No modo `adaptive`, o ganho é pequeno: ~10–15 s (home XY e `G4 P5000`). O ganho real está no modo `saved`, que pula os ~155 s de sondagem. Ele serve para a mesma placa, na mesma temperatura, com a malha `default` recente.

## Instalação

```bash
cd ~/Ultima-Q2
./scripts/install_printstart.sh
sudo systemctl restart klipper
```

O script:

1. corrige as duas linhas do `gcode_macro.cfg` (para se não achar exatamente uma ocorrência de cada; se já estiverem corrigidas, segue);
2. insere `_ULTIMA_HEAT_AT_BIN` no `PRINT_START`, antes do `M118 Set hotend` (para se não achar exatamente uma linha dessas);
3. troca o `G1 Z{256 - 5} F600` do `PRINT_END` por `_ULTIMA_END_LOWER_BED` (para se não achar exatamente uma linha dessas);
4. copia `printstart/ultima_print_start.cfg` para `~/printer_data/config/`;
5. adiciona `[include ultima_print_start.cfg]` ao `printer.cfg`, antes do bloco `SAVE_CONFIG` (para se o `[include gcode_macro.cfg]` não vier antes).

Os backups `gcode_macro.cfg.pre_printstart.bak` e `printer.cfg.pre_printstart.bak` são feitos uma vez, antes da primeira alteração. Rodar o script de novo não duplica nada. Não rode durante uma impressão.

Confira com `./scripts/check.sh`: as cinco linhas `E` devem sair `[ok]`. Para testar as macros (render + parser de comandos do Klipper): `~/klippy-env/bin/python tests/test_macros.py`. Depois de reinstalar o AIO (que sobrescreve o `gcode_macro.cfg` e o `printer.cfg`), rode o script de novo.

## Uso

No console:

```
ULTIMA_PRINT_OPTS                     ; mostra as opções atuais
ULTIMA_PRINT_OPTS MESH=adaptive       ; padrão de todos os prints (já é o padrão)
ULTIMA_PRINT_OPTS MESH=saved          ; padrão: sempre carregar a malha salva
ULTIMA_PRINT_OPTS MESH=saved ONCE=1   ; só no próximo print
ULTIMA_PRINT_OPTS UNLOAD=1            ; descarregar no fim do print (comportamento original do Happy Hare)
ULTIMA_PRINT_OPTS UNLOAD=0            ; deixar o filamento no bico no fim (padrão)
ULTIMA_PRINT_OPTS HEAT=bin            ; aquecer no bin depois da malha (opcional, ainda não validado)
ULTIMA_PRINT_OPTS HEAT=bed            ; aquecer onde a malha terminou (como no AIO, padrão)
ULTIMA_PRINT_OPTS CUT=direct          ; troca: print -> faca -> bin (opcional, ainda não validado)
ULTIMA_PRINT_OPTS CUT=bin             ; troca: print -> bin -> faca -> bin (como no AIO, padrão; a troca vale após FIRMWARE_RESTART)
ULTIMA_PRINT_OPTS END_DROP=70         ; fim do print: mesa desce 70 mm (limite Z251)
ULTIMA_PRINT_OPTS DRY_ROTATE=off      ; botão de secagem da HelixScreen sem giro (padrão: auto)
ULTIMA_PRINT_OPTS WIPE_SPEED=120      ; limpeza do bico (fim do print e trocas): % da velocidade do AIO (padrão 100 = AIO; 120 = F6000)
G29 MESH=full                         ; refazer a malha default da mesa inteira agora
```

Prioridade dentro do `G29`: `G29 MESH=` > `G32` (legado do AIO) > `ONCE=1` > padrão gravado.

Para escolher por print no OrcaSlicer, ponha antes do `PRINT_START` no start G-code:

```
ULTIMA_PRINT_OPTS MESH=saved ONCE=1
```

Se um print com `ONCE=1` for cancelado antes do `G29`, a escolha vale para o próximo print.

### Manter a malha `default` boa

O modo `saved` só funciona bem se a `default` foi medida com a mesma placa e numa temperatura parecida. Para refazer: aqueça a mesa na temperatura de uso, espere uns 10 min e rode `G29 MESH=full`. Isso também roda sozinho quando falta a `default`.

## Opcional: sonda mais rápida

O script não aplica isto. Em `[probe]` do `printer.cfg`: `samples: 2`, `speed: 5`, `lift_speed: 5`, `sample_retract_dist: 3`. No log de 27/11, as duas amostras de um ponto diferem uns 0,008 mm (tolerância configurada: 0,02). Com `samples: 1`, cada ponto perde uns 2 s (~60 s numa malha 6×5), ao custo de não haver mais média nem conferência de tolerância. Antes de mudar, compare `PROBE_ACCURACY SAMPLES=10` com os valores atuais e com os novos. A velocidade de descida não foi testada: com uma célula de carga, descer mais rápido pode mudar a leitura.

## Desfazer

```bash
cd ~/Ultima-Q2
./scripts/install_printstart.sh --revert
sudo systemctl restart klipper
```

Isso remove o include, o `ultima_print_start.cfg` e a linha `_ULTIMA_HEAT_AT_BIN` do `PRINT_START`, e devolve o `G1 Z{256 - 5}` original ao `PRINT_END`. As duas correções do `gcode_macro.cfg` ficam, porque são correções de bug. Para restaurar o arquivo inteiro: `cp gcode_macro.cfg.pre_printstart.bak gcode_macro.cfg`.
