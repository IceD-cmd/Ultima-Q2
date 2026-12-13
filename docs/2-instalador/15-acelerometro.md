# 2.15 Acelerômetro do cabeçote: corrigir a taxa do LIS2DW (experimental)

> **Estado:** escrito em 13/12/2026. **EXPERIMENTAL.** Este passo **regrava o firmware do cabeçote (THR)**. O fluxo para a 1.1.1 foi testado pelo autor da correção em **uma** impressora (386 Hz → 1602 Hz). O `ultima.sh acelerometro` foi testado só fora da impressora, com o flasher e o Moonraker simulados (caminho feliz, reversão, falha com recuperação, falha sem recuperação, imagem desconhecida). **Ainda não rodou numa impressora com o Ultima-Q2.**

## O problema

O acelerômetro do cabeçote da Q2 (LIS2DW) é configurado para 1600 Hz, mas entrega uns **390 Hz**. O erro está no firmware do cabeçote: é um bug do Klipper (teste invertido de "FIFO vazia") já corrigido no próprio Klipper, no [commit 6269dda](https://github.com/Klipper3d/klipper/commit/6269dda56bb7c08263153b18715d08e2d964bcab). O firmware que a QIDI grava no cabeçote é anterior a essa correção.

**Isso vale para quem fez o downgrade da [parte 1](../1-downgrade/01-por-que-1.1.1.md):** o `QD_Q2_THR` do pacote 1.1.1 é a imagem `KLP_MCU_THR_V2_1.0.5`, a que tem o bug. Com 390 Hz, o `SHAPER_CALIBRATE` mede com menos amostras do que deveria, e o próprio autor da correção diz que o resultado do input shaper "não é confiável". Não há medição publicada de quanto ele erra na Q2.

Não existe correção pelo lado do Klipper (host): só regravando o firmware do cabeçote.

## De onde vem a correção

De [rayaanatif/qidi-q2-accelerometer-fix](https://github.com/rayaanatif/qidi-q2-accelerometer-fix), copiado sem modificação no commit `0e64967` para [`third_party/qidi-q2-accelerometer-fix/`](../../third_party/qidi-q2-accelerometer-fix/) (GPL-3.0). São duas ferramentas:

- `tools/lis2dw_patch.py`: gera a imagem corrigida **a partir da imagem lida do seu próprio cabeçote** (troca 2 instruções, nos offsets `0x4394` e `0x4398`). Nenhum firmware da QIDI vem no repositório.
- `flasher-v111/`: o gravador, adaptado do [Qidi-Max-4-Optimized](https://github.com/thelegendtubaguy/Qidi-Max-4-Optimized). Ele só aceita estas imagens e este bootloader:

| | SHA-256 |
| --- | --- |
| imagem original (34.780 bytes) | `e114de22c629167381b68eb6e477b2a8dc93ee98fb2fbdb3c828f95a224c8f8b` |
| imagem corrigida | `3927036f418976aa34c61f09ad426364e23df1b04687678424df7c6593eccfae` |
| bootloader (nunca é gravado) | `31f8344db7b091df5429960bc9cd06065e2188c3b8092e43fb65eb3f2833723c` |

O [`acelerometro/acelerometro.sh`](../../acelerometro/acelerometro.sh) só encadeia os passos do [GUIDE_V111.md](https://github.com/rayaanatif/qidi-q2-accelerometer-fix/blob/main/docs/GUIDE_V111.md) daquele projeto, conferindo cada hash e parando no primeiro resultado diferente. Ele **não** é um módulo: o `install all`, o `setup`, o `reapply` e o `update` nunca mexem no cabeçote.

## Riscos (leia antes)

- **Falta de energia ou travamento durante a gravação** pode deixar o cabeçote sem firmware até ser recuperado. O bootloader não é tocado, então a recuperação deve ser possível, mas não é garantida. A recuperação com o cabeçote sem resposta **nunca foi testada**.
- **Só uma imagem exata é suportada.** Se o hash lido do seu cabeçote for outro, o script para e nada deste guia se aplica.
- **Refazer o downgrade ou atualizar o firmware pela QIDI regrava o cabeçote** e desfaz a correção. Meça de novo depois de qualquer um dos dois.
- Pode afetar o suporte da QIDI ao cabeçote. Voltar a imagem original está abaixo.
- Nem o Ultima-Q2 nem o autor da correção têm ligação com a QIDI ou com o Klipper.

## Passo a passo (SSH na impressora, usuário `mks`)

Impressora parada, aquecedores desligados (o script confere os dois), você perto dela, energia estável.

**1. Medir.** Diz se o seu cabeçote tem o bug. Não muda nada.

```bash
~/Ultima-Q2/ultima.sh acelerometro medir
```

`~390 Hz -> BAD` = bug presente. `~1600 Hz -> OK` = não precisa fazer nada.

**2. Backup (só leitura).** Para o Klipper, lê o cabeçote e volta o Klipper. A tela mostra erro do Klipper enquanto isso: é normal.

```bash
~/Ultima-Q2/ultima.sh acelerometro backup
```

Guarda a imagem original em `~/ultima-backups/thr/original` **só se** os hashes baterem com a tabela acima. Copie essa pasta para o computador (no PC):

```bash
scp -r mks@<IP_DA_IMPRESSORA>:/home/mks/ultima-backups/thr/original ./q2-thr-original
```

**3. Aplicar.** O único passo que grava.

```bash
~/Ultima-Q2/ultima.sh acelerometro aplicar
```

O script gera a imagem corrigida a partir do seu backup e confere o hash, lê o cabeçote de novo (precisa estar com a original), mostra os avisos e pede que você **digite `GRAVAR`** (o `--yes` não vale aqui). Depois:

1. testa o bootloader (reinicia o cabeçote, não apaga nada) e confere que nada mudou;
2. grava, com recuperação automática para a original se a troca falhar;
3. relê o cabeçote e confere o hash da corrigida e o bootloader;
4. volta o Klipper e mede de novo.

**Não feche a sessão SSH nem desligue a impressora até o fim.**

**4. Refazer o input shaper.** Os valores salvos foram medidos com o bug: `G28`, `SHAPER_CALIBRATE`, `SAVE_CONFIG` ([2.5](05-calibracao.md)).

`ultima.sh acelerometro status` mostra a versão do cabeçote no `klippy.log`, se há backup e a última medição (ficam em `~/.ultima-q2/acelerometro*`).

## Voltar a imagem original

```bash
~/Ultima-Q2/ultima.sh acelerometro reverter
```

Mesmo fluxo do `aplicar`, gravando `~/ultima-backups/thr/original/application.bin`. Depois, refaça o input shaper.

## Se der errado

| O script diz | O que aconteceu | O que fazer |
| --- | --- | --- |
| erro **antes** de "2/4 Gravação" | nada foi gravado; o Klipper volta sozinho | leia a mensagem; se for hash diferente, pare |
| "a gravação falhou e a ferramenta regravou a imagem original (código 4)" | a troca falhou e a original foi regravada; o Klipper volta | meça (`medir`); não repita sem entender o motivo |
| "**O Klipper ficou PARADO de propósito**" | falha na gravação ou na conferência, sem recuperação confirmada | **não reinicie, não desligue e não repita**. Guarde a saída e a pasta `~/ultima-backups/thr` e peça ajuda abrindo uma issue no [repositório da correção](https://github.com/rayaanatif/qidi-q2-accelerometer-fix/issues) |

Se o cabeçote não responder mais, o autor da correção descreve gravar a original sem `--reset`, logo depois de ligar a impressora, dentro da janela de inicialização do bootloader. **Isso não foi testado** por ninguém até agora: ver a seção "Undo" do [GUIDE_V111.md](https://github.com/rayaanatif/qidi-q2-accelerometer-fix/blob/main/docs/GUIDE_V111.md#undo).

Próximo: [parte 3, OrcaSlicer](../3-orcaslicer/01-orcaslicer.md).
