# 2.6 Spoolman (opcional)

> **Opcional.** Sem Spoolman, rode `ultima.sh spoolman off` (menu 6 → 2): o instalador registra a escolha, para de acusar a falta dele e deixa o módulo RFID (que depende dele) fora do `install all`. Se já houver configuração de Spoolman, ele pergunta se deve removê-la (`[spoolman]` do `moonraker.conf` e `spoolman_support: off`, com backup). Para voltar: `ultima.sh spoolman http://<IP>:7912`.

Modo **`push`**: o mapa de gates vive na impressora; o Happy Hare avisa o Spoolman qual spool está em cada gate e qual está ativo (consumo descontado do spool certo).

O Spoolman serve para quantidade, cor, material e organização. Parâmetros técnicos (temperatura incluída) vêm só do OrcaSlicer; com o [patch F](08-temperatura-orca.md), o Happy Hare nunca usa a temperatura cadastrada no Spoolman.

Quando o spool acabar: no Spoolman, zere o peso restante (se ele ainda mostrar sobra) e **arquive** o spool. São coisas diferentes: zerar muda o peso; arquivar tira o spool das listas sem apagar o histórico.

## Servidor (docker)

Spoolman 0.27.0 em `/opt/stacks/spoolman` no servidor. Para que o Fluidd/Mainsail consiga se comunicar com ele, libere o CORS no `docker-compose.yml` (ajuste os IPs) e recrie o container:

```yaml
    environment:
      - SPOOLMAN_CORS_ORIGIN=http://<IP_DO_SPOOLMAN>:8092,http://<IP_DA_IMPRESSORA>,http://<IP_DA_IMPRESSORA>:100
```

## Impressora

Final de `~/printer_data/config/moonraker.conf`:

```ini
[spoolman]
server: http://<IP_DO_SPOOLMAN>:7912
sync_rate: 5
```

Em `~/printer_data/config/mmu/base/mmu_parameters.cfg`:

```ini
spoolman_support: push
```

Reinicie o Moonraker e depois rode `FIRMWARE_RESTART`. Confira `http://<ip>/server/spoolman/status` → `spoolman_connected: true`.

## Atribuir spools aos gates

Use o console (o botão Save do Fluidd falhou para um gate). Os IDs abaixo são os do autor; use os do seu Spoolman:

```
MMU_GATE_MAP GATE=0 SPOOLID=4
MMU_GATE_MAP GATE=1 SPOOLID=12
MMU_GATE_MAP GATE=2 SPOOLID=10
MMU_GATE_MAP GATE=3 SPOOLID=17
```

Com o [patch B](04-patches-obrigatorios.md), o `lane_data` (o que o Orca lê) fica correto sozinho. Para conferir: `http://<ip>/server/database/item?namespace=lane_data` — cada `laneN` precisa ter `material` e `color`.

Com o [RFID](11-rfid.md), essa atribuição passa a ser automática.

Próximo: [../3-orcaslicer/01-orcaslicer.md](../3-orcaslicer/01-orcaslicer.md).
