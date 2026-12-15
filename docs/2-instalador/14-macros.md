# 2.14 Organizar as macros no Fluidd

> **Estado:** escrito em 04/12/2026. Testado fora da impressora com um Moonraker simulado e a lista de 116 macros da Q2 (AIO + Happy Hare + Ultima-Q2): plano, aplicação, revert, Moonraker fora do ar. A leitura do resultado foi conferida contra a lógica do card de macros do Fluidd v1.38.1 (`src/store/macros`). **Ainda não rodou na impressora.**

## O problema

Com o AIO e o Happy Hare, o card de macros do Fluidd mostra mais de 100 botões numa categoria só ("Uncategorized"). Muitos não foram feitos para virar botão: são substituições de G-code chamadas pelo slicer ou pelo firmware (`M106`, `M109`, `T0`…`T3`, `G31`, `PRINT_START`…).

O Fluidd guarda a organização do card no banco do Moonraker (namespace `fluidd`, chaves `macros.categories` e `macros.stored`). Por isso ela vale para os dois Fluidd (o da QIDI na porta 80 e o [oficial na 81](12-fluidd.md)) e não se perde ao trocar de navegador. Por isso, também é possível aplicar uma organização pronta.

## Aplicar

Na instalação guiada, é o **passo 7** (pergunta, padrão sim). Fora dela, na impressora:

```bash
~/Ultima-Q2/ultima.sh macros --check   # mostra o plano, não altera nada
~/Ultima-Q2/ultima.sh macros           # mostra o plano, pergunta e aplica (com backup)
```

Depois, **recarregue o Fluidd (F5) em todas as abas abertas**, nas portas 80 e 81. Uma aba que ficou aberta com o estado antigo pode regravar a organização antiga na próxima mudança que você fizer nela.

## A organização

Fica em [`fluidd/macros_layout.json`](../../fluidd/macros_layout.json), que você pode editar e aplicar de novo:

| Categoria | O que entra | Bloqueada imprimindo |
| --- | --- | --- |
| Impressao | PAUSE, RESUME, CANCEL_PRINT, pausas por camada, RESUME_INTERRUPTED, ULTIMA_PRINT_OPTS | não |
| Box / MMU | os `MMU__*` do Happy Hare (status, home, selecionar, preload, unload, eject, checar gate, recover…), MMU_CHECK_GATES, MMU_REMAP_TTG | não |
| Secagem | SECAR_BOX, MMU_HEATER, DISABLE_BOX_HEATER | não |
| Filamento e bico | E_LOAD, E_UNLOAD, CLEAR_NOZZLE, limpezas da box, corte, cold pull, ir ao bin/faca | sim |
| Calibracao | ULTIMA_NIVELAR, G29, BED_MESH_CALIBRATE, shaper, M4031, MOVE_SCREW1–4, Z offset | sim |
| Luz, som e timelapse | LED, BEEP, timelapse | não |

"Bloqueada imprimindo" liga a opção *Disabled while printing* do Fluidd nesses botões.

Escondidas: as macros em `esconder` (PRINT_START, PRINT_END, as do início/fim do Happy Hare, power-loss, sensores…) e todas as que casam com `esconder_regex` (`M`, `G` e `T` seguidos de número). Uma macro listada numa categoria tem prioridade sobre a regra de esconder: `G29` e `M4031` aparecem em Calibracao.

Regras:

1. macro listada numa categoria → nessa categoria, visível, na ordem da lista;
2. macro em `esconder` ou na regex → escondida;
3. o resto → **fica como estava**. O plano lista essas macros, para você decidir se entram no arquivo.

Categorias que você já criou com o mesmo nome são reaproveitadas. Com `"remover_categorias_vazias": true` (padrão), categorias que não são do arquivo e ficaram sem nenhuma macro visível são apagadas; as que ainda têm macros suas continuam.

Os nomes das macros são gravados em minúsculas. O Fluidd da QIDI (v1.30.5, porta 80) só reconhece a configuração de uma macro se o nome guardado for o do Klipper em minúsculas (comparação exata, `src/store/macros/getters.ts` da v1.30.5); o oficial (v1.38.1, porta 81) compara sem diferenciar maiúsculas desde a v1.31.1. Se você editar macros pelo Fluidd da porta 81, ele grava o nome como o Klipper escreve (maiúsculas, desde a v1.34.3) e o da porta 80 deixa de ver aquela mudança: rode `ultima.sh macros` de novo, ou edite pelo arquivo. Uma macro que você tinha posto numa categoria sua e que está no arquivo muda para a categoria do arquivo. O Fluidd já esconde sozinho as macros que começam com `_`, e o script não mexe nelas.

## Voltar

Cada aplicação guarda o estado anterior em `~/ultima-backups/fluidd-macros-AAAAMMDD-HHMMSS.json`:

```bash
~/Ultima-Q2/ultima.sh macros --revert ~/ultima-backups/fluidd-macros-AAAAMMDD-HHMMSS.json
```

## Levar ajustes feitos no Fluidd para o arquivo

Se você mudar categorias, ordem ou visibilidade pela tela do Fluidd, grave o estado atual no formato do arquivo:

```bash
~/Ultima-Q2/ultima.sh macros --export          # ~/ultima-backups/macros_layout-AAAAMMDD-HHMMSS.json
```

Para que ele vire o padrão do Ultima-Q2, use esse arquivo no lugar do `fluidd/macros_layout.json` do repositório. Assim o `update` não desfaz o ajuste.

## Atualizações

Se a organização já foi aplicada (passo 7 ou `ultima.sh macros`, registrado em `~/.ultima-q2/macros`), o `ultima.sh update` a **reaplica** quando uma versão nova muda o `fluidd/macros_layout.json`: isso desfaz ajustes feitos só pela tela, por isso o `--export` acima. Se você recusou no passo 7, o `update` só avisa.

Próximo: [2.15 Acelerômetro do cabeçote](15-acelerometro.md) (opcional, experimental), [2.16 FlowGuard com o buffer parado](16-flowguard.md) (opcional, experimental) ou [parte 3, OrcaSlicer](../3-orcaslicer/01-orcaslicer.md).
