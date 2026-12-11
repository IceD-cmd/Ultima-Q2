# 2.12 Fluidd oficial em paralelo (opcional)

> **Estado:** escrito em 02/12/2026. Testado fora da impressora (nginx real, Moonraker simulado): instala, é idempotente, mantém a porta no `reapply`, recusa porta ocupada e zip inválido, desliga o próprio site se o `nginx -t` falhar, e o `revert` remove tudo e libera a porta. **Ainda não rodou na impressora**, e não se sabe se o painel MMU do Fluidd funciona com o fork BunnyBox (Happy Hare 3.42): é isso que este módulo serve para testar.

## Por que

O Fluidd que vem na Q2 1.1.1 é a **v1.30.5**, modificada pela QIDI. O painel do Happy Hare só entrou no Fluidd oficial na **v1.34.0** (abril de 2025, "Happy Hare integration", [CHANGELOG do Fluidd](https://github.com/fluidd-core/fluidd/blob/develop/CHANGELOG.md)), e o próprio AIO do superuser avisa que a interface da QIDI e o Fluidd dela não detectam a box quando o BunnyBox a controla. A [documentação do Fluidd](https://docs.fluidd.xyz/features/third-party-integrations/) diz que o card MMU aparece sozinho quando ele encontra o objeto `mmu` no Klipper.

Este módulo instala o **Fluidd oficial** (versão fixada: **v1.38.1**, de 17/11/2026) **ao lado** do da QIDI, sem trocar nada:

| Interface | Endereço | Servida por |
| --- | --- | --- |
| Fluidd da QIDI (v1.30.5) | `http://<IP_DA_IMPRESSORA>` (porta 80) | lighttpd da QIDI, intocado |
| **Fluidd oficial** | `http://<IP_DA_IMPRESSORA>:81` | nginx, site `ultima-fluidd` |
| Mainsail (se instalado pelo AIO) | `http://<IP_DA_IMPRESSORA>:100` | nginx, site `mainsail` |

## Instalar

Na instalação guiada, aparece no passo 6 (módulos opcionais). Ou, na impressora (`ssh mks@<IP_DA_IMPRESSORA>`):

```bash
~/Ultima-Q2/ultima.sh install fluidd
```

O que acontece (`scripts/install_fluidd.sh`):

1. Baixa o `fluidd.zip` da release fixada no GitHub do Fluidd, confere que é mesmo o Fluidd (`release_info.json`) e extrai em `~/fluidd-upstream` (pelo Python: a 1.1.1 pode vir sem `unzip`).
2. Antes de instalar uma versão nova, salva as configurações do Fluidd do Moonraker em `~/ultima-backups/fluidd-db-<data>.json` (motivo abaixo).
3. Se o nginx não estiver instalado (sem Mainsail), instala pelo apt **sem deixá-lo subir na porta 80** e desliga o site padrão dele. Precisa do passo `base` feito antes (apt do Debian oficial).
4. Cria `/etc/nginx/sites-available/ultima-fluidd` (porta 81, proxy para o Moonraker em `127.0.0.1:7125`), liga o site e roda `nginx -t`. Se o nginx recusar, desliga só o site do Ultima-Q2 e para; os outros sites ficam como estavam.
5. Confere que o Fluidd e o proxy do Moonraker respondem na porta.

Não reinicia o Klipper nem o Moonraker.

**Outra porta:** `ULTIMA_FLUIDD_PORT=8081 ~/Ultima-Q2/ultima.sh install fluidd`. A porta escolhida fica gravada em `~/.ultima-q2/fluidd`, e o `reapply` a mantém. A 80 é recusada (é do Fluidd da QIDI), e uma porta já ocupada por outro serviço também.

**Sem GitHub na impressora:** baixe no PC `https://github.com/fluidd-core/fluidd/releases/download/v1.38.1/fluidd.zip`, copie (`scp fluidd.zip mks@<IP_DA_IMPRESSORA>:~/`) e rode o `install fluidd`: se o download falhar, ele usa o `~/fluidd.zip`. Para forçar um zip: `ULTIMA_FLUIDD_ZIP=/caminho/fluidd.zip`.

**Outra versão:** `ULTIMA_FLUIDD_VERSION=v1.37.7` (uma tag) ou `ULTIMA_FLUIDD_VERSION=latest`, com `bash ~/Ultima-Q2/scripts/install_fluidd.sh --force`.

## Conferir

1. Abra `http://<IP_DA_IMPRESSORA>:81`. A versão servida aparece em `http://<IP_DA_IMPRESSORA>:81/release_info.json` (deve dizer `v1.38.1`).
2. No Dashboard, procure o card **MMU**. Se não aparecer, veja se ele está escondido no ajuste de layout do Dashboard.
3. Teste o que você usaria: gates, cores, Load/Eject, mapa ferramenta→gate.

Se o card não aparecer ou não funcionar, o painel do Fluidd não funciona com este fork e a box continua sendo controlada pela HelixScreen e pelo Mainsail. Remova com `ultima.sh revert fluidd`.

`~/Ultima-Q2/scripts/check.sh` e `ultima.sh status` mostram a versão e a porta instaladas.

## Cuidado: as configurações são compartilhadas

Os dois Fluidd guardam layout, macros, gráficos e câmeras no **mesmo lugar**: o namespace `fluidd` do banco do Moonraker. Uma versão nova pode migrar o layout, e o Fluidd 1.30.5 da porta 80 passa a ler o que a versão nova gravou. Por isso o backup do passo 2. Para restaurar uma chave (exemplo: `layout`), na impressora:

```bash
python3 - ~/ultima-backups/fluidd-db-AAAAMMDD-HHMMSS.json layout <<'EOF'
import json, sys, urllib.request
d = json.load(open(sys.argv[1]))["result"]["value"]
body = json.dumps({"namespace": "fluidd", "key": sys.argv[2], "value": d[sys.argv[2]]}).encode()
r = urllib.request.Request("http://127.0.0.1:7125/server/database/item", body, {"Content-Type": "application/json"})
print(urllib.request.urlopen(r).read().decode()[:200])
EOF
```

As chaves existentes aparecem em `python3 -c 'import json,sys; print(list(json.load(open(sys.argv[1]))["result"]["value"]))' <arquivo>`.

## OrcaSlicer

Para que a aba Device do OrcaSlicer mostre este Fluidd, coloque `http://IP:81` no campo **Device UI URL** da janela Physical Printer (o host continua o IP sem porta): ver [3.1](../3-orcaslicer/01-orcaslicer.md#aba-device-com-o-fluidd-oficial-porta-81).

## Câmera

O site não faz proxy da câmera. Use as URLs absolutas do stream da QIDI, como no Mainsail ([2.3](03-aio-superuser.md)): `http://<IP_DA_IMPRESSORA>/webcam/?action=stream` e `.../webcam/?action=snapshot`.

## Atualizar e remover

- **Atualizar:** quando o Ultima-Q2 fixar uma versão nova, `ultima.sh update` (ou `reapply`) baixa e troca. Rodar de novo com a mesma versão não baixa nada. O Fluidd **não** é registrado no `update_manager` do Moonraker de propósito: assim nem ele nem o Happy Hare aparecem para atualizar pela interface.
- **Remover:** `ultima.sh revert fluidd` apaga o site do nginx e `~/fluidd-upstream`. O nginx continua (o Mainsail usa o mesmo), e as configurações do namespace `fluidd` também (são as do Fluidd da porta 80).

Próximo: [2.13 Assistente de nivelamento](13-nivelar.md) (opcional) ou [parte 3, OrcaSlicer](../3-orcaslicer/01-orcaslicer.md).
