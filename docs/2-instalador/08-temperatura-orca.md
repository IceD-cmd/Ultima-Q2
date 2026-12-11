# 2.8 Temperatura só do OrcaSlicer (patch F, opcional)

> **Estado:** escrito em 28/11/2026 e testado fora da impressora (patch aplicado, reaplicado e revertido numa cópia do `mmu.py` real, byte a byte; funções novas testadas isoladas). **Instalado na impressora em 28/11/2026** (Klipper subiu sem erro); falta confirmar a gravação das temperaturas no primeiro print. Atualize esta nota depois disso.

## Regra

Todo parâmetro técnico (temperatura incluída) vem do fatiador. O Spoolman serve para quantidade, cor e organização. Ele continua guardando e mostrando a temperatura do filamento, mas o Happy Hare nunca a usa para aquecer.

## O que o patch muda

Durante o print, nada: o Happy Hare já usa a temperatura atual do bico, definida pelo Orca.

O patch só age quando o Happy Hare aquece o bico por conta própria. Na prática: load, unload ou eject pela tela com o bico frio, ou o carregamento inicial antes de o fatiador definir a temperatura. Antes ele usava `max(temperatura do Spoolman, default_extruder_temp)` para o gate. Agora usa, nesta ordem:

1. a temperatura que o Orca mandou para a ferramenta desse gate no último print que o usou (`MMU_SLICER_TOOL_MAP TOOL=n TEMP=...`, no start G-code), guardada em `saved_variables.cfg` como `mmu_ultima_orca_gate_temp`, que sobrevive ao fim do print e a reinicializações;
2. se o gate ainda não foi usado num print desde a instalação: `default_extruder_temp` do `mmu_parameters.cfg`, que o instalador muda de 200 para **215 °C**.

A lista é por gate (0–3) e atualizada no começo de cada print, para os gates que o print usa. Trocar o material de um gate sem imprimir com ele deixa o valor antigo até o próximo print que use aquele gate.

## Instalação

```bash
cd ~/Ultima-Q2
./scripts/install_orcatemp.sh
sudo systemctl restart klipper
```

O script aplica 3 trechos em `~/Happy-Hare/extras/mmu/mmu.py` (para se algum trecho não aparecer exatamente uma vez, e só aplica sobre o Happy Hare 3.4.2) e muda `default_extruder_temp` para 215 no `mmu_parameters.cfg`. Backups: `mmu.py.pre_orcatemp.bak` e `mmu_parameters.cfg.pre_orcatemp.bak`. Rodar de novo não duplica nada. Não rode durante uma impressão.

Como é código Python, precisa de `sudo systemctl restart klipper`; `FIRMWARE_RESTART` não basta.

Confira com `./scripts/check.sh`: a linha `F` deve sair `[ok]`. Depois do primeiro print, `grep mmu_ultima_orca_gate_temp ~/printer_data/config/saved_variables.cfg` mostra as temperaturas guardadas, por gate.

## Ordem com os patches D e G

Os patches D, F e G mexem no mesmo `mmu.py`, mas cada um remove só o código que escreveu: o revert de qualquer um deixa os outros instalados, em qualquer ordem (conferido em 01/12/2026 no `mmu.py` da Q2 do autor: remover e reaplicar cada um devolve o arquivo idêntico). Reaplique este patch depois de qualquer atualização do Happy Hare.

## Desfazer

```bash
cd ~/Ultima-Q2
./scripts/install_orcatemp.sh --revert
sudo systemctl restart klipper
```

Isso restaura o `mmu.py` e o `mmu_parameters.cfg` a partir dos backups. A variável `mmu_ultima_orca_gate_temp` fica em `saved_variables.cfg`, sem efeito.
