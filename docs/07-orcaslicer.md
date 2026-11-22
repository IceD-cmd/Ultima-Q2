# 7. OrcaSlicer 2.5.2

| Agente | Sincroniza os gates da BunnyBox | Envia e imprime |
| --- | --- | --- |
| **Moonraker** | sim | sim, com o [patch C](04-patches.md) |
| Qidi | não (lê a QIDI Box original) | sim |

Use o agente **Moonraker**.

## Preset

Importe [`orca/HH Q2 - 0.4mm nozzle (Henrique).json`](../orca/). Ele parte do "HH Q2 - 0.4mm nozzle" do superuser, com:

- `change_filament_gcode` = `T[next_extruder]`
- `manual_filament_change` = `0`
- `print_host` = IP da impressora (troque pelo seu)
- `support_multi_bed_types` = `1` (sem isso some o seletor de tipo de placa)
- `nozzle_type` = `hardened_steel`
- `printer_agent` = `moonraker`
- start/end G-code do superuser (`MMU_START_SETUP` … `PRINT_START` … `MMU_START_LOAD_INITIAL_TOOL`, `PRINT_END`, `_MMU_UPDATE_HEIGHT` por camada)

Pendente: retração está 0 / wipe 0 (padrão QIDI: 0.8 / 1 / 1). Ajuste se houver fios.

## Conectar e sincronizar

1. Printer settings → **Basic information → Advanced → Printer Agent = Moonraker** → salvar. (O perfil da QIDI herda `qidi`; se ficar assim, a sincronização não traz os gates.)
2. Aba **Device** → "No printer" → conectar por IP, **Access Code em branco**. Deve mostrar "Qidi Q2" com temperaturas.
3. Aba **Prepare** → no cabeçalho "Filament", ícone **"Synchronize filament list from AMS"**. Só funciona com a impressora conectada na aba Device. Traz A1–A4 = gates 0–3.
4. Print plate → conferir o mapeamento filamento → slot → enviar.

## Antes de formatar o PC

File → Export → Export Preset Bundle.
