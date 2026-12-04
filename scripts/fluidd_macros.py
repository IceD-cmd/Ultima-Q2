#!/usr/bin/env python3
"""Ultima-Q2: organiza as macros no Fluidd (docs/2-instalador/14-macros.md).

Le fluidd/macros_layout.json e grava, no banco do Moonraker (namespace 'fluidd'), as chaves que o
Fluidd usa para o card de macros:
  macros.categories  [{id, name}]
  macros.stored      [{name, visible, categoryId, order, alias, color, disabledWhilePrinting}]
(formato de src/store/macros do Fluidd; o Fluidd da QIDI, na porta 80, e o oficial, na 81, leem as mesmas).
Os nomes vao em minusculas: o Fluidd v1.30.5 da QIDI so acha a macro se o nome guardado for o nome do
Klipper em minusculas (getters.ts: macro.name === name); a v1.38.1 compara sem diferenciar maiusculas.

Regras, nesta ordem:
  1. macro listada numa categoria -> nessa categoria, visivel, na ordem da lista
  2. macro em "esconder" ou que casa com "esconder_regex" -> escondida (categoria nao muda)
  3. o resto -> como estava (o script lista essas, para voce decidir)
Categorias que ja existem com o mesmo nome sao reaproveitadas; outras categorias suas ficam.

Uso:  fluidd_macros.py [--check]           mostra o plano / aplica (com backup)
      fluidd_macros.py --export [ARQUIVO]   grava a organizacao atual do Fluidd no formato do layout
      fluidd_macros.py --revert ARQUIVO     restaura um backup (~/ultima-backups/fluidd-macros-*.json)
Ambiente: ULTIMA_MOONRAKER (padrao http://127.0.0.1:7125)
"""
import json, os, re, sys, time, uuid, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = os.path.join(HERE, "..", "fluidd", "macros_layout.json")
MR = os.environ.get("ULTIMA_MOONRAKER", "http://127.0.0.1:7125").rstrip("/")
BACKUP_DIR = os.path.expanduser("~/ultima-backups")
FIELDS = ("name", "alias", "visible", "disabledWhilePrinting", "color", "categoryId", "order")


