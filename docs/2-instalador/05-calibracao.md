# 2.5 Calibração (pelo Fluidd)

Tudo aqui é feito no **console do Fluidd**: `http://<IP_DA_IMPRESSORA>`, ou `:81` se o Fluidd oficial ([2.12](12-fluidd.md)) estiver instalado (ele mostra também o card MMU do Happy Hare). Digite um comando por vez, **sem o `$`** na frente: com ele, o Klipper responde `Malformed command`.

Os valores de referência são os do autor. Um resultado muito diferente indica problema mecânico.

Ordem:

| # | O quê | Onde fica salvo |
| --- | --- | --- |
| 1 | Sensores da box | — |
| 2 | Engrenagem (gear) | `saved_variables.cfg` |
| 3 | Bowden | `saved_variables.cfg` |
| 4 | Preload dos gates | — |
| 5 | Acelerômetro (só se for aplicar a correção) | firmware do cabeçote |
| 6 | Input shaper | `printer.cfg` (`SAVE_CONFIG`) |
| 7 | Z tilt | — (roda no print start) |
| 8 | Malha | `printer.cfg` (`SAVE_CONFIG`) |
| 9 | PID da mesa e do bico | `printer.cfg` (`SAVE_CONFIG`) |
| 10 | Z-offset | `printer.cfg` (`SAVE_CONFIG`) |

Antes de começar: patches A, B, C instalados **e o Klipper reiniciado como serviço** (`sudo systemctl restart klipper`). Um `FIRMWARE_RESTART` não recarrega o código Python dos patches: sem o reinício do serviço, o `MMU_SENSORS` ainda derruba o Klipper.

> **Klipper em erro "Can not update MCU 'mcu' config as it is shutdown"** (depois de um crash): `sudo systemctl restart klipper` não basta, clique em **FIRMWARE RESTART** no Fluidd.

---

## Parte A — Box (Happy Hare / BunnyBox)

No Happy Hare, **gate 0 = slot 1** da box (1A no Fluidd), gate 1 = slot 2, e assim por diante.

### 1. Sensores

```
MMU_SENSORS
```

Sem filamento: `mmu_pre_gate_0..3`, `mmu_gate` e `extruder` em `Open`. O `filament_tension` (sensor do buffer, só tensão) pode aparecer `TRIGGERED` sem filamento; com filamento carregado ele muda de estado.

Coloque um filamento num slot e rode `MMU_SENSORS` de novo: o `mmu_pre_gate_<n>` do slot tem que ir para `TRIGGERED`. **Não troque pinos sem confirmar**: um sensor "travado" depois de uma instalação ruim foi resolvido com reinstalação limpa, não com outro pino.

### 2. Engrenagem (`rotation_distance`)

O `mmu_hardware.cfg` do BunnyBox tem `variable_rotation_distances: 0`: uma calibração no gate 0 vale para os 4 gates.

**Medindo** (filamento no slot 1):

```
MMU_SELECT GATE=0
MMU_TEST_MOVE MOVE=50
```

Corte o filamento rente à saída da box e:

```
MMU_TEST_MOVE MOVE=100
```

Meça o que saiu e:

```
MMU_CALIBRATE_GEAR MEASURED=<mm medidos>
```

(`MMU_CALIBRATE_GEAR` sem `MEASURED=` dá erro.) Resultado de referência: **13.6**, que já é o valor padrão do `[stepper_mmu_gear]`. Ele responde `has been saved for all gates`.

**Sem medir de novo** (reinstalação, mesma mecânica, e a medição anterior deu 100 mm em 100 mm): `MMU_SELECT GATE=0` e `MMU_CALIBRATE_GEAR MEASURED=100`. Só registra o 13.6 como calibrado.

Onde fica: a Q2 tem dois `[save_variables]` (o do `mmu_macro_vars.cfg` e o do `printer.cfg`); vale o do `printer.cfg`. Por isso a calibração vai para `~/printer_data/config/saved_variables.cfg`, não para o `mmu/mmu_vars.cfg`:

```bash
grep mmu_gear ~/printer_data/config/saved_variables.cfg
```

### 3. Bowden

Não tem comando próprio: com `autocal_bowden_length: 1`, o Happy Hare calibra no **primeiro carregamento completo**. O `mmu_hardware.cfg` tem `variable_bowden_lengths: 0`: vale para todos os gates.

Filamento num slot (ex.: slot 1):

```
MMU_PRELOAD GATE=0
MMU_TEST_MOVE MOVE=30
```

Confira **visualmente** que o filamento avançou ~30 mm: a box não tem encoder, então o `Moved 30.0mm` do console só repete o que foi pedido. Depois:

```
T0
```

Ele aquece o bico, leva o filamento até o sensor do cabeçote e responde `Calibrated bowden length XXX mm has been saved for all gates`. Referência: **752.7 mm** (uma reinstalação deu 769.1 mm; alguns mm de diferença não importam, porque a carga termina procurando o sensor do cabeçote e o `autotune_bowden_length: 1` ajusta depois).

