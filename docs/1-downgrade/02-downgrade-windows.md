# 1.2 Downgrade para o firmware 1.1.1 (por Windows)

> **Créditos.** Este procedimento segue o post *"How to revert QIDI Q2 to V1.1.1 if you're like me and hate the update..."*, de **u/BBQShapesNumba1** no r/QidiTech3D, que por sua vez agradece a **u/Own-Procedure3178** pela dica do pacote 1.1.1 no pendrive. Os detalhes do RKDevTool vêm do guia [Flashing Stock Firmware on the Qidi Q2](https://github.com/qidi-community/q2-wiki/blob/main/content/stock-firmware-flash/README.md) do q2-wiki da comunidade e da [página flash-emmc da wiki QIDI](https://wiki.qidi3d.com/en/Memo/flash-emmc).

Mesmo caminho do [guia por Linux](02-downgrade-linux.md), com as ferramentas oficiais da Rockchip para Windows:

1. regravar a eMMC com a imagem de fábrica (volta para a 1.0.x);
2. atualizar para a 1.1.1 por pendrive (offline).

O firmware novo (01.01.02+) **não aceita** o pacote 1.1.1 por pendrive sozinho; por isso existe o passo 1. Se o Windows não detectar a placa no passo 4, use o [guia por Linux](02-downgrade-linux.md): foi o que aconteceu na impressora do autor do Ultima-Q2.

> **A eMMC será apagada** (configs do Klipper incluídas). Faça backup antes.

## 0. Antes de começar

- **Bloqueie a internet da impressora no roteador**, para que ela não ofereça nem aplique atualização automática depois do downgrade. O autor do post bloqueou o MAC da impressora no roteador; no guia por Linux usamos o bloqueio de acesso à internet por dispositivo (controle parental), não o filtro MAC do Wi-Fi. Fixe o IP dela no DHCP.
- **Backup** das configs (no firmware novo, o usuário SSH é `qidi`; na 1.1.1, `mks`). No PowerShell:

```powershell
scp -r qidi@<IP_DA_IMPRESSORA>:~/printer_data/config .\q2-backup
```

Anote o z-offset.

## 1. O que você precisa

- PC com Windows (o autor do post usou Windows 10).
- Cabo USB-A → USB-C **de dados** (não serve cabo só de carga).
- Pendrive formatado em **FAT32** (o autor usou um USB 2.0 de 8 GB, sem nenhum outro arquivo).

| Arquivo | Origem |
| --- | --- |
| `DriverAssistant_v5.12.zip` e RKDevTool (v3.19) | Pasta do Google Drive com os arquivos do Q2, linkada na [página flash-emmc da wiki QIDI](https://wiki.qidi3d.com/en/Memo/flash-emmc) |
| Imagem de fábrica `KLP_IMG_QD_Q2_V1.0.1_20250505_Release.img` | mesma pasta do Google Drive (o nome pode mudar com a versão) |
| `Q2_V1.1.1.zip` | [Release Q2_V1.1.1 no GitHub da QIDI](https://github.com/QIDITECH/QIDI_Q2/releases/tag/Q2_V1.1.1) |

O `Q2_V1.1.1.zip` contém 3 arquivos: `QD_Q2_MCU`, `QD_Q2_SOC_V1.1.1_20260109_Release`, `QD_Q2_THR`.

> O `QD_Q2_THR` é o firmware do cabeçote. O da 1.1.1 tem o bug que deixa o acelerômetro a ~390 Hz; a correção (experimental) é o [2.15](../2-instalador/15-acelerometro.md). Refazer o downgrade regrava o cabeçote e desfaz essa correção.

**Confira os downloads antes de gravar** (gravar um arquivo corrompido pode deixar a placa sem sistema):

```powershell
Get-FileHash Q2_V1.1.1.zip -Algorithm SHA256
# 4c7d0f5b52d1a780f3e02b92bea6c7b751690c2b4da529eafd2ceb662241ecb7  (release oficial, 137.130.401 bytes, conferido em 13/12/2026)
Get-FileHash KLP_IMG_QD_Q2_V1.0.1_20250505_Release.img -Algorithm SHA256
```

A QIDI não publica o sha256 da imagem `.img`. Confira ao menos se o tamanho do arquivo baixado é igual ao que o Google Drive mostra, e baixe de novo se o navegador avisou de algum problema. Se o `upgrade_tool` ou o RKDevTool reclamarem do arquivo, **pare**.

## 2. Pendrive com a 1.1.1

Na raiz do pendrive FAT32, crie a pasta `QD_Update` e coloque nela **os 3 arquivos** do `Q2_V1.1.1.zip`. Nada mais no pendrive. Guarde-o para o passo 6.

## 3. Drivers e RKDevTool

1. Extraia o `DriverAssistant_v5.12.zip` e rode `DriverInstall.exe`. Clique **primeiro em desinstalar** o driver (para evitar conflito) e **depois em instalar**.
2. Extraia e abra o `RKDevTool.exe`. A interface vem em chinês: para inglês, abra o `config.ini` na pasta do RKDevTool, defina `Language=2` e reabra o programa.
3. Vá para a **segunda aba**, a de gravação de firmware (*Upgrade Firmware*).
4. Clique no botão da **esquerda** (*Firmware*, ícone de pasta) e escolha o arquivo `.img` extraído.

## 4. Conectar a placa

1. Desça a mesa **pelo menos até a metade** e **desligue** o Q2.
2. Dentro da câmara, na parede **esquerda**, tire os **2 parafusos** do painel plástico. Atrás dele fica a placa AP/SOC, com uma porta **USB-C**.
3. Ligue o cabo USB-A → USB-C entre o PC e essa porta.
4. Ligue a impressora. O RKDevTool deve indicar que encontrou o dispositivo (no q2-wiki: `ADB device detected`).

Se nada aparecer: confira se o cabo é de dados, reinstale o driver (desinstalar → instalar) e troque de porta USB no PC. Se ainda assim não detectar, siga pelo [guia por Linux](02-downgrade-linux.md).

## 5. Gravar

1. Com o `.img` selecionado, clique no botão da **direita** (*Switch*). A placa reconecta em modo Loader (`LOADER device found`). Espere: só siga quando a janela da direita mostrar as **duas linhas** de texto, como no documento da QIDI.
2. Clique no botão do **meio** (*Upgrade*) e espere chegar a **100%**.
3. Deixe a impressora reiniciar sozinha por completo e só então tire o cabo USB.

Não desligue nada durante a gravação.

## 6. Subir para a 1.1.1

1. Logo ao religar, aparece um erro de firmware antigo. **É esperado** (a imagem gravada é a 1.0.x); não entre em pânico. O q2-wiki registra que, depois da regravação, a interface sobe em **chinês**: troque o idioma em Configurações.
2. Coloque o pendrive do passo 2 e faça a atualização **offline** pela tela (Configurações → Sistema → Verificar atualizações → Offline). O autor do post trocou o idioma antes da atualização; a ordem não importa. Não desligue até terminar.
3. **Não faça atualização online.** O guia do q2-wiki termina com "Online Update" porque é para restaurar o firmware mais recente; aqui o objetivo é ficar na 1.1.1.
4. Sobre a Box durante a atualização: no guia por Linux, ela ficou desligada; a wiki atual da QIDI diz para mantê-la ligada. Siga a orientação que funcionar para você.

## 7. Conferir

- A tela mostra **1.1.1**; o SSH agora é `mks@<IP_DA_IMPRESSORA>` (senha padrão `makerbase`).
- Teste a Box (carga/ejeção em cada slot) **antes** de qualquer mod.
- Se a tela mostrar a versão do firmware da Box, anote-a. Se a Box ficou desligada na atualização, ela pode ter mantido o firmware de antes do downgrade (não confirmado); isso ajuda a diagnosticar problemas de carga/ejeção.
- Siga para [../2-instalador/02-base.md](../2-instalador/02-base.md).

Fontes: post de u/BBQShapesNumba1 no r/QidiTech3D (créditos acima), [q2-wiki: Flashing Stock Firmware on the Qidi Q2](https://github.com/qidi-community/q2-wiki/blob/main/content/stock-firmware-flash/README.md), [wiki QIDI flash-emmc](https://wiki.qidi3d.com/en/Memo/flash-emmc), [release Q2_V1.1.1](https://github.com/QIDITECH/QIDI_Q2/releases/tag/Q2_V1.1.1).
