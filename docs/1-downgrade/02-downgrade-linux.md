# 1.2 Downgrade para o firmware 1.1.1 (por Linux)

O mod BunnyBox/HelixScreen do superuser (opção 1 do AIO) só funciona no layout **`legacy_mks`**, que é o firmware **1.1.1**. O firmware novo da QIDI (01.01.02+) usa outro layout (usuário `qidi`) e **não aceita** o pacote 1.1.1 por pendrive. O caminho é:

1. regravar a eMMC com a imagem de fábrica (volta para a 1.0.x);
2. atualizar para a 1.1.1 por pendrive (offline).

Os guias oficiais usam Windows (RKDevTool): esse caminho está em [02-downgrade-windows.md](02-downgrade-windows.md). Aqui o flash foi feito em **Linux (Ubuntu, servidor doméstico)** com o `upgrade_tool` da Rockchip, porque o PC Windows não detectava a placa.

> **A eMMC será apagada.** Faça backup antes.

## 0. Antes de começar

- **Bloqueie a internet da impressora no roteador** (bloqueio de acesso à internet / controle parental por dispositivo, **não** o filtro MAC do Wi-Fi). Assim ela não se atualiza sozinha quando subir na 1.0.x. Fixe o IP dela no DHCP.
- **Backup** das configs (no firmware novo, o usuário SSH é `qidi`; no antigo, `mks`):

```bash
scp -r qidi@<ip-da-impressora>:~/printer_data/config ./q2-backup-$(date +%F)
```

Anote o z-offset.

## 1. Arquivos

