# 2.1 O instalador (`ultima.sh`)

O `ultima.sh` é a parte 2 do [passo a passo](../../PASSO-A-PASSO.md): faz na impressora tudo o que os guias 2.2 a 2.11 descrevem e que pode ser automatizado com segurança. Isso inclui: base do sistema, AIO do superuser (terceiros, em versões fixas), patches do Ultima-Q2, Spoolman, RFID, reaplicação depois de atualizações, backup e restauração. O downgrade ([parte 1](../1-downgrade/02-downgrade-windows.md)), a calibração ([2.5](05-calibracao.md)) e o OrcaSlicer ([parte 3](../3-orcaslicer/01-orcaslicer.md)) continuam manuais.

> **Estado:** versão 1.8.1 (13/12/2026): `G29 MESH=...` funciona (o Klipper lê os parâmetros do `G29` letra por letra; o macro agora lê o `rawparams`), o teste do papel do `nivelar` para de fato no canto de referência, e o `tests/test_macros.py` passa os parâmetros dos comandos G/M como o Klipper, e o `update` do módulo `fluidd` não para mais com "a porta 81 já está em uso" (o site do nginx ficava sem leitura para o `mks`). Versão 1.8.0 (13/12/2026): comando `acelerometro`, experimental, para corrigir a taxa do acelerômetro do cabeçote ([2.15](15-acelerometro.md)); testado só fora da impressora, com o flasher simulado. Versão 1.7.0 (13/12/2026): correções da revisão: o `setup` não instala por padrão os módulos experimentais (runout, eject, fluidd, nivelar), o print start volta aos padrões do AIO, o script não reinicia o Klipper quando não consegue confirmar que a impressora está parada (`--force` para seguir), patch A–C que falha volta o backup sozinho, o `base` oferece trocar a senha de fábrica e o Fluidd é conferido por sha256. Testado fora da impressora. Versão 1.6.0 (11/12/2026): versões fixas de todo o código de terceiros ([third_party/VERSIONS.md](../../third_party/VERSIONS.md)) e instalador do BunnyBox próprio (`scripts/install_bunnybox.sh`), testados fora da impressora (usuário `mks` simulado, sem systemd, com o instalador do Happy Hare substituído por um stub). **Ainda não rodou na impressora.** Versão 1.5.0 (04/12/2026): a organização das macros vira o passo 7 da instalação guiada, o `update` a reaplica e `macros --export` leva ajustes feitos no Fluidd para o arquivo. Versão 1.4.0 (04/12/2026): comando `macros` para organizar as macros do Fluidd ([2.14](14-macros.md)). Módulo opcional `nivelar`, assistente de nivelamento da mesa ([2.13](13-nivelar.md)), testado fora da impressora. Versão 1.3.0 (04/12/2026): `update` atualiza só os módulos que mudaram, testado fora da impressora com o Happy Hare 3.42 real (patch G alterado entre dois commits: código antigo removido, novo aplicado, F intocado; mudança só de docs não mexe em nada; bootstrap num clone antigo sem registro). Versão 1.2.0 (02/12/2026): módulo opcional `fluidd`, o Fluidd oficial em paralelo na porta 81 ([2.12](12-fluidd.md)), testado fora da impressora com nginx real. Versão 1.1.0 (01/12/2026): instalação guiada (`setup`), testada numa cópia dos arquivos da Q2 do autor (retoma do ponto certo, pula o que já está feito, para na calibração). Versão 1.0.0 testada fora da impressora em 28/11/2026, numa cópia dos arquivos originais da Q2 do autor (antes dos patches), com Moonraker simulado e `sudo` que só registra os comandos. O resultado da instalação completa saiu idêntico, byte a byte, aos arquivos da impressora real. Ainda não foi testada numa instalação do zero em uma impressora real.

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
| 6 | módulos opcionais: lista o que falta (E, F, D, G, Fluidd oficial na porta 81, assistente de nivelamento e, com Spoolman, RFID) e pergunta **uma vez** "Instalar todos de uma vez?". Se você responder não, ele oferece a escolha um a um | cada módulo já instalado |
| 7 | macros do Fluidd: aplica `fluidd/macros_layout.json` (categorias, internas escondidas), pergunta antes (padrão: sim) ([2.14](14-macros.md)) | já aplicada, ou já recusada (`~/.ultima-q2/macros`) |
| 8 | `status`: módulos, serviços e gates | — |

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
| `aio-fix` | sim | remove os `## AIO_DISABLED: ` que o Revert do AIO RC3.04 deixa. Com o Happy Hare instalado, recusa (os prefixos são do próprio AIO e são necessários); `--force` para insistir |
| `install MÓDULOS` | sim | `core rfid runout printstart orcatemp eject fluidd nivelar`, ou `recommended`, ou `all` |
| `revert MÓDULOS` | sim | remove `rfid runout printstart orcatemp eject fluidd nivelar` (o `core` não tem remoção) |
| `reapply` | sim | reinstala tudo o que você escolheu antes |
| `update` | sim | baixa a versão nova do Ultima-Q2 e atualiza **só os módulos cujos arquivos mudaram** (ver "Atualizar o Ultima-Q2" abaixo) |
| `update --check` | não | mostra os commits novos, os arquivos e os módulos afetados, sem alterar nada |
| `macros [--check]` | sim (banco do Moonraker) | organiza as macros do Fluidd em categorias, a partir de `fluidd/macros_layout.json` ([2.14](14-macros.md)) |
| `macros --export [ARQUIVO]` | não | grava a organização atual do Fluidd no formato do `macros_layout.json` (padrão: `~/ultima-backups/macros_layout-*.json`) |
| `macros --revert ARQUIVO` | sim | volta a organização anterior das macros |
| `spoolman URL` | sim | configura o Spoolman; o RFID passa a usar o mesmo endereço |
| `spoolman off` | só se pedir | para quem não usa o Spoolman: registra a escolha (o `doctor`, o `status` e o `check.sh` param de acusar a falta, o `install all` deixa o RFID de fora, `install rfid` é recusado). Se já houver Spoolman configurado, pergunta se remove (`[spoolman]` + `spoolman_support: off`, com backup) |
| `acelerometro [status\|medir\|backup\|aplicar\|reverter]` | `aplicar`/`reverter` regravam o firmware do cabeçote | **experimental**: corrige a taxa do acelerômetro LIS2DW (~390 → ~1600 Hz). Fora dos módulos: nunca roda no `setup`, `install all`, `reapply` ou `update` ([2.15](15-acelerometro.md)) |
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
- **Reinício adequado:** código Python (A–D, F, G, RFID) → `sudo systemctl restart klipper`; só config (E) → `FIRMWARE_RESTART`; Spoolman → Moonraker e Klipper; Fluidd oficial → só o nginx (`reload`). Pergunta antes, nunca reinicia com a impressora imprimindo, e espera o Klipper voltar `ready`.
- **Alerta:** se o `moonraker.conf` oferecer atualizar o Happy Hare pelo Fluidd/Mainsail, o `doctor` avisa para não atualizar: isso troca o fork BunnyBox e apaga os patches.

