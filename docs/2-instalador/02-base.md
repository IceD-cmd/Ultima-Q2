# 2.2 Base: apt e bloqueio da nuvem QIDI

O AIO precisa de `apt` e `git` funcionando. O espelho da QIDI (`mirrors.ustc.edu.cn`) dá **404**, e o Debian 11 (bullseye) saiu de suporte em 31/08/2026 ([anúncio do Debian](https://www.debian.org/News/2026/20260831)), então o repositório `security` também dá 404.

```bash
ssh mks@<ip-da-impressora>        # senha padrão: makerbase
```

## apt

```bash
sudo cp /etc/apt/sources.list /etc/apt/sources.list.bak
sudo nano /etc/apt/sources.list
```

Conteúdo final:

```
deb http://deb.debian.org/debian bullseye main contrib non-free
deb http://deb.debian.org/debian bullseye-updates main contrib non-free
# deb http://security.debian.org/debian-security bullseye-security main contrib non-free
```

```bash
sudo apt update
sudo apt install -y git
```

Se um dia o `apt update` der 404 também no `deb.debian.org`, o bullseye terá sido movido para o arquivo histórico do Debian. Nesse caso, troque as duas linhas por:

```
deb http://archive.debian.org/debian bullseye main contrib non-free
deb http://archive.debian.org/debian bullseye-updates main contrib non-free
```

## Bloquear nuvem / OTA da QIDI

```bash
sudo cp /etc/hosts /etc/hosts.bak
sudo nano /etc/hosts
```

Acrescente:

```
0.0.0.0 api.qidi3dprinter.com
0.0.0.0 download_aws.qidi3dprinter.com
0.0.0.0 us-mqtt.qidimaker.com
```

O bloqueio no roteador (feito antes do downgrade) continua valendo; se você o mantiver, libere temporariamente o acesso ao GitHub enquanto instala o AIO.

## Trocar a senha de fábrica

A senha `makerbase` do usuário `mks` é pública (está em todos os guias da Q2), e o `mks` tem `sudo`. Como o Debian 11 está sem atualizações de segurança, qualquer aparelho da rede que chegar ao SSH da impressora vira root. Troque a senha:

```bash
passwd
```

A senha nova também passa a ser a do `sudo`. O `ultima.sh base` (passo 1 do `setup`) confere se a senha ainda é a de fábrica e oferece a troca.

Próximo: [03-aio-superuser.md](03-aio-superuser.md).
