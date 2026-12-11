# 1.1 Por que o projeto é feito para a 1.1.1, e o que muda com os mods

O Ultima-Q2 foi desenvolvido para o firmware oficial **1.1.1**. Não é uma recomendação de versão: é a versão em que a integração Klipper/Happy Hare + Spoolman + OrcaSlicer é possível hoje. Aqui estão os motivos, o que se perde e o que se ganha com os mods.

## Por que a 1.1.1

### 1. O mod da box só instala na 1.1.1

O instalador AIO do [Qidi-Q2-superuser](https://github.com/Camden-Winder/Qidi-Q2-superuser), que instala o Happy Hare (BunnyBox) e a HelixScreen, detecta o layout do firmware antes de mexer em qualquer coisa ([código, linhas 24–80 do `aio_menu.sh`](https://github.com/Camden-Winder/Qidi-Q2-superuser/blob/b7d88e7a009caa60260a141149571d8f744480e9/Q2/aio_menu.sh#L24-L80)):

| Layout | Como ele detecta | Instalação |
| --- | --- | --- |
| `legacy_mks` (firmware 1.1.1) | usuário `mks`, `/home/mks/printer_data/config` | permitida |
| `q2_112` (firmware 1.1.2 em diante) | usuário `qidi`, serviço `qidi-client` | marcada "unsupported", instalações desativadas |

Na versão RC3.04, usada aqui, qualquer firmware a partir da 1.1.2 fica de fora.

### 2. O firmware novo tira o controle da box do Klipper

Depois da 1.1.1, a QIDI mudou o modelo de uso da box e do app:

- **01.01.02.01** (junho/2026) trouxe uma interface nova e passou o controle para o app QIDI Maker; o QIDI Link deixou de funcionar nessa versão e nas seguintes ([resumo das mudanças](https://printer-hub.ru/en/posts/qidi-q2-known-issues)).
- A própria QIDI avisa que, depois da atualização, só as versões mais recentes do QIDI Maker e do QIDI Studio funcionam, e que **o filamento da box não deve ser gerenciado pelo Fluidd**: deve ser configurado pelo QIDI Studio. Se aparecer o erro `QDC_100_005_000_001`, a QIDI também orienta descarregar o filamento, restaurar as configurações de fábrica e reconfigurar a box ([histórico de firmware da QIDI](https://wiki.qidi3d.com/en/Q2/firmware-release-history)).
- **01.01.03.04** (23/11/2026) passou a esconder a página de edição de filamento no Fluidd ([notas da versão no QIDI Maker](https://www.qidimaker.com/en/downloads/firmware/Q2)).

Este projeto faz o contrário: a box é controlada pelo Klipper (Happy Hare), o filamento é organizado no Spoolman e o fatiador é o OrcaSlicer, tudo na rede local e sem nuvem.

### 3. A experiência na impressora do autor

Em novembro de 2026, no firmware oficial mais recente, a box travou tentando ejetar o slot errado (erros `QDE_004_009` / `QDC_100_005_000_001`). A impressora voltou para a 1.1.1 em 21/11/2026 ([02-downgrade-linux.md](02-downgrade-linux.md); há também o caminho por [Windows](02-downgrade-windows.md)), e os mods foram reaplicados.

### O que se perde

- **Correções da QIDI lançadas depois da 1.1.1.** Exemplos do changelog: na 01.01.02.03, um caso raro em que o aquecimento do bico desligava durante o print; na 01.01.03.04, a validação de diâmetro/tipo de bico ([arquivo de firmwares com changelog](https://github.com/kokoc26/qidi-q2-fw), [notas no QIDI Maker](https://www.qidimaker.com/en/downloads/firmware/Q2)). Não foi verificado se esses problemas também existem na 1.1.1.
- **O app QIDI Maker e a nuvem da QIDI.** Aqui a nuvem é bloqueada de propósito ([../2-instalador/02-base.md](../2-instalador/02-base.md)).
- **Suporte da QIDI** para o software modificado. A QIDI recomenda manter o firmware mais recente ([página de downloads](https://qidi3d.com/pages/firmware-download)).
- **Sistema sem atualização de segurança.** O Debian 11 da impressora saiu de suporte em 31/08/2026 ([../2-instalador/02-base.md](../2-instalador/02-base.md)). A impressora deve ficar só na rede local.

### Atualizações de firmware

Com o projeto instalado, não aceite atualização da QIDI, nem online nem por pendrive: atualizar o firmware desfaz o layout `legacy_mks` e todos os patches. O resto (Spoolman, OrcaSlicer, os scripts deste repositório) pode ser atualizado, reaplicando os patches quando for o caso.

## O que se ganha com os mods

Validado na impressora do autor (QIDI Q2 Combo, 1.1.1, AIO RC3.04, Happy Hare 3.4.2 do fork BunnyBox).

| Ganho | Como | Estado |
| --- | --- | --- |
| Box controlada pelo Klipper, com EndlessSpool, sensores e calibração por gate | Happy Hare (BunnyBox) | validado |
| Tela touch moderna e Mainsail além do Fluidd | HelixScreen, Mainsail | validado |
| Consumo descontado do spool certo e spool ativo trocado sozinho | Spoolman em modo `push` | validado |
| Orca sincroniza os 4 gates com cor e material, envia e imprime direto | agente Moonraker + patches B e C | validado |
| Leitura de tag RFID na box, sem gravar firmware na box, atribuindo o spool ao gate | `bb_rfid` ([../2-instalador/11-rfid.md](../2-instalador/11-rfid.md)) | validado com NTAG; tags Bambu e o modo sem giro ainda não |
| Fim de spool sem filamento preso no tubo: imprime a sobra e só pausa no sensor do extrusor | patch D | validado em 28/11/2026 |
| Malha só na área das peças, com opção de pular a sondagem; filamento fica no bico no fim | patch E | `adaptive` e leave-in-head validados; `saved`/`full` ainda não |
| Toda temperatura técnica vem do Orca, nunca do Spoolman | patch F | instalado em 28/11/2026, aguardando o primeiro print |
| Sem nuvem e sem atualização automática | `/etc/hosts` + bloqueio no roteador | validado |

## O que custa

- **Patches em código de terceiros.** Qualquer atualização do Happy Hare, do AIO ou do firmware desfaz os patches; é preciso reaplicar (ver [Manutenção em ../4-uso/01-uso-diario.md](../4-uso/01-uso-diario.md#manutenção)).
- **Uma impressora só.** O caminho foi testado numa máquina, com estas versões exatas.
- **Instalação longa:** downgrade por eMMC, AIO, até 7 patches (A a G), calibração completa.
