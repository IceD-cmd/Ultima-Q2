# 2.10 Ejetar um gate livre, inclusive imprimindo (patch G, opcional)

> **Estado:** v1 escrita e testada na impressora em 01/12/2026 (ejeção na hora: o print parou ~16 s). **v2 (01/12/2026): durante o print, a ejeção espera o próximo infill.** Testada fora da impressora: aplica sobre um `mmu.py` limpo e sobre um com a v1 (atualiza), é idempotente, o `--revert` devolve o `mmu.py` byte a byte, e a fila rodou com um objeto falso do Happy Hare (fila, gate do print, NOW=1, CLEAR=1, cancelamento, fim do print). **A v2 ainda não rodou na impressora.**

## O que muda

Com um filamento na cabeça (por exemplo, o do gate 1), o `MMU_EJECT GATE=n` dos outros gates (0, 2, 3) passa a funcionar. É o mesmo comando que o botão **Eject** da HelixScreen manda, então o botão também passa a funcionar.

| Gate pedido | Resultado |
| --- | --- |
| o que está na cabeça | o Happy Hare cuida, como antes (descarrega a cabeça; durante o print, não faz sentido) |
| usado pelo print em andamento | **recusado**: "Gate 3 is used by this print (T2): not ejected" |
| livre | ejetado: só a engrenagem dele recua, até o filamento sair do sensor de entrada; o gate fica marcado como vazio |
| livre, mas reserva de EndlessSpool de um gate do print | ejetado, com aviso: um fim de spool nesse grupo não terá para onde trocar |
| já vazio | só avisa |
| o sensor de entrada já não vê filamento | marca o gate como vazio, sem mover nada |

**Gates do print:** vêm do `MMU_START_SETUP ... REFERENCED_TOOLS=...` que o start G-code do OrcaSlicer manda no início (as ferramentas usadas), convertidas em gates pelo mapa ferramenta→gate (TTG) do Happy Hare. Sem print em andamento, a única trava é o gate da cabeça.

**Durante o print: ejeção no próximo infill (v2).** O recuo de um gate leva cerca de 16 s na Q2 (medido no `mmu.log`: 1388,8 mm até o filamento sair do sensor de entrada). Se fosse feito na hora, o bico ficaria esse tempo parado em cima da peça, onde estivesse, inclusive numa parede externa. Por isso, com o OrcaSlicer configurado (abaixo), o Eject só **agenda**:

1. Você aperta Eject no gate 0. Aparece "Gate 0 will be ejected at the next sparse infill (the print goes on)" e o print continua.
2. Quando o Orca começa o próximo trecho de **infill esparso** (`InternalInfill`), o bico já está no começo desse trecho, dentro da peça. O Happy Hare faz o mesmo estacionamento de uma troca de filamento: retrai 1 mm, sobe o Z (z-hop), vai ao bin (`park_toolchange`, via `BOX_CUSTOM_PARK`).
3. No bin, ejeta o(s) gate(s) da fila (o que escorrer cai no bin).
4. Volta ao mesmo ponto pela rota do `BOX_CUSTOM_PARK`, desce, desretrai e continua o infill. Se ficar alguma marca, ela fica no infill, dentro da peça.

| Situação | O que acontece |
| --- | --- |
| G-code sem as linhas de tipo (outro fatiador, perfil sem a linha) | ejeta **na hora**, como na v1 (o print para enquanto a engrenagem recua) |
| `MMU_EJECT GATE=n NOW=1` | ejeta na hora, mesmo com o Orca configurado |
| `_ULTIMA_ROLE CLEAR=1` | cancela as ejeções agendadas |
| não aparece mais infill esparso até o fim (peça 100% sólida, vaso, só topo restante) | ejeta quando o print **termina** |
| print cancelado ou com erro | a fila é descartada (aperte Eject de novo) |
| print pausado | ejeta na hora (o bico já está estacionado) |
| o gate agendado virou o gate da cabeça (EndlessSpool) | não ejeta e avisa |

