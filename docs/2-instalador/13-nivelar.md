# 2.13 Assistente de nivelamento da mesa (opcional)

> **Estado:** escrito em 04/12/2026. Testado fora da impressora: as macros foram renderizadas com o Jinja e o leitor de comandos do Klipper (`tests/test_macros.py`, 21 cenários, com resultados gerados pelo mesmo cálculo do `screws_tilt_adjust.py` da QIDI), e o instalador foi rodado, repetido e revertido no `printer.cfg` do AIO (volta idêntico). **Ainda não rodou na impressora.** Dois pontos só se confirmam nela: o sentido e o passo da rosca dos manipulos (`screw_thread: CW-M4` do AIO, sem fonte) e o modo papel. Desde a 1.8.1, a referência do modo papel fica de fato no canto frontal direito: antes, o `G28 Z` vinha depois de ir ao canto, e o `homing_override` da QIDI (que, sem X/Y, refaz o home de X e Y e termina no centro) deixava o bico no centro da mesa. Também desde a 1.8.1 o botão **Concluir e refazer a malha** funciona (ver o `G29 MESH=` em [2.7](07-print-start.md)). Desde a 1.7.0, o modo papel para o bico a Z0.1 (`variable_paper_z`), não mais em Z0, e desce o último 1 mm devagar: um canto até 0,1 mm mais alto que a referência não é pressionado pelo bico (acima disso ainda é; gire para baixar o canto).

## O que é

Uma janela guiada, desenhada pelo próprio Klipper (`action:prompt`), que o Fluidd e o Mainsail mostram como diálogo com botões. Não modifica o Fluidd. Abre com:

```
ULTIMA_NIVELAR
```

no console, ou pelo botão da macro no painel de macros do Fluidd.

Serve para o ajuste **mecânico** dos 4 manipulos sob a mesa. A malha (`G29`) só compensa irregularidades durante o print; se a mesa estiver muito torta, a compensação fica no limite. O Z tilt automático iguala só os dois lados (esquerdo e direito, os dois motores Z), não os cantos.

## De onde vem cada parte

| Parte | Origem |
| --- | --- |
| 4 cantos em 30,30 / 240,30 / 240,240 / 30,240 | `[bed_screws]` da QIDI e `[screws_tilt_adjust]` do AIO (mesmas posições) |
| Medição com o bico (`SCREWS_TILT_CALCULATE`) | Klipper, com o `[screws_tilt_adjust]` que o `printer.cfg` do AIO já traz |
| "Mesa muito torta": descer ao fundo e igualar os lados | `M4031` da QIDI (homing para baixo com 80% da corrente nos dois motores Z) |
| Teste do papel com o canto frontal direito como referência | `M4030` e `move_screw1`–`4` da QIDI |
| Sentido e quantidade de volta por canto, medir de novo até todo ajuste ficar abaixo de 6 minutos (`00:06`), malha depois de nivelar | Klipper, [Manual_Level](https://www.klipper3d.org/Manual_Level.html) (GPL-3.0) |
| Mesa aquecida a 60 °C ao medir | Klipper, [Probe_Calibrate](https://www.klipper3d.org/Probe_Calibrate.html): usar a sonda sempre na mesma temperatura |
| Bico limpo antes de medir | `CLEAR_NOZZLE` da QIDI (`gcode_macro.cfg`); a sonda é o próprio bico, então sujeira no bico entra na medida |

## O fluxo

1. **Menu.** Recusa se a impressora estiver imprimindo ou pausada, ou se faltar `[screws_tilt_adjust]`.
2. **Preparo (automático).** `BED_MESH_CLEAR` → mesa a 60 °C → `G28` → `CLEAR_NOZZLE` a 250 °C (purga no bin se houver filamento no bico) → bico esfria até 145 °C com a ventoinha → espera a mesa → `Z_TILT_ADJUST` → `G28 Z`. O Z tilt vem antes de propósito: sem ele, um desnível entre os dois motores Z seria "corrigido" nos manipulos, que é o lugar errado.
3. **Medir com o bico.** `SCREWS_TILT_CALCULATE` e um diálogo com cada canto: base, OK (ajuste do Klipper abaixo de 6 minutos) ou quanto girar, em frações de 1/8 de volta, com o sentido e o valor do Klipper (`CW 00:30`), o maior ajuste contra o critério do Klipper (abaixo de `00:06`) e, só como informação, a dispersão total. Botões: **Medir de novo**, **Concluir e refazer a malha da mesa inteira** (`G29 MESH=full`, do [patch E](07-print-start.md)), **Concluir sem malha**.
4. **Teste do papel** (alternativa). Zera Z no canto frontal direito, como a QIDI, e leva o bico a Z0.1 (a espessura do papel) em cada canto (1, 3, 4), com **Próximo canto**, **Repetir este canto** e, no fim, **Conferir com o bico**.
5. **Fim.** Mesa sobe 10 mm, aquecedores desligam. Depois de mexer nos manipulos, confira o Z offset na primeira impressão.

Os números ficam em `_ULTIMA_NIV_VARS` (mesa 60 °C, limpeza 250 °C, sonda abaixo de 140 °C, critério 6 minutos em `max_min`). Para mudar só nesta sessão: `SET_GCODE_VARIABLE MACRO=_ULTIMA_NIV_VARS VARIABLE=bed_temp VALUE=80`.

## Primeiro uso: conferir o sentido e o passo da rosca

O Klipper calcula as voltas com o `screw_thread` do `printer.cfg`. O AIO usa `CW-M4`: girar no sentido horário diminui a distância entre bico e mesa (sobe o canto), e cada volta mexe 0,7 mm. Não encontramos especificação da QIDI para os manipulos da Q2. No primeiro ajuste:

- gire **um** canto exatamente o que a janela pedir e clique em **Medir de novo**;
- se o canto ficou mais longe da base, o sentido está invertido: gire ao contrário (e, para corrigir de vez, troque para `CCW-M4` no `printer.cfg`);
- se chegou perto mas sistematicamente passou ou faltou (por exemplo, sempre ~30% a mais), o passo é outro (`CW-M3` = 0,5 mm/volta, `CW-M5` = 0,8 mm/volta).

## Instalar e remover

Na instalação guiada, aparece no passo 6 (módulos opcionais). Ou:

```bash
~/Ultima-Q2/ultima.sh install nivelar     # copia ultima_nivelar.cfg e põe o include no printer.cfg
~/Ultima-Q2/ultima.sh revert nivelar      # tira o include e a cópia
```

Precisa de `[screws_tilt_adjust]` e `[respond]` no `printer.cfg` (o do AIO tem os dois). Reinício: `FIRMWARE_RESTART`. O instalador faz `printer.cfg.pre_nivelar.bak` antes da primeira mudança.

Próximo: [2.14 Organizar as macros no Fluidd](14-macros.md) ou [parte 3, OrcaSlicer](../3-orcaslicer/01-orcaslicer.md).