Teste o caminho de volta:

```
MMU_UNLOAD
```

Tem que terminar em `Unload of ... successful`.

#### Se der `Failed to reach extruder 'extruder' endstop after moving 2500.0mm`

A engrenagem andou o máximo da calibração (`bowden_homing_max: 2500`) sem o filamento chegar ao sensor do cabeçote. **Não repita o `T0`.** Quase sempre é o filamento patinando na engrenagem (caso real: filamento ruim, o `MMU_UNLOAD` seguinte também falhou com `did not home to sensor 'mmu_gate' after moving 1500mm`):

1. `MMU_MOTORS_OFF`, solte o bowden no cabeçote e tire o filamento à mão (primeiro pelo lado da box). Procure embolo no buffer e no hub.
2. Limpe resíduo de filamento da engrenagem do gate.
3. `FIRMWARE_RESTART` (ou `MMU_RECOVER`) para o Happy Hare reler os sensores: o gate deve voltar `UNLOADED`.
4. Tente com outro filamento, mais consistente, e refaça o passo 3.

Para separar "não chegou" de "chegou e o endstop não parou": com o filamento parado no sensor do cabeçote, `MMU_TEST_MOVE MOVE=-100` e `MMU_TEST_HOMING_MOVE MOVE=200 ENDSTOP=extruder`: tem que parar por volta de 100 mm.

### 4. Preload dos gates

Um filamento em cada slot:

```
MMU_PRELOAD GATE=0
MMU_PRELOAD GATE=1
MMU_PRELOAD GATE=2
MMU_PRELOAD GATE=3
```

Para ver quanto cada preload andou até o sensor do gate:

```bash
grep "homed after" ~/printer_data/logs/mmu.log | tail -4
```

Com o filamento já preso na engrenagem, ~60–90 mm. Na primeira inserção o número pode passar de 1000 mm porque a engrenagem gira enquanto você empurra o filamento até ela; se um preload com o filamento já preso der isso, a engrenagem está patinando (ver [4.2](../4-uso/02-problemas.md)).

Teste uma troca completa: `T1` e depois `T0`.

LED da box: branco piscando = slot vazio; vermelho piscando após inserir = filamento detectado.

Pronto: `MMU_STATUS` não pode mais mostrar `Calibration steps are not complete`.

---

## Parte B — Impressora

Impressora parada, sem impressão. Cada `SAVE_CONFIG` reinicia o Klipper: espere voltar `ready` antes do próximo passo.

Antes, veja o que já está salvo (o `ultima.sh aio` restaura o seu bloco `SAVE_CONFIG` por cima do modelo do AIO):

```bash
tail -40 ~/printer_data/config/printer.cfg
```

### 5. Acelerômetro (antes do input shaper)

No firmware 1.1.1, o acelerômetro do cabeçote entrega ~390 Hz em vez de 1600 Hz. Meça no **SSH**:

```bash
~/Ultima-Q2/ultima.sh acelerometro medir
```

Se der `BAD`, e você decidir aplicar a correção experimental ([2.15](15-acelerometro.md)), faça isso **agora**, antes do shaper: senão, calibra o shaper duas vezes.

### 6. Input shaper

```
G28
SHAPER_CALIBRATE
SAVE_CONFIG
```

Referência (medida com o acelerômetro a ~390 Hz, só como ordem de grandeza): X `3hump_ei` 95.4 Hz; Y `mzv` 44.6 Hz.

### 7. Z tilt

```
G28
Z_TILT_ADJUST
```

Desvio final de referência: 0.048 (< 0.05). Se o console mostrar `Retrying homing ... No trigger on z after full movement` em todo `G28`, resolva o homing do Z antes da malha.

### 8. Malha

Com a mesa na temperatura de uso há ~10 min:

```
BED_MESH_CALIBRATE
SAVE_CONFIG
```

Referência: 6×6, amplitude 0.70 mm. Com o patch E, para o print start em modo `saved` ter uma malha `default` atual: `G29 MESH=full` ([2.7](07-print-start.md)).

### 9. PID

```
PID_CALIBRATE HEATER=heater_bed TARGET=<temperatura de uso da mesa>
SAVE_CONFIG
PID_CALIBRATE HEATER=extruder TARGET=200
SAVE_CONFIG
```

Referência: mesa kp 68.594 / ki 0.709 / kd 1659.109; bico kp 37.826 / ki 5.482 / kd 65.250.

### 10. Z-offset

Confira no primeiro print (primeira camada) e ajuste. Uma regravação da eMMC apaga o z-offset salvo.

---

Ao terminar, no **SSH**: `~/Ultima-Q2/ultima.sh setup` → **s** em "A calibração já está feita?".

Próximo: [06-spoolman.md](06-spoolman.md).
