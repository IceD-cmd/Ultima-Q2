# 2.5 Calibração

Tudo é feito pelo console do Fluidd/Mainsail. Os valores são os do autor, como referência: um resultado muito diferente indica problema mecânico.

## BunnyBox (Happy Hare)

1. **Sensores**, com a config original (gate `^!mmu:PB1` em `mmu_hardware.cfg`): rode `MMU_SENSORS` (precisa do [patch A](04-patches-obrigatorios.md)) e carregue um filamento no slot 1. O sensor de gate deve disparar. **Não troque pinos sem confirmar**: um sensor "travado" depois de uma instalação ruim foi resolvido com reinstalação limpa, não com outro pino.
2. **Engrenagem (gear)**: calibrar no gate 0 e salvar para todos. Resultado: `rotation_distance` **13.6** (100 mm pedidos, 100 mm medidos, com o filamento passando pelo hub da box).
3. **Bowden**: resultado **752.7 mm**.
4. `MMU_PRELOAD` em cada gate (0–3).

LED da box: branco piscando = slot vazio; vermelho piscando após inserir = filamento detectado.

## Impressora

| Calibração | Comando | Resultado de referência |
| --- | --- | --- |
| Input shaper | `G28` → `SHAPER_CALIBRATE` → `SAVE_CONFIG` | X `3hump_ei` 95.4 Hz; Y `mzv` 44.6 Hz (medido com o acelerômetro a ~390 Hz, ver abaixo) |
| Z tilt | `Z_TILT_ADJUST` | desvio final 0.048 (< 0.05) |
| Malha | `BED_MESH_CALIBRATE` → `SAVE_CONFIG` | 6×6, amplitude 0.70 mm |
| PID mesa | `PID_CALIBRATE HEATER=heater_bed TARGET=<temp>` → `SAVE_CONFIG` | kp 68.594 / ki 0.709 / kd 1659.109 |
| PID bico | `PID_CALIBRATE HEATER=extruder TARGET=200` → `SAVE_CONFIG` | kp 37.826 / ki 5.482 / kd 65.250 |

**Input shaper e o acelerômetro:** no firmware 1.1.1, o acelerômetro do cabeçote entrega ~390 Hz em vez de 1600 Hz (bug do firmware do cabeçote). Os valores de referência acima foram medidos assim e servem só como ordem de grandeza. Para medir a sua: `ultima.sh acelerometro medir`. A correção, experimental e que regrava o cabeçote, está em [2.15](15-acelerometro.md). Se aplicar, refaça o input shaper.

Próximo: [06-spoolman.md](06-spoolman.md).
