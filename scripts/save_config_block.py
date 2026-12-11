#!/usr/bin/env python3
# Ultima-Q2: guarda e devolve o bloco SAVE_CONFIG do printer.cfg.
#
# O AIO (opção 1) troca o printer.cfg inteiro pelo modelo dele, e o bloco
# "#*# <--- SAVE_CONFIG --->" do fim (input shaper, PIDs, malha, z_offset da
# sonda) some junto. O ultima.sh aio guarda o bloco antes e o devolve depois.
#
#   save_config_block.py save    <printer.cfg> <arquivo>   grava o bloco (se houver)
#   save_config_block.py restore <printer.cfg> <arquivo>   recoloca no fim, se o
#                                                          printer.cfg ficou sem bloco
# Licença: GPL-3.0-only.
import os
import sys

MARK = "#*# <---------------------- SAVE_CONFIG ---------------------->"


def bloco(texto):
    i = texto.find(MARK)
    return None if i < 0 else texto[i:]


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ("save", "restore"):
        sys.exit("uso: save_config_block.py save|restore <printer.cfg> <arquivo>")
    acao, cfg, arq = sys.argv[1:]
    texto = open(cfg, encoding="utf-8").read() if os.path.exists(cfg) else ""
    if acao == "save":
        b = bloco(texto)
        if b is None:
            print("printer.cfg sem bloco SAVE_CONFIG; nada guardado")
            return
        open(arq, "w", encoding="utf-8").write(b)
        print(f"bloco SAVE_CONFIG guardado ({b.count(chr(10))} linhas)")
        return
    if not os.path.exists(arq):
        print("nenhum bloco guardado; nada a devolver")
        return
    if bloco(texto) is not None:
        print("o printer.cfg já tem bloco SAVE_CONFIG; o guardado não foi usado (está em " + arq + ")")
        return
    b = open(arq, encoding="utf-8").read()
    if not texto.endswith("\n"):
        texto += "\n"
    open(cfg, "w", encoding="utf-8").write(texto + "\n" + b)
    print("bloco SAVE_CONFIG devolvido ao printer.cfg (shaper, PID, malha)")


if __name__ == "__main__":
    main()
