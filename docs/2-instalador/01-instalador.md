# 2.1 O instalador (`ultima.sh`)

O `ultima.sh` é a parte 2 do [passo a passo](../../PASSO-A-PASSO.md): faz na impressora tudo o que os guias 2.2 a 2.11 descrevem e que pode ser automatizado com segurança. Isso inclui: base do sistema, AIO do superuser (terceiros, em versões fixas), patches do Ultima-Q2, Spoolman, RFID, reaplicação depois de atualizações, backup e restauração. O downgrade ([parte 1](../1-downgrade/02-downgrade-windows.md)), a calibração ([2.5](05-calibracao.md)) e o OrcaSlicer ([parte 3](../3-orcaslicer/01-orcaslicer.md)) continuam manuais.

> **Estado:** versão 1.2.0 (11/12/2026): versões fixas de todo o código de terceiros ([third_party/VERSIONS.md](../../third_party/VERSIONS.md)) e instalador do BunnyBox próprio (`scripts/install_bunnybox.sh`), testados fora da impressora (usuário `mks` simulado, sem systemd, com o instalador do Happy Hare substituído por um stub). **Ainda não rodou na impressora.** Versão 1.1.0 (01/12/2026): instalação guiada (`setup`), testada numa cópia dos arquivos da Q2 do autor (retoma do ponto certo, pula o que já está feito, para na calibração). Versão 1.0.0 testada fora da impressora em 28/11/2026, numa cópia dos arquivos originais da Q2 do autor (antes dos patches), com Moonraker simulado e `sudo` que só registra os comandos. O resultado da instalação completa saiu idêntico, byte a byte, aos arquivos da impressora real. Ainda não foi testada numa instalação do zero em uma impressora real.

## Como funciona a distribuição

O que é de terceiros vem com **versões fixas**: o AIO do Qidi-Q2-superuser, o Happy Hare (fork BunnyBox), os configs da Q2 e o Mainsail estão em [`third_party/`](../../third_party/VERSIONS.md); o HelixScreen v1.1.2 e o `bunnybox_macros.cfg` são baixados da fonte original numa versão fixa e conferidos por sha256. Na hora do `aio`, o [`scripts/prepare_aio.py`](../../scripts/prepare_aio.py) gera, a partir da cópia do AIO, uma versão que só troca os endereços de download; o instalador do BunnyBox é o [`scripts/install_bunnybox.sh`](../../scripts/install_bunnybox.sh), escrito do zero (o original não tem licença). Nada vem da branch `main` de outro projeto. Créditos e licenças: [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md).

## Começar

Na impressora (`ssh mks@<IP_DA_IMPRESSORA>`, senha `makerbase`), como **`mks`**, nunca como root:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/IceD-cmd/Ultima-Q2/main/install.sh)
```

O bootstrap usa o git, se existir; sem ele (o firmware 1.1.1 não traz o git), baixa o pacote `.tar.gz`. Depois do passo **Base do sistema**, que instala o git, rode o bootstrap de novo para trocar a cópia por um clone (a cópia antiga é renomeada, não apagada) e ter o `update`.

**Sem acesso ao GitHub na impressora**, o bootstrap não consegue baixar. Copie a pasta pelo PC e abra o instalador:

```bash
scp -r Ultima-Q2 mks@<IP_DA_IMPRESSORA>:~/          # no PC
~/Ultima-Q2/ultima.sh                               # na impressora
```

## Instalação guiada (recomendado)

Menu **`i`**, ou `ultima.sh setup`. Faz tudo na ordem, um passo de cada vez, perguntando antes de cada mudança:

| Passo | O que faz | Pula se |
| --- | --- | --- |
| 1 | base do sistema: apt do Debian oficial, git, bloqueio da nuvem da QIDI ([2.2](02-base.md)) | `sources.list` já no Debian oficial, git presente e nuvem bloqueada |
| 2 | AIO do superuser: baixa e abre o menu dele, opções 1, 7, 9 ([2.3](03-aio-superuser.md)) | o Happy Hare já está instalado |
| 3 | patches obrigatórios A, B, C ([2.4](04-patches-obrigatorios.md)), com reinício do Klipper | já instalados |
| 4 | calibração: **para** e mostra o que calibrar ([2.5](05-calibracao.md)); na volta, pergunta se já está feita | você já confirmou (fica gravado em `~/.ultima-q2/calibrated`) |
| 5 | Spoolman: pergunta se você usa e o endereço; ou registra que não usa ([2.6](06-spoolman.md)) | já configurado, ou já registrado que não usa |
| 6 | módulos opcionais: lista o que falta (E, F, D, G e, com Spoolman, RFID) e pergunta **uma vez** "Instalar todos de uma vez?". Se você responder não, ele oferece a escolha um a um | cada módulo já instalado |
| 7 | `status`: módulos, serviços e gates | — |

Se parar em qualquer passo (erro, calibração ou cancelamento), rodar `ultima.sh setup` de novo continua dali. A calibração só é confirmada no terminal: com `--yes`, o setup para nela.

## Passo a passo à mão (mesmo resultado)

| # | Menu | Comando | O que faz |
| --- | --- | --- | --- |
| 1 | 1 | `ultima.sh doctor` | confere usuário, firmware, Klipper, Happy Hare, acesso ao GitHub |
| 2 | 2 | `ultima.sh base` | apt para o Debian oficial, git, bloqueio da nuvem da QIDI ([2.2](02-base.md)) |
| 3 | 3 | `ultima.sh aio` | abre o AIO do superuser (cópia fixa) e o menu dele: opções 1, 7, 9 ([2.3](03-aio-superuser.md)) |
| 4 | 4 | `ultima.sh install recommended` | patches A, B, C + E + F |
| 5 | — | — | calibração, à mão ([2.5](05-calibracao.md)) |
| 6 | 6 | `ultima.sh spoolman http://<IP>:7912` ou `ultima.sh spoolman off` | **opcional**: com Spoolman, `[spoolman]` no `moonraker.conf` + `spoolman_support: push`; sem ele, só registra a escolha ([2.6](06-spoolman.md)) |
| 7 | 5 | `ultima.sh install runout eject rfid` | opcionais: fim de spool, ejetar gate livre, RFID |
| 8 | s | `ultima.sh status` | tudo conferido |