Se o movimento falhar (o filamento não sai do sensor), o Happy Hare trata como erro de MMU e **pausa** o print; os gates que faltavam continuam na fila.

### OrcaSlicer: a linha que avisa o tipo de extrusão

Em **Impressora > G-code da máquina > Change extrusion role G-code** (`change_extrusion_role_gcode`):

```
_ULTIMA_ROLE ROLE={extrusion_role}
```

O preset `orca/HH Q2 - 0.4mm nozzle (Henrique).json` do repositório já vem com ela. O Orca insere esse G-code a cada troca de tipo, **depois** do deslocamento até o começo do novo trecho e antes da primeira extrusão dele (`GCode::_extrude_piece`, conferido no código do OrcaSlicer 2.5.2 e do `main` em 01/12/2026). O valor do infill esparso é `InternalInfill`; os outros (`Perimeter`, `ExternalPerimeter`, `SolidInfill`, `TopSolidInfill`...) só registram que o G-code tem as linhas. Sem o patch G instalado, o Klipper da QIDI ignora `_ULTIMA_ROLE` sem mensagem (`cmd_default` com o aviso de comando desconhecido comentado), então o preset não atrapalha. O comando é Python (registrado pelo patch), não macro: roda a cada troca de tipo sem custo de template.

## Por que precisa de patch

A box da Q2 tem um motor de engrenagem por gate, um sensor de entrada por gate (`pre_gate`) e um sensor compartilhado na junção (`mmu_gate`), mas **nenhum sensor depois de cada engrenagem** (`mmu_gear_N`). No Happy Hare 3.4.2:

1. Sem esse sensor, ejetar um gate com outro carregado é recusado ("Operation not possible. Filament is loaded").
2. O caminho que ele usaria (crossload) chama a rotina de descarga, que com filamento carregado descarregaria **a cabeça**, e no fim marca o estado global do filamento como "descarregado".

Então o patch não tira a trava: ele desvia esse caso para um caminho próprio (`_ultima_eject_free_gate`), que seleciona o gate, recua só a engrenagem dele (o mesmo movimento do `_eject_from_gate` original, com parada no sensor de entrada), devolve a seleção ao gate carregado e restaura a sincronização. O estado do filamento da cabeça não é tocado. Sem nada carregado, ou com o gate da cabeça, segue o `MMU_EJECT` original.

## Instalação

```bash
~/Ultima-Q2/ultima.sh install eject
```

ou, sem o instalador:

```bash
~/Ultima-Q2/scripts/install_eject.sh
sudo systemctl restart klipper
```

Backup do `mmu.py` em `mmu.py.pre_ejectfree.bak` (uma vez). Assim como os patches B, D e F, ele some se o Happy Hare for atualizado ou o AIO for reinstalado; nesse caso, rode `ultima.sh reapply`.

## Primeiro teste (recomendado)

1. Impressora parada, filamento carregado na cabeça (gate X). Rode `MMU_STATUS` e anote o resultado.
2. `MMU_EJECT GATE=<outro gate com filamento>` (ou o botão Eject na HelixScreen). O filamento deve recuar até sair da entrada da box.
3. `MMU_STATUS` de novo: o gate X continua selecionado e carregado; só o gate ejetado aparece vazio.
4. Depois, num print multicor de teste (fatiado com a linha do Orca acima): ejete um gate que o print não usa. Deve aparecer "will be ejected at the next sparse infill"; no próximo infill o bico vai ao bin, ejeta e volta. Tente também um gate que o print usa (deve recusar).
5. Opcional: no G-code fatiado, procure `_ULTIMA_ROLE ROLE=InternalInfill` para ver onde a ejeção pode acontecer.

## Desfazer

```bash
~/Ultima-Q2/ultima.sh revert eject
```

ou `~/Ultima-Q2/scripts/install_eject.sh --revert` (desfaz só o código deste patch; B, D e F ficam).
