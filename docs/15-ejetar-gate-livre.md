# 15. Ejetar um gate livre, inclusive imprimindo (patch G, opcional)

> **Estado:** escrito em 01/12/2026. Testado fora da impressora: o patch aplica, é idempotente e o `--revert` devolve o `mmu.py` da Q2 do autor byte a byte; a lógica nova rodou com um objeto falso do Happy Hare em 9 cenários (gate livre, gate do print, gate da cabeça, nada carregado, sem print, gate vazio, sensor de entrada vazio, reserva de EndlessSpool, falha no movimento). **Ainda não rodou na impressora.**

## O que muda

Com um filamento na cabeça (por exemplo, o do gate 1), o `MMU_EJECT GATE=n` dos outros gates (0, 2, 3) passa a funcionar. É o mesmo comando que o botão **Eject** da HelixScreen manda, então o botão também passa a funcionar.

| Gate pedido | Resultado |
| --- | --- |
| o que está na cabeça | o Happy Hare cuida, como antes (descarrega a cabeça; durante o print, não faz sentido) |
| usado pelo print em andamento | **recusado**: "Gate 3 is used by this print (T2): not ejected" |
| livre | ejetado: só a engrenagem dele recua, até o filamento sair do sensor de entrada; o gate fica marcado como vazio |
| livre, mas reserva de EndlessSpool de um gate do print | ejetado, com aviso: um fim de spool nesse grupo não vai ter para onde trocar |
| já vazio | só avisa |
| o sensor de entrada já não vê filamento | marca o gate como vazio, sem mover nada |

**Gates do print:** vêm do `MMU_START_SETUP ... REFERENCED_TOOLS=...` que o start G-code do OrcaSlicer manda no início (as ferramentas usadas), convertidas em gates pelo mapa ferramenta→gate (TTG) do Happy Hare. Sem print em andamento, a única trava é o gate da cabeça.

**Durante o print:** a ejeção entra na fila do G-code, então o bico fica parado alguns segundos onde estiver enquanto a engrenagem recua (homing para fora do sensor de entrada, a `gear_unload_speed`). Pode deixar uma pequena marca na peça. Escolha consciente: é o gate que o modelo não usa. Se o movimento falhar (o filamento não sai do sensor), o Happy Hare trata como erro de MMU e **pausa** o print.

## Por que precisa de patch

A box da Q2 tem um motor de engrenagem por gate, um sensor de entrada por gate (`pre_gate`) e um sensor compartilhado na junção (`mmu_gate`), mas **nenhum sensor depois de cada engrenagem** (`mmu_gear_N`). No Happy Hare 3.4.2:

1. Sem esse sensor, ejetar um gate com outro carregado é recusado ("Operation not possible. Filament is loaded").
2. O caminho que ele usaria (crossload) chama a rotina de descarga, que com filamento carregado descarregaria **a cabeça**, e no fim marca o estado global do filamento como "descarregado".

Então o patch não tira a trava: ele desvia esse caso para um caminho próprio (`_ultima_eject_free_gate`), que seleciona o gate, recua só a engrenagem dele (o mesmo movimento do `_eject_from_gate` original, com parada no sensor de entrada), devolve a seleção ao gate carregado e restaura a sincronização. O estado do filamento da cabeça não é tocado. Nada carregado, ou o gate da cabeça: segue o `MMU_EJECT` original.

## Instalação

```bash
~/Ultima-Q2/ultima.sh install eject
```

ou, sem o instalador:

```bash
~/Ultima-Q2/scripts/install_eject.sh
sudo systemctl restart klipper
```

Backup do `mmu.py` em `mmu.py.pre_ejectfree.bak` (uma vez). Como os patches B, D e F, some se o Happy Hare for atualizado ou o AIO reinstalado: `ultima.sh reapply`.

## Primeiro teste (recomendado)

1. Impressora parada, filamento carregado na cabeça (gate X). `MMU_STATUS`: anote.
2. `MMU_EJECT GATE=<outro gate com filamento>` (ou o botão Eject na HelixScreen). O filamento deve recuar até sair da entrada da box.
3. `MMU_STATUS` de novo: o gate X continua selecionado e carregado; só o gate ejetado aparece vazio.
4. Depois, num print multicor de teste: ejete um gate que o print não usa, e tente um que ele usa (deve recusar).

## Desfazer

```bash
~/Ultima-Q2/ultima.sh revert eject
```

ou `~/Ultima-Q2/scripts/install_eject.sh --revert` (desfaz só o código deste patch; B, D e F ficam).
