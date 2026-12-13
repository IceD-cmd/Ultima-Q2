#!/usr/bin/env python3
# Ultima-Q2: guarda e devolve o bloco SAVE_CONFIG do printer.cfg.
#
# O AIO (opção 1) troca o printer.cfg inteiro pelo modelo dele, e o bloco
# "#*# <--- SAVE_CONFIG --->" do fim (input shaper, PIDs, malha) some junto.
# O ultima.sh aio guarda o bloco antes e o devolve depois.
#
# Atenção: o modelo do AIO (third_party/.../macros/printer-BunnyBox.cfg) JÁ VEM
# com um bloco SAVE_CONFIG, que é a calibração da impressora do autor do AIO
# (input shaper zv 49.0 / mzv 45.4, malhas "kamp" e "default"). Por isso o
# restore não pode só "acrescentar se faltar": ele troca o bloco do modelo pelo
# seu. Se o seu printer.cfg não tinha bloco, o bloco do modelo é tirado (uma
# malha "default" de outra máquina seria carregada pelo G29 MESH=saved).
# O bloco do modelo nunca é apagado sem cópia: fica em <arquivo>.modelo-aio.
#
#   save_config_block.py save    <printer.cfg> <arquivo>   grava o bloco (vazio se não houver)
#   save_config_block.py restore <printer.cfg> <arquivo>   põe o bloco guardado no lugar
#                                                          do que estiver no printer.cfg
# Licença: GPL-3.0-only.
import os
import sys

MARK = "#*# <---------------------- SAVE_CONFIG ---------------------->"


def bloco(texto):
    i = texto.find(MARK)
    return None if i < 0 else texto[i:]


def sem_bloco(texto):
    i = texto.find(MARK)
    corpo = texto if i < 0 else texto[:i]
    return corpo.rstrip("\n") + "\n"


def escreve(caminho, texto):
    tmp = caminho + ".ultima-tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, caminho)


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ("save", "restore"):
        sys.exit("uso: save_config_block.py save|restore <printer.cfg> <arquivo>")
    acao, cfg, arq = sys.argv[1:]
    if acao == "save":
        if not os.path.exists(cfg):
            print("printer.cfg não existe; nada guardado")
            return
        texto = open(cfg, encoding="utf-8").read()
        b = bloco(texto) or ""
        # arquivo vazio = "o printer.cfg não tinha bloco" (o restore tira o do modelo)
        escreve(arq, b)
        if b:
            print(f"bloco SAVE_CONFIG guardado ({b.count(chr(10))} linhas)")
        else:
            print("printer.cfg sem bloco SAVE_CONFIG (registrado: o do modelo do AIO será tirado)")
        return

    if not os.path.exists(arq):
        print("nenhum bloco guardado; nada a devolver")
        return
    if not os.path.exists(cfg):
        sys.exit("printer.cfg não existe; o bloco guardado está em " + arq)
    texto = open(cfg, encoding="utf-8").read()
    guardado = open(arq, encoding="utf-8").read()
    atual = bloco(texto)

    if atual is not None and atual.strip() == guardado.strip():
        print("o printer.cfg já está com o seu bloco SAVE_CONFIG; nada a fazer")
        return
    if atual is not None:
        escreve(arq + ".modelo-aio", atual)

    novo = sem_bloco(texto)
    if guardado.strip():
        novo += "\n" + guardado
        if not novo.endswith("\n"):
            novo += "\n"
    escreve(cfg, novo)

    if guardado.strip() and atual is not None:
        print("bloco SAVE_CONFIG do modelo do AIO trocado pelo seu (shaper, PID, malha); "
              "o do modelo ficou em " + arq + ".modelo-aio")
    elif guardado.strip():
        print("bloco SAVE_CONFIG devolvido ao printer.cfg (shaper, PID, malha)")
    else:
        print("o seu printer.cfg não tinha bloco SAVE_CONFIG: o do modelo do AIO (calibração de "
              "outra impressora) foi tirado e ficou em " + arq + ".modelo-aio. Calibre a sua.")


if __name__ == "__main__":
    main()