def die(msg):
    sys.exit("ERRO: " + msg)


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(MR + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode())["result"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        die("Moonraker respondeu %s em %s %s" % (e.code, method, path))
    except (urllib.error.URLError, OSError) as e:
        die("nao consegui falar com o Moonraker em %s (%s)" % (MR, e))


def db_get():
    r = call("GET", "/server/database/item?namespace=fluidd&key=macros")
    v = (r or {}).get("value") or {}
    return {"categories": list(v.get("categories") or []), "stored": list(v.get("stored") or [])}


def db_put(cats, stored):
    call("POST", "/server/database/item", {"namespace": "fluidd", "key": "macros.categories", "value": cats})
    call("POST", "/server/database/item", {"namespace": "fluidd", "key": "macros.stored", "value": stored})


def klipper_macros():
    r = call("GET", "/printer/objects/list")
    if not r:
        die("o Moonraker nao devolveu a lista de objetos do Klipper (Klipper pronto?)")
    out = []
    for o in r.get("objects", []):
        if o.lower().startswith("gcode_macro "):
            n = o.split(None, 1)[1]
            if not n.startswith("_"):          # o Fluidd ja esconde as que comecam com _
                out.append(n)
    return out


def export(path):
    """Grava a organizacao atual do Fluidd no formato do macros_layout.json (para levar ao repositorio)."""
    layout = json.load(open(LAYOUT))
    macros = klipper_macros()
    have = {m.lower(): m for m in macros}
    cur = db_get()
    stored = {x["name"].lower(): x for x in cur["stored"] if isinstance(x, dict) and x.get("name")}
    rx = [re.compile(r, re.I) for r in layout.get("esconder_regex", [])]
    cats_out, placed = [], set()
    for c in cur["categories"]:
        ms = [(stored[l].get("order", 999), have[l]) for l in have
              if l in stored and stored[l].get("categoryId") == c.get("id") and stored[l].get("visible", True)]
        if not ms:
            continue
        ms.sort(key=lambda t: (t[0] if t[0] is not None else 999, t[1]))
        lows = [n.lower() for _, n in ms]
        placed.update(lows)
        cat = {"nome": c.get("name", "")}
        if all(stored[l].get("disabledWhilePrinting") for l in lows):
            cat["bloquear_imprimindo"] = True
        cat["macros"] = [n for _, n in ms]
        cats_out.append(cat)
    hidden = sorted(have[l] for l in have
                    if l in stored and not stored[l].get("visible", True) and not any(r.search(have[l]) for r in rx))
    loose = sorted(have[l] for l in have if l not in placed and (l not in stored or stored[l].get("visible", True)))
    out = {"_sobre": layout.get("_sobre", ""), "categorias": cats_out, "esconder": hidden,
           "esconder_regex": layout.get("esconder_regex", []),
           "remover_categorias_vazias": layout.get("remover_categorias_vazias", True)}
    if not path:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        path = os.path.join(BACKUP_DIR, "macros_layout-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
    with open(path, "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=True)
        f.write("\n")
    print("Organizacao atual gravada em %s" % path)
    print("  %d categorias, %d macros nelas, %d escondidas (fora da regex)" % (len(cats_out), len(placed), len(hidden)))
    if loose:
        print("  visiveis sem categoria (nao entram no arquivo): %s" % ", ".join(loose))
    print("Para virar o padrao do Ultima-Q2: copie este arquivo para fluidd/macros_layout.json no repositorio.")


def main():
    args = sys.argv[1:]
    if args[:1] == ["--revert"]:
        if len(args) < 2 or not os.path.isfile(args[1]):
            die("diga o backup: fluidd_macros.py --revert ~/ultima-backups/fluidd-macros-AAAAMMDD-HHMMSS.json")
        b = json.load(open(args[1]))
        db_put(b.get("categories", []), b.get("stored", []))
        print("Restaurado de %s. Recarregue o Fluidd no navegador (F5)." % args[1])
        return
    if args[:1] == ["--export"]:
        export(args[1] if len(args) > 1 and args[1] else None)
        return
    check = "--check" in args

    layout = json.load(open(LAYOUT))
    macros = klipper_macros()
    have = {m.lower(): m for m in macros}
    cur = db_get()

    # categorias: reaproveita pelo nome, cria as que faltam
    cats = [dict(c) for c in cur["categories"] if isinstance(c, dict) and c.get("id")]
    by_name = {c.get("name", "").strip().lower(): c for c in cats}
    plan_cat, assign, block = [], {}, {}
    for c in layout["categorias"]:
        nm = c["nome"]
        cat = by_name.get(nm.lower())
        if not cat:
            cat = {"id": str(uuid.uuid4()), "name": nm}
            cats.append(cat)
            by_name[nm.lower()] = cat
            plan_cat.append(nm)
        for i, m in enumerate(c["macros"]):
            assign[m.lower()] = (cat["id"], nm, i)
            block[m.lower()] = bool(c.get("bloquear_imprimindo", False))

    hide = {m.lower() for m in layout.get("esconder", [])}
    rx = [re.compile(r, re.I) for r in layout.get("esconder_regex", [])]

    stored = {s["name"].lower(): {k: s[k] for k in FIELDS if k in s}
              for s in cur["stored"] if isinstance(s, dict) and s.get("name")}
    counts = {"categoria": 0, "escondida": 0, "intocada": 0}
    per_cat, hidden, untouched = {}, [], []
    for low, name in sorted(have.items()):
        s = dict(stored.get(low, {"name": low}))
        # nome em minusculas: o Fluidd da QIDI (v1.30.5, porta 80) compara o nome exato em
        # minusculas; o oficial (v1.38.1, porta 81) compara sem diferenciar maiusculas
        s["name"] = low
        if low in assign:
            cid, cname, order = assign[low]
            s.update(categoryId=cid, visible=True, order=order, disabledWhilePrinting=block[low])
            per_cat.setdefault(cname, []).append(name)
            counts["categoria"] += 1
        elif low in hide or any(r.search(name) for r in rx):
            s["visible"] = False
            hidden.append(name)
            counts["escondida"] += 1
        else:
            untouched.append(name)
            counts["intocada"] += 1
            if low not in stored:
                continue                        # nada guardado e nada a mudar
        stored[low] = s
    missing = sorted(m for m in assign if m not in have)
    removed = []
    if layout.get("remover_categorias_vazias"):
        keep = {c["nome"].lower() for c in layout["categorias"]}
        used = {s.get("categoryId") for s in stored.values() if s.get("visible", True)}
        removed = [c["name"] for c in cats if c["name"].strip().lower() not in keep and c["id"] not in used]
        cats = [c for c in cats if c["name"] not in removed]

    print("Macros no Klipper (sem as _internas): %d" % len(have))
    for c in layout["categorias"]:
        got = per_cat.get(c["nome"], [])
        flag = " (bloqueadas imprimindo)" if c.get("bloquear_imprimindo") else ""
        print("  %-22s %2d%s%s" % (c["nome"], len(got), flag, "  [nova]" if c["nome"] in plan_cat else ""))
    print("  %-22s %2d" % ("escondidas", len(hidden)))
    if untouched:
        print("  como estavam (%d): %s" % (len(untouched), ", ".join(untouched)))
        print("    -> ponha em fluidd/macros_layout.json para organizar estas tambem")
    if removed:
        print("  categorias sem nenhuma macro visivel, removidas: %s" % ", ".join(removed))
    if missing:
        print("  na lista mas nao existem nesta impressora (ignoradas): %s" % ", ".join(m.upper() for m in missing))

    if check:
        print("\n--check: nada foi alterado.")
        return

    os.makedirs(BACKUP_DIR, exist_ok=True)
    bk = os.path.join(BACKUP_DIR, "fluidd-macros-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
    json.dump(cur, open(bk, "w"), indent=1)
    out = sorted(stored.values(), key=lambda s: s["name"].lower())
    db_put(cats, out)
    after = db_get()
    if len(after["stored"]) != len(out) or len(after["categories"]) != len(cats):
        die("o Moonraker nao guardou o que foi enviado; para voltar: ultima.sh macros --revert %s" % bk)
    print("\nAplicado. Backup do que havia: %s" % bk)
    print("Recarregue o Fluidd no navegador (F5) em todas as abas abertas (portas 80 e 81):")
    print("uma aba aberta com o estado antigo pode regravar a organizacao antiga na proxima mudanca.")


if __name__ == "__main__":
    main()
