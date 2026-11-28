# 11. Print start (patch E, opcional)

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
- **A sonda é uma célula de carga** (`WEIGHT:CS1237 ZERO` no log): ela faz tara em cada ponto e tira 2 amostras a 5 mm/s. Dá uns 5 s por ponto. É isso que pesa, não o KAMP.
- **O Z tilt custa 10–20 s.** Não vale pular: a malha é medida depois do tilt.
- **A espera de aquecimento varia muito** (35–325 s) e não depende da malha.

## O que o patch E muda

1. **`G29` novo**, em `ultima_print_start.cfg`, incluído no `printer.cfg` depois do `gcode_macro.cfg`. O Klipper aplica a seção posterior por cima da anterior, então o `gcode_macro.cfg` do AIO não é editado para isso.
   - Três modos de malha: `adaptive` (padrão, igual a hoje), `saved` (carrega a malha `default`, sem sondar) e `full` (mesa inteira, salva como `default`).
   - `adaptive` sem objetos no G-code passa a carregar a malha `default`. Antes, o KAMP esperava 5 s e sondava a mesa inteira.
   - Re-home só do Z dentro do `G29`, porque a mesa está quente e o PRINT_START já fez home completo. O `G28` completo só acontece se a máquina não estiver homed (G29 rodado à mão).
   - Sai o `G4 P5000` antes do `SAVE_CONFIG_QD`.
   - **Corrige um bug do G29 do AIO:** com `G32` e sem malha `default`, ele chamava `BED_MESH_CALIBRATE PROFILE=default`, que o KAMP reduz à área das peças. A `default` ficava parcial. O modo `full` usa `_BED_MESH_CALIBRATE`, a versão original sem o KAMP.
2. **`ULTIMA_PRINT_OPTS`**, para escolher os modos sem editar arquivo (gravado em `saved_variables.cfg`).
3. **Leave-in-head como padrão:** no fim do print o filamento fica no bico. Sem descarga, sem corte e sem reaquecimento. Com PLA a 210 °C, o `WIPE` do `PRINT_END` esfria o bico para alvo − 35 = 175 °C, exatamente o `min_extrude_temp`, e o Happy Hare reaquecia a 200 °C para cortar a ponta (alerta "Automatically heating extruder to mmu default temp" em 28/11/2026). O próximo print só troca o filamento se começar com outra ferramenta, já com o bico na temperatura do Orca. Para voltar a descarregar: `ULTIMA_PRINT_OPTS UNLOAD=1`. O patch muda `unload_tool` do `_MMU_SOFTWARE_VARS` no boot e em tempo de execução, sem editar o `mmu_macro_vars.cfg`.
4. **Duas correções no `gcode_macro.cfg` do AIO:**
   - `_IDLE_SHUTDOWN`: `M206 P3 S0` → `M106 P3 S0`. O exaustor da câmara não desligava no idle shutdown. O upstream corrigiu em 04/11/2026 (commit `8f01483`), mas a instalação de 21/11 veio sem a correção. O Klipper da QIDI aceita o comando errado em silêncio.
   - `PRINT_START`: a mensagem "Printer ready for printing" usava `action_respond_info`, que roda quando a macro é montada, então saía no **início** do print. Agora é `RESPOND`, que sai no fim.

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
2. copia `printstart/ultima_print_start.cfg` para `~/printer_data/config/`;
3. adiciona `[include ultima_print_start.cfg]` ao `printer.cfg`, antes do bloco `SAVE_CONFIG` (para se o `[include gcode_macro.cfg]` não vier antes).

Os backups `gcode_macro.cfg.pre_printstart.bak` e `printer.cfg.pre_printstart.bak` são feitos uma vez, antes da primeira alteração. Rodar o script de novo não duplica nada. Não rode durante uma impressão.

Confira com `./scripts/check.sh`: as três linhas `E` devem sair `[ok]`. Depois de reinstalar o AIO (que sobrescreve o `gcode_macro.cfg` e o `printer.cfg`), rode o script de novo.

## Uso

No console:

```
ULTIMA_PRINT_OPTS                     ; mostra as opções atuais
ULTIMA_PRINT_OPTS MESH=adaptive       ; padrão de todos os prints (já é o padrão)
ULTIMA_PRINT_OPTS MESH=saved          ; padrão: sempre carregar a malha salva
ULTIMA_PRINT_OPTS MESH=saved ONCE=1   ; só no próximo print
ULTIMA_PRINT_OPTS UNLOAD=1            ; descarregar no fim do print (comportamento original do Happy Hare)
ULTIMA_PRINT_OPTS UNLOAD=0            ; deixar o filamento no bico no fim (padrão)
G29 MESH=full                         ; refazer a malha default da mesa inteira agora
```

Prioridade dentro do `G29`: `G29 MESH=` > `G32` (legado do AIO) > `ONCE=1` > padrão gravado.

Para escolher por print no OrcaSlicer, ponha antes do `PRINT_START` no start G-code:

```
ULTIMA_PRINT_OPTS MESH=saved ONCE=1
```

Se um print com `ONCE=1` for cancelado antes do `G29`, a escolha vale para o próximo print.

### Manter a malha `default` boa

O modo `saved` só presta se a `default` foi medida com a mesma placa e numa temperatura parecida. Para refazer: aqueça a mesa na temperatura de uso, espere uns 10 min e rode `G29 MESH=full`. Isso também roda sozinho quando falta a `default`.

## Opcional: sonda mais rápida

Não aplicado pelo script. Em `[probe]` do `printer.cfg`: `samples: 2`, `speed: 5`, `lift_speed: 5`, `sample_retract_dist: 3`. No log de 27/11, as duas amostras de um ponto diferem uns 0,008 mm (tolerância configurada: 0,02). Com `samples: 1`, cada ponto perde uns 2 s (~60 s numa malha 6×5), ao custo de não haver mais média nem conferência de tolerância. Antes de mudar, compare `PROBE_ACCURACY SAMPLES=10` com os valores atuais e com os novos. A velocidade de descida não foi testada: com uma célula de carga, descer mais rápido pode mudar a leitura.

## Desfazer

```bash
cd ~/Ultima-Q2
./scripts/install_printstart.sh --revert
sudo systemctl restart klipper
```

Isso remove o include e o `ultima_print_start.cfg`. As duas correções do `gcode_macro.cfg` ficam, porque são correções de bug. Para voltar o arquivo inteiro: `cp gcode_macro.cfg.pre_printstart.bak gcode_macro.cfg`.
