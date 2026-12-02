# 14. O instalador (`ultima.sh`)

O `ultima.sh` faz, na impressora, tudo o que os documentos 02–12 descrevem e que dá para automatizar com segurança: base do sistema, AIO do superuser, patches, RFID, Spoolman, reaplicação depois de atualizações, backup e restauração. O downgrade para a 1.1.1 ([Windows](01-downgrade-windows.md) ou [Linux](01-downgrade-linux.md)) e a calibração ([05](05-calibracao.md)) continuam manuais.

> **Estado:** versão 1.0.0, testada fora da impressora em 28/11/2026: uma cópia dos arquivos originais da Q2 do autor (antes dos patches), com Moonraker simulado e `sudo` que só registra os comandos. O resultado da instalação completa saiu idêntico, byte a byte, aos arquivos da impressora real. Ainda não rodou numa instalação do zero numa impressora.

## Como funciona a distribuição

O Ultima-Q2 distribui **só o código dele**. O que é de terceiros (o AIO do Qidi-Q2-superuser e, por ele, o Happy Hare/BunnyBox, a HelixScreen, o KAMP) é baixado **da fonte original, na hora**, pelo comando `aio`. Créditos e licenças: [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## Começar

Na impressora (`ssh mks@<IP_DA_IMPRESSORA>`, senha `makerbase`), como **`mks`**, nunca como root:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IceD-cmd/Ultima-Q2/main/install.sh)
```

O bootstrap usa git se existir; sem git (o firmware 1.1.1 vem sem), baixa o pacote `.tar.gz`. Depois do passo **Base do sistema**, que instala o git, rode o bootstrap de novo para trocar a cópia por um clone (a cópia antiga é renomeada, não apagada) e ter o `update`.

**Sem acesso ao GitHub na impressora**, o bootstrap não consegue baixar. Copie a pasta pelo PC e abra o instalador:

```bash
scp -r Ultima-Q2 mks@<IP_DA_IMPRESSORA>:~/          # no PC
~/Ultima-Q2/ultima.sh                               # na impressora
```

## Ordem numa instalação nova

| # | Menu | Comando | O que faz |
| --- | --- | --- | --- |
| 1 | 1 | `ultima.sh doctor` | confere usuário, firmware, Klipper, Happy Hare, acesso ao GitHub |
| 2 | 2 | `ultima.sh base` | apt para o Debian oficial, git, bloqueio da nuvem da QIDI ([02](02-base.md)) |
| 3 | 3 | `ultima.sh aio` | baixa o AIO do superuser e abre o menu dele: opções 1, 7, 9 ([03](03-superuser-aio.md)) |
| 4 | 4 | `ultima.sh install recommended` | patches A, B, C + E + F |
| 5 | — | — | calibração, à mão ([05](05-calibracao.md)) |
| 6 | 6 | `ultima.sh spoolman http://<IP>:7912` ou `ultima.sh spoolman off` | **opcional**: com Spoolman, `[spoolman]` no `moonraker.conf` + `spoolman_support: push`; sem, só registra a escolha ([06](06-spoolman.md)) |
| 7 | 5 | `ultima.sh install rfid runout eject` | opcionais: RFID, fim de spool e ejetar gate livre |
| 8 | s | `ultima.sh status` | tudo conferido |

## Comandos

| Comando | Muda algo? | Descrição |
| --- | --- | --- |
| *(nenhum)* | — | menu |
| `doctor` | não | diagnóstico |
| `status` | não | módulos (instalado / parcial / não instalado), opções gravadas, serviços e gates |
| `base` | sim (sudo) | `/etc/apt/sources.list`, `apt-get update`, git, `/etc/hosts` |
| `aio [--ref BRANCH]` | sim | baixa `Q2/aio_menu.sh` do superuser (branch `main` por padrão) e executa |
| `aio-fix` | sim | remove os `## AIO_DISABLED: ` que o Revert do AIO RC3.04 deixa |
| `install MÓDULOS` | sim | `core rfid runout printstart orcatemp eject`, ou `recommended`, ou `all` |
| `revert MÓDULOS` | sim | remove `rfid runout printstart orcatemp eject` (o `core` não tem remoção) |
| `reapply` | sim | reinstala tudo o que você escolheu antes |
| `update` | sim | `git pull` do Ultima-Q2 e `reapply` com a versão nova |
| `spoolman URL` | sim | configura o Spoolman; o RFID passa a usar o mesmo endereço |
| `spoolman off` | só se pedir | não uso o Spoolman: registra a escolha (o `doctor`, o `status` e o `check.sh` param de acusar a falta, o `install all` deixa o RFID de fora, `install rfid` é recusado). Se já houver Spoolman configurado, pergunta se remove (`[spoolman]` + `spoolman_support: off`, com backup) |
| `backup` | — | cria um backup agora |
| `restore [ARQUIVO]` | sim | restaura um backup (faz um backup do estado atual antes) |

Opções: `--yes` responde sim a todas as perguntas, inclusive de `revert` e `restore`; `--no-restart` não reinicia nada no fim.

## Proteções

- **Antes de qualquer mudança:** recusa rodar como root, com outro usuário, com o firmware de layout `qidi` (1.1.2+) ou com a impressora `printing`/`paused`.
- **Pré-requisitos de todos os módulos escolhidos** (Happy Hare 3.42, `[gcode_macro G29]` do AIO, permissão de escrita em cada arquivo) são conferidos **antes** do backup e da primeira mudança: se faltar algo, nada é alterado.
- **Backup** completo antes de mudar (`~/ultima-backups/backup-<data>-<motivo>.tar.gz`): `printer_data/config`, o código do Happy Hare (`extras/mmu`), os arquivos do Klipper que os patches tocam e o estado do instalador. Ficam os 10 mais recentes; os mais antigos **criados pelo instalador** são apagados.
- **Log** de cada execução em `~/ultima-backups/logs/`.
- **Uma execução por vez** (trava em `~/.ultima-q2/lock`).
- **Remoção independente da ordem:** cada patch desfaz só o que ele escreveu. Remover o D não desfaz o F nem o G, e o contrário.
- **Reinstalar o que já está instalado** (`install` de novo, `reapply`) não muda nada nem acusa erro: cada script reconhece o próprio código e segue.
- **Reinício certo:** código Python (A–D, F, G, RFID) → `sudo systemctl restart klipper`; só config (E) → `FIRMWARE_RESTART`; Spoolman → Moonraker e Klipper. Pergunta antes, nunca reinicia com a impressora imprimindo, e espera o Klipper voltar `ready`.
- **Alerta:** se o `moonraker.conf` oferece atualizar o Happy Hare pelo Fluidd/Mainsail, o `doctor` avisa para não atualizar: isso troca o fork BunnyBox e apaga os patches.

## Depois de atualizações

O instalador guarda em `~/.ultima-q2/modules` o que você escolheu instalar. Depois de reinstalar o AIO, atualizar o Happy Hare ou restaurar algo, `ultima.sh status` mostra os módulos afetados como `parcial` ou `não instalado` com `*`, e `ultima.sh reapply` põe tudo de volta.

## Para testar fora da impressora

As variáveis `ULTIMA_MOONRAKER`, `ULTIMA_EXPECT_USER`, `ULTIMA_SUDO`, `ULTIMA_ISO_FILE` e `ULTIMA_QIDI_HOME` trocam o endereço do Moonraker, o usuário esperado, o comando de sudo e os arquivos usados para detectar o firmware. Existem só para testes; na impressora, não defina nenhuma.
