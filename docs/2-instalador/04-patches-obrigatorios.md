# 2.4 Patches obrigatórios

Três correções de código, validadas em 21–22/11/2026. **Qualquer atualização** do firmware da QIDI, do BunnyBox ou do AIO desfaz os patches; reaplique com `scripts/apply_patches.sh`.

| Patch | Arquivo | Sintoma sem ele |
| --- | --- | --- |
| A — `MMU_SENSORS` | `~/Happy-Hare/extras/mmu/mmu_sensor_manager.py` | `MMU_SENSORS` derruba o Klipper |
| B — `lane_data` | `~/Happy-Hare/extras/mmu/mmu.py` | ao atribuir um spool, o Orca vê o gate como `UNKNOWN`/sem cor |
| C — `virtual_sdcard` | `~/klipper/klippy/extras/virtual_sdcard.py` | Orca envia o arquivo mas falha ao imprimir (`Unable to open file`, erro 0) |

## Forma rápida

```bash
cd ~/Ultima-Q2
./scripts/apply_patches.sh
sudo systemctl restart klipper
```

O script é idempotente (pula o que já está aplicado), faz backup com data e para se não encontrar exatamente o trecho esperado.

> `FIRMWARE_RESTART` **não** recarrega código Python. Depois de aplicar um patch, use sempre `sudo systemctl restart klipper`.

---

## Patch A — `MMU_SENSORS`

A linha 261 chama `self._get_all_sensors`, que não existe; o método é `get_all_sensors`.

```bash
sed -i 's/self\._get_all_sensors(inactive=True)/self.get_all_sensors(inactive=True)/' \
  ~/Happy-Hare/extras/mmu/mmu_sensor_manager.py
```

Esperado: `261:        for name, state in self.get_all_sensors(inactive=True).items():`

## Patch B — `lane_data` (sincronização com o OrcaSlicer)

**Causa.** Ao atribuir um spool (`MMU_GATE_MAP GATE=n SPOOLID=x`), o Happy Hare grava o `lane_data` do Moonraker (o que o Orca lê) **antes** de os dados do Spoolman chegarem. Quando chegam, `_persist_gate_map()` chama `_moonraker_push_lane_data([])`, e uma lista vazia não grava nada. O gate fica `material: UNKNOWN`, `color: ""` para sempre.

**Correção.** Uma lista vazia passa a regravar todos os gates:

```bash
sed -i 's/self\._moonraker_push_lane_data(gate_ids)$/self._moonraker_push_lane_data(gate_ids or None)/' \
  ~/Happy-Hare/extras/mmu/mmu.py
```

(Precisa existir exatamente **uma** ocorrência de `_moonraker_push_lane_data(gate_ids)` no fim de linha — linha 8235 no fork testado.)

O Happy Hare upstream (moggieuk) já reescreveu esse trecho; o fork BunnyBox (base 3.4.2) ainda tem o bug.

## Patch C — `virtual_sdcard` (enviar e imprimir pelo Orca)

**Causa.** O `virtual_sdcard.py` da QIDI abre arquivos **somente** em `/home/mks/printer_data/.temp/<nome>` — a cópia que o `/printer/print/start` do Moonraker da QIDI cria. O agente Moonraker do Orca manda `SDCARD_PRINT_FILE` direto; o arquivo só existe em `gcodes/`, e o Klipper responde `Unable to open file`. (O agente **Qidi** do Orca usa `print/start`, mas a sincronização dele lê a QIDI Box original e ignora a BunnyBox.)

**Correção.** Se o arquivo existir em `gcodes/` e não houver cópia em `.temp/` (ou a de `gcodes/` for **mais nova**, para não imprimir uma versão antiga com o mesmo nome), o arquivo é aberto de `gcodes/`. Arquivos `.3mf` mantêm o comportamento da QIDI.

Trecho resultante em `_load_file()`:

```python
            temp_fname = os.path.join("/home/mks/printer_data/.temp/", fname)
            fname = temp_fname
            if ext != '.3mf':
                direct = os.path.join(self.sdcard_dirname, filename)
                if os.path.isfile(direct) and (not os.path.isfile(temp_fname) or os.path.getmtime(direct) > os.path.getmtime(temp_fname)):
                    fname = direct
```

Validação feita: `SDCARD_PRINT_FILE` com nome com espaço → imprime; `/printer/print/start` → continua funcionando; reenvio de uma versão nova com o mesmo nome → imprime a nova.

## Patch D — opcional

O patch D (`runout_use_remaining`: imprimir a sobra do tubo quando o spool acaba) não é obrigatório e tem script próprio: [09-fim-de-spool.md](09-fim-de-spool.md). Ele também se perde em qualquer atualização do Happy Hare.

## Desfazer

Cada patch deixa um `.bak` (manual) ou `.<data>.bak` (script) ao lado do arquivo. Copie-o de volta e rode `sudo systemctl restart klipper`.

Próximo: [05-calibracao.md](05-calibracao.md).