## Atualizar o Ultima-Q2

Na impressora, com o GitHub liberado:

```bash
~/Ultima-Q2/ultima.sh update --check   # o que mudou, sem alterar nada
~/Ultima-Q2/ultima.sh update           # aplica
```

(ou opção **8** do menu). O `update`:

1. Baixa a branch atual do clone (`git fetch`) e avança o código. Se o histórico local não se ligar ao do GitHub (clone raso, branch trocada), pergunta antes de alinhar; mudanças locais não commitadas bloqueiam tudo.
2. Compara a versão **aplicada na impressora** (`~/.ultima-q2/applied`, gravada no fim do `setup`, do `reapply` e de cada `update`) com a nova e lista os arquivos que mudaram.
3. Mapeia arquivo → módulo e mexe **só nos módulos instalados que mudaram**:

| Mudou | O que o `update` faz |
| --- | --- |
| `scripts/apply_patches.sh` | reaplica o `core` (A, B, C: o que já está aplicado é pulado) |
| `runout/`, `orcatemp/`, `eject/` (+ `scripts/install_*.sh`) | tira **só o código Python** do patch (D, F ou G) do `mmu.py` com os scripts da versão anterior (se falharem, com os da nova) e instala o novo. Parâmetros do `mmu_parameters.cfg`, includes e opções gravadas ficam |
| `printstart/` | reinstala o E (copia o `.cfg` novo; as edições do `gcode_macro.cfg` reconhecem o que já foi feito; as opções do `ULTIMA_PRINT_OPTS` ficam no `saved_variables.cfg`) |
| `rfid/` | reinstala o RFID (copia os `.py` e o catálogo). O seu `bb_rfid.cfg` **não** é sobrescrito: se o do repositório mudou, o `update` avisa para comparar |
| `scripts/install_fluidd.sh` | reinstala o Fluidd oficial (só baixa se a versão fixada mudou) |
| `nivelar/` | reinstala o assistente de nivelamento (copia o `.cfg`; o include já está) |
| `orca/` | nada na impressora; avisa para reimportar o preset no OrcaSlicer |
| `fluidd/macros_layout.json` | se a organização das macros foi aplicada (passo 7 ou `ultima.sh macros`), reaplica no fim; senão, só avisa |
| `scripts/spoolman_config.py` | nada; avisa para rodar `ultima.sh spoolman <URL>` de novo, se usa Spoolman |
| `third_party/`, `scripts/install_bunnybox.sh`, `scripts/install_helixscreen.sh`, `scripts/prepare_aio.py` | nada; avisa que as versões fixas de terceiros só valem rodando `ultima.sh aio` de novo (reinstala o BunnyBox, mantendo a calibração) e depois `ultima.sh reapply` |
| `ultima.sh`, `install.sh`, `scripts/check.sh`, docs, testes | nada na impressora |

