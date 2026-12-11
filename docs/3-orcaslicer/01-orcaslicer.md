# 3.1 OrcaSlicer 2.5.2

| Agente | Sincroniza os gates da BunnyBox | Envia e imprime |
| --- | --- | --- |
| **Moonraker** | sim | sim, com o [patch C](../2-instalador/04-patches-obrigatorios.md) |
| Qidi | não (lê a QIDI Box original) | sim |

Use o agente **Moonraker**.

## Preset

Importe [`orca/HH Q2 - 0.4mm nozzle (Henrique).json`](../../orca/). Ele parte do "HH Q2 - 0.4mm nozzle" do superuser, com:

- `change_filament_gcode` = `T[next_extruder]`
- `manual_filament_change` = `0`
- `print_host` = IP da impressora, sem porta (troque pelo seu). Para que a aba Device mostre o [Fluidd oficial](../2-instalador/12-fluidd.md), use o campo Device UI URL (ver abaixo)
- `support_multi_bed_types` = `1` (sem isso, o seletor de tipo de placa some)
- `nozzle_type` = `hardened_steel`
- `printer_agent` = `moonraker`
- start/end G-code do superuser (`MMU_START_SETUP` … `PRINT_START` … `MMU_START_LOAD_INITIAL_TOOL`, `PRINT_END`, `_MMU_UPDATE_HEIGHT` por camada)
- `change_extrusion_role_gcode` = `_ULTIMA_ROLE ROLE={extrusion_role}`: avisa o tipo de extrusão para o [patch G](../2-instalador/10-ejetar-gate-livre.md) ejetar gates livres só no infill esparso. Sem o patch G, o Klipper ignora a linha.

Pendente: a retração e o wipe estão em 0 (padrão da QIDI: 0.8 / 1 / 1). Ajuste se houver fios.

Temperaturas: são as do perfil de filamento do Orca. O Orca as envia no início do print (`MMU_SLICER_TOOL_MAP ... TEMP=`) e o [patch F](../2-instalador/08-temperatura-orca.md) as guarda por gate para quando o Happy Hare precisar aquecer sozinho.

Malha adaptativa (KAMP, [patch E](../2-instalador/07-print-start.md)): depende dos objetos rotulados no G-code (`EXCLUDE_OBJECT_DEFINE`). Com o preset acima, funcionou (malha 3×3 numa peça pequena em 28/11/2026). Se o console mostrar "No objects detected", ative Process → Others → **Label objects** e **Exclude objects**.

Opcional, para um print sem sondar a mesa: ponha `ULTIMA_PRINT_OPTS MESH=saved ONCE=1` antes do `PRINT_START` no start G-code (ou rode no console antes de enviar).

## Conectar e sincronizar

1. Printer settings → **Basic information → Advanced → Printer Agent = Moonraker** → salvar. (O perfil da QIDI herda `qidi`; se ficar assim, a sincronização não traz os gates.)
2. Aba **Device** → "No printer" → conectar por IP, **Access Code em branco**. Deve mostrar "Qidi Q2" com temperaturas.
3. Aba **Prepare** → no cabeçalho "Filament", ícone **"Synchronize filament list from AMS"**. Só funciona com a impressora conectada na aba Device. Traz A1–A4 = gates 0–3.
4. Print plate → conferir o mapeamento filamento → slot → enviar.

## Aba Device com o Fluidd oficial (porta 81)

A aba Device mostra uma página web. Por padrão, é a do host da impressora: sem porta, o Fluidd da QIDI (v1.30.5, sem o painel da box). Para ver o Fluidd oficial com o painel do Happy Hare ([2.12](../2-instalador/12-fluidd.md)):

1. Aba **Prepare** → no painel da impressora, clique no ícone de **rede/Wi-Fi** ao lado do nome da impressora → abre a janela **Physical Printer**.
2. **Hostname, IP or URL**: deixe o IP sem porta (`192.168.0.134`). É por ele que o Orca envia arquivos e sincroniza os gates.
3. **Device UI URL** (campo opcional): coloque **`http://192.168.0.134:81`** (o seu IP, com `:81` ou a porta do `ULTIMA_FLUIDD_PORT`).
4. **Test** → **OK**. A aba Device passa a abrir o Fluidd oficial (confira em `http://IP:81/release_info.json`).

Assim, só a página da aba Device usa a porta 81; envio e sincronização continuam direto no host, sem depender do nginx do módulo `fluidd`.

Se a sua versão do Orca não tiver o campo Device UI URL, a alternativa é colocar `192.168.0.134:81` no próprio Hostname: o site da porta 81 repassa para o Moonraker a API que o Orca usa (`/server`, `/printer`, `/api`, `/access`, `/machine`, `/websocket`, upload até 1 GB). Nesse caso, o Orca inteiro passa a depender do nginx: se você remover o módulo (`ultima.sh revert fluidd`), volte o host para o IP sem porta.

## Antes de formatar o PC

File → Export → Export Preset Bundle.