| Arquivo | Origem |
| --- | --- |
| Imagem de fábrica `KLP_IMG_QD_Q2_V1.0.1_20250505_Release.img` | Página [flash-emmc da wiki QIDI](https://wiki.qidi3d.com/en/Memo/flash-emmc) (pasta do Google Drive com os arquivos do Q2) |
| `Q2_V1.1.1.zip` | [Release Q2_V1.1.1 no GitHub da QIDI](https://github.com/QIDITECH/QIDI_Q2/releases/tag/Q2_V1.1.1) |
| `upgrade_tool` (Linux_Upgrade_Tool V2.1) | Radxa: `https://dl.radxa.com/tools/linux/Linux_Upgrade_Tool_V2.1.zip` |

O `Q2_V1.1.1.zip` contém 3 arquivos: `QD_Q2_MCU`, `QD_Q2_SOC_V1.1.1_20260109_Release`, `QD_Q2_THR`.

> O `QD_Q2_THR` é o firmware do cabeçote. O da 1.1.1 tem o bug que deixa o acelerômetro a ~390 Hz; a correção (experimental) é o [2.15](../2-instalador/15-acelerometro.md). Refazer o downgrade regrava o cabeçote e desfaz essa correção.

**Confira os downloads antes de gravar** (gravar um arquivo corrompido pode deixar a placa sem sistema):

```bash
sha256sum Q2_V1.1.1.zip
# 4c7d0f5b52d1a780f3e02b92bea6c7b751690c2b4da529eafd2ceb662241ecb7  (release oficial, 137.130.401 bytes, conferido em 13/12/2026)
sha256sum KLP_IMG_QD_Q2_V1.0.1_20250505_Release.img
```

A QIDI não publica o sha256 da imagem `.img`. Confira ao menos se o tamanho do arquivo baixado é igual ao que o Google Drive mostra, e baixe de novo se o navegador avisou de algum problema. Se o `upgrade_tool` ou o RKDevTool reclamarem do arquivo, **pare**.

## 2. Preparar o PC Linux

```bash
sudo apt install -y adb usbutils unzip
echo 'SUBSYSTEM=="usb", ATTR{idVendor}=="2207", MODE="0666"' | sudo tee /etc/udev/rules.d/99-rockchip.rules
sudo udevadm control --reload-rules && sudo udevadm trigger

cd ~
wget https://dl.radxa.com/tools/linux/Linux_Upgrade_Tool_V2.1.zip
unzip Linux_Upgrade_Tool_V2.1.zip -d rkupgrade
find rkupgrade -name upgrade_tool     # ex.: ~/rkupgrade/Linux_Upgrade_Tool/upgrade_tool
chmod +x ~/rkupgrade/Linux_Upgrade_Tool/upgrade_tool
```

Copie a imagem `.img` para o PC Linux (ex.: `~/KLP_IMG_QD_Q2_V1.0.1_20250505_Release.img`).

## 3. Pendrive com a 1.1.1

Pendrive **FAT32**, só com a pasta `QD_Update` na raiz contendo os 3 arquivos do `Q2_V1.1.1.zip`:

```bash
lsblk                                   # confira o dispositivo!
sudo mkfs.vfat -F 32 /dev/sdX1          # sdX = seu pendrive
```

## 4. Conectar a placa

1. Desça a mesa até a metade e **desligue** o Q2.
2. Tire os 2 parafusos do painel plástico da parede **esquerda** dentro da câmara. Atrás dele fica a placa AP/SOC, com uma porta **USB-C**.
3. Ligue um cabo USB-A → USB-C **de dados** entre o PC Linux e essa porta.
4. Ligue a impressora.

```bash
lsusb | grep -i 2207          # tem que aparecer um dispositivo 2207 (Rockchip)
adb devices                   # deve listar o Q2
adb reboot loader             # equivale ao botão "Switch" do RKDevTool
sleep 5
cd ~/rkupgrade/Linux_Upgrade_Tool
sudo ./upgrade_tool ld
```

Saída esperada (exemplo do autor): `Vid=0x2207,Pid=0x330d ... Mode=Loader`. **Só continue se aparecer `Mode=Loader`** (ou `Maskrom`).

## 5. Gravar

```bash
sudo ./upgrade_tool uf ~/KLP_IMG_QD_Q2_V1.0.1_20250505_Release.img
```

- Use **somente `ld` e `uf`**. **Nunca** `lf`/`ef` (apagam a memória).
- Não desligue nada durante a gravação. Se o `uf` reclamar do formato da imagem, **pare**.
- Se a placa cair em Maskrom (tela preta), o mesmo `uf` funciona.

## 6. Subir para a 1.1.1

1. Ao religar, um erro "MCU Protocol error" / firmware antigo é **esperado** (a imagem é a 1.0.1).
2. Desligue, tire o USB, coloque o pendrive. Quando o autor fez o procedimento, a **Box ficou desligada** durante a atualização. (A wiki atual da QIDI diz para manter a Box ligada; siga a orientação que funcionar para você.)
3. Na tela: Configurações → Sistema → Verificar atualizações → **Offline**. Não desligue até terminar.
4. **Não aceite atualização online** em nenhum momento.

## 7. Conferir

- A tela mostra **1.1.1**; o SSH agora é `mks@<ip>` (senha padrão `makerbase`).
- Teste a Box (carga/ejeção em cada slot) **antes** de qualquer mod.
- Se a tela mostrar a versão do firmware da Box, anote-a. Se a Box ficou desligada na atualização, ela pode ter mantido o firmware de antes do downgrade (não confirmado); isso ajuda a diagnosticar problemas de carga/ejeção.
- Siga para [../2-instalador/02-base.md](../2-instalador/02-base.md).

Fontes: [wiki QIDI flash-emmc](https://wiki.qidi3d.com/en/Memo/flash-emmc), [q2-wiki stock firmware flash](https://github.com/qidi-community/q2-wiki/blob/main/content/stock-firmware-flash/README.md), [release Q2_V1.1.1](https://github.com/QIDITECH/QIDI_Q2/releases/tag/Q2_V1.1.1), [Radxa upgrade_tool](https://docs.radxa.com/en/som/cm/cm5/radxa-os/low-level-dev/upgrade-tool).