4. Faz o backup, aplica e reinicia só o que os módulos atualizados pedem (Klipper, `FIRMWARE_RESTART` ou nada).

Módulos que mudaram, mas não estão instalados, só são listados (`ultima.sh install X`). Se um módulo falhar, o `applied` não avança: o próximo `update` tenta de novo. Se não houver registro da versão aplicada (instalação anterior à 1.3.0), vale a versão do clone antes do `update`; e o bootstrap, rodado de novo num clone existente, só atualiza o código e grava essa referência, deixando a aplicação para o `update`.

O `reapply` continua existindo para o caso oposto: o código do Ultima-Q2 não mudou, mas um patch sumiu da impressora (AIO reinstalado, Happy Hare atualizado, `restore`).

## Depois de atualizar o AIO ou o Happy Hare, ou de restaurar um backup

O instalador guarda em `~/.ultima-q2/modules` o que você escolheu instalar. Depois de reinstalar o AIO, atualizar o Happy Hare ou restaurar algo, `ultima.sh status` mostra os módulos afetados como `parcial` ou `não instalado` com `*`, e `ultima.sh reapply` reinstala tudo.

## Para testar fora da impressora

As variáveis `ULTIMA_MOONRAKER`, `ULTIMA_EXPECT_USER`, `ULTIMA_SUDO`, `ULTIMA_ISO_FILE`, `ULTIMA_QIDI_HOME` e `ULTIMA_NGINX_DIR` trocam o endereço do Moonraker, o usuário esperado, o comando de sudo, os arquivos usados para detectar o firmware e a pasta do nginx. Existem só para testes; na impressora, não defina nenhuma.