## Comandos

| Comando | Muda algo? | Descrição |
| --- | --- | --- |
| *(nenhum)* | — | menu |
| `setup` | sim | instalação guiada (acima), retomável |
| `doctor` | não | diagnóstico |
| `status` | não | módulos (instalado / parcial / não instalado), opções gravadas, serviços e gates |
| `base` | sim (sudo) | `/etc/apt/sources.list`, `apt-get update`, git, `/etc/hosts` |
| `aio` | sim | prepara o AIO da cópia fixa (`third_party/qidi-q2-superuser`, RC3.04) e executa |
| `aio-fix` | sim | remove os `## AIO_DISABLED: ` que o Revert do AIO RC3.04 deixa |
| `install MÓDULOS` | sim | `core rfid runout printstart orcatemp eject`, ou `recommended`, ou `all` |
| `revert MÓDULOS` | sim | remove `rfid runout printstart orcatemp eject` (o `core` não tem remoção) |
| `reapply` | sim | reinstala tudo o que você escolheu antes |
| `update` | sim | `git pull` do Ultima-Q2 e `reapply` com a versão nova |
| `spoolman URL` | sim | configura o Spoolman; o RFID passa a usar o mesmo endereço |
| `spoolman off` | só se pedir | para quem não usa o Spoolman: registra a escolha (o `doctor`, o `status` e o `check.sh` param de acusar a falta, o `install all` deixa o RFID de fora, `install rfid` é recusado). Se já houver Spoolman configurado, pergunta se remove (`[spoolman]` + `spoolman_support: off`, com backup) |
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
- **Reinício adequado:** código Python (A–D, F, G, RFID) → `sudo systemctl restart klipper`; só config (E) → `FIRMWARE_RESTART`; Spoolman → Moonraker e Klipper. Pergunta antes, nunca reinicia com a impressora imprimindo, e espera o Klipper voltar `ready`.
- **Alerta:** se o `moonraker.conf` oferecer atualizar o Happy Hare pelo Fluidd/Mainsail, o `doctor` avisa para não atualizar: isso troca o fork BunnyBox e apaga os patches.

## Depois de atualizações

O instalador guarda em `~/.ultima-q2/modules` o que você escolheu instalar. Depois de reinstalar o AIO, atualizar o Happy Hare ou restaurar algo, `ultima.sh status` mostra os módulos afetados como `parcial` ou `não instalado` com `*`, e `ultima.sh reapply` reinstala tudo.

## Para testar fora da impressora

As variáveis `ULTIMA_MOONRAKER`, `ULTIMA_EXPECT_USER`, `ULTIMA_SUDO`, `ULTIMA_ISO_FILE` e `ULTIMA_QIDI_HOME` trocam o endereço do Moonraker, o usuário esperado, o comando de sudo e os arquivos usados para detectar o firmware. Existem só para testes; na impressora, não defina nenhuma.
