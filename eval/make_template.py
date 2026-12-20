"""Plantilla de pares para etiquetar a mano (eval/evaluate.py la lee una vez completa la columna es_mismo con 1 o 0).

Uso: python eval/make_template.py [salida.csv] [--n 100] [--semilla 42]     (por defecto eval/pares.csv; solo lee la base)

Estratos (proporción 1/4, 1/2, 1/4):
- reglas_unen: dos listings de distintas tiendas que las reglas ya agrupan (mide la precisión de las reglas);
- candidato: un producto de una sola tienda y uno de sus candidatos preseleccionados (donde actúa el LLM);
- misma_marca: misma marca, tamaño compatible y otra tienda, pero fuera de la preselección (lo que el LLM nunca vería).
Cada producto se identifica como "tienda|ext_id", estable entre PCs (el id interno del listing no lo es). La plantilla no dice qué
opinan las reglas, para no sesgar la etiqueta.
"""
import csv
import random
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from db import DB  # noqa: E402
from llm_match.core import Settings, candidates, describe  # noqa: E402
from match import load_ex  # noqa: E402

FIELDS = ["producto_a", "titulo_a", "precio_a", "producto_b", "titulo_b", "precio_b", "es_mismo", "estrato"]


def arg(args, name, default):
    return type(default)(args[args.index(name) + 1]) if name in args else default


def rep(rows):
    return min(rows, key=lambda r: r[0])


def cell(v):
    """Texto de las tiendas que Excel no ejecute como fórmula (inyección CSV): se antepone ' a =, +, -, @, tab y CR."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def pair(db, ra, rb, stratum):
    ext = dict(db.execute("SELECT id, store || '|' || ext_id FROM listing WHERE id IN (?, ?)", (ra[0], rb[0])))
    return {"producto_a": ext[ra[0]], "titulo_a": cell(ra[2]), "precio_a": describe([ra])["precio"],
            "producto_b": ext[rb[0]], "titulo_b": cell(rb[2]), "precio_b": describe([rb])["precio"], "es_mismo": "", "estrato": stratum}


def main(args):
    out = Path(next((a for a in args if a.endswith(".csv")), ROOT / "eval" / "pares.csv"))
    n, rnd = arg(args, "--n", 100), random.Random(arg(args, "--semilla", 42))
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    groups, _ = load_ex(db, llm=False)
    keys = sorted(groups, key=lambda k: min(r[0] for r in groups[k]))  # orden estable antes de sortear
    s = Settings()
    by_brand = defaultdict(list)
    for k in keys:
        if k[0]:
            by_brand[k[0]].append(k)

    joined = [k for k in keys if len({r[1] for r in groups[k]}) > 1]
    rows = []
    for k in rnd.sample(joined, min(n // 4, len(joined))):
        a = rep(groups[k])
        b = rnd.choice([r for r in groups[k] if r[1] != a[1]])
        rows.append(pair(db, a, b, "reglas_unen"))

    solo = [k for k in keys if k[0] and len({r[1] for r in groups[k]}) == 1]
    rnd.shuffle(solo)
    cand_rows, far_rows = [], []
    for k in solo:
        if len(cand_rows) >= n // 2 and len(far_rows) >= n - n // 4 - n // 2:
            break
        cands = candidates(k, groups, by_brand, s)
        if cands and len(cand_rows) < n // 2:
            cand_rows.append(pair(db, rep(groups[k]), rep(groups[rnd.choice(cands)]), "candidato"))
            continue
        stores = {r[1] for r in groups[k]}
        far = [c for c in by_brand[k[0]] if c not in cands and c != k and c[3] == k[3] and not (c[2] and k[2] and c[2] != k[2])
               and not stores & {r[1] for r in groups[c]}]
        if far and len(far_rows) < n - n // 4 - n // 2:
            far_rows.append(pair(db, rep(groups[k]), rep(groups[rnd.choice(far)]), "misma_marca"))
    rows += cand_rows + far_rows
    rnd.shuffle(rows)  # sin agrupar por estrato al etiquetar
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: Excel lo abre con tildes
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    counts = {e: sum(r["estrato"] == e for r in rows) for e in ("reglas_unen", "candidato", "misma_marca")}
    print(f"{len(rows)} pares en {out}: {counts}. Completa es_mismo con 1 (mismo producto y tamaño) o 0.")


if __name__ == "__main__":
    main(sys.argv[1:])
