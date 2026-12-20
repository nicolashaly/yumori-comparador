"""Precisión, recall y costo: reglas actuales contra reglas + LLM, sobre pares etiquetados a mano (eval/make_template.py).

Uso: python eval/evaluate.py eval/pares.csv              solo reglas y preselección; dice cuántas llamadas haría el LLM y su costo estimado
     python eval/evaluate.py eval/pares.csv --llm        además llama al LLM (cuesta dinero; necesita .env y requirements-llm.txt)
     ... --umbral 0.9                                    confianza mínima para que el LLM cuente como "mismo producto"

Reglas + LLM reproduce el flujo de producción: si las reglas ya unen el par, es "mismo"; si no, el LLM juzga solo si B está entre los
candidatos preseleccionados de A, con la misma lista de candidatos que vería en producción, y cuenta si elige el grupo de B con
confianza >= umbral. Solo lee la base y nunca escribe en llm_decision. Deja el detalle por par en <entrada>_resultados.csv.
"""
import csv
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from db import DB  # noqa: E402
from llm_match.core import Settings, candidates, describe, load_env, settings  # noqa: E402
from match import load_ex  # noqa: E402

EST_TOKENS = (1200, 600)  # con effort medium (2026-12-19); entrada y salida por llamada, para estimar antes de gastar (lo medido sale de usage)


def cell(v):
    """Igual que en make_template.py: que Excel no ejecute como fórmula un texto del modelo."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def metrics(pairs):
    """pairs: [(verdad, predicción)] -> dict con tp, fp, fn, tn, precisión, recall y f1 (None si no se puede calcular)."""
    tp = sum(t and p for t, p in pairs)
    fp = sum(p and not t for t, p in pairs)
    fn = sum(t and not p for t, p in pairs)
    tn = len(pairs) - tp - fp - fn
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, precision=prec, recall=rec, f1=f1)


def fmt(m):
    pct = lambda x: "—" if x is None else f"{100 * x:.1f}%"  # noqa: E731
    return f"precisión {pct(m['precision'])}  recall {pct(m['recall'])}  F1 {pct(m['f1'])}  (VP {m['tp']}, FP {m['fp']}, FN {m['fn']}, VN {m['tn']})"


def main(args):
    path = Path(next(a for a in args if a.endswith(".csv")))
    use_llm = "--llm" in args
    with open(path, encoding="utf-8-sig") as f:
        labeled = [r for r in csv.DictReader(f) if r["es_mismo"].strip() in ("0", "1")]
    if not labeled:
        sys.exit(f"{path}: ninguna fila tiene es_mismo = 1 o 0")
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    groups, _ = load_ex(db, llm=False)
    group_of = {r[0]: k for k, rows in groups.items() for r in rows}
    lid = dict(db.execute("SELECT store || '|' || ext_id, id FROM listing"))
    by_brand = defaultdict(list)
    for k in groups:
        if k[0]:
            by_brand[k[0]].append(k)
    s = Settings()
    if use_llm:
        load_env()
        s = settings()
        from llm_match.judge import Judge
        judge = Judge(s.model, s.timeout_s)
    threshold = float(args[args.index("--umbral") + 1]) if "--umbral" in args else s.threshold

    results, asked, missing = [], {}, 0
    for r in labeled:
        a, b = lid.get(r["producto_a"]), lid.get(r["producto_b"])
        if a not in group_of or b not in group_of:
            missing += 1  # el listing ya no está en la base (o es de otra base)
            continue
        ka, kb = group_of[a], group_of[b]
        rules = ka == kb
        cands = [] if rules else candidates(ka, groups, by_brand, s)
        res = dict(producto_a=r["producto_a"], producto_b=r["producto_b"], es_mismo=r["es_mismo"], reglas=int(rules),
                   preseleccion=int(kb in cands), llm="", llm_confianza="", llm_motivo="")
        pred = rules
        if kb in cands and use_llm:
            if ka not in asked:  # una llamada por producto aunque aparezca en varios pares
                asked[ka] = judge(describe(groups[ka], ka[0]), [{"n": n, **describe(groups[c], c[0])} for n, c in enumerate(cands, 1)])
            out = asked[ka]
            d = out["decision"]
            chosen = cands[d.id_coincidencia - 1] if d and d.mismo_producto else None
            pred = chosen == kb and d.confianza >= threshold
            res.update(llm=int(pred), llm_confianza="" if d is None else d.confianza, llm_motivo=cell((d.motivo if d else out["error"]) or ""))
        elif kb in cands:
            asked.setdefault(ka, None)
        res["pred"] = int(pred)
        results.append(res)

    truth = lambda x: x["es_mismo"] == "1"  # noqa: E731
    print(f"{len(results)} pares etiquetados ({missing} ya no están en la base)")
    print("Reglas         ", fmt(metrics([(truth(x), bool(x["reglas"])) for x in results])))
    missed = [x for x in results if truth(x) and not x["reglas"]]
    if missed:
        print(f"Preselección: {sum(x['preseleccion'] for x in missed)} de {len(missed)} pares iguales que las reglas no unen tienen a B entre los candidatos")
    if use_llm:
        calls = [o for o in asked.values() if o]
        cost = sum(o["input_tokens"] * s.price_in + o["output_tokens"] * s.price_out for o in calls) / 1e6
        print("Reglas + LLM   ", fmt(metrics([(truth(x), bool(x["pred"])) for x in results])))
        print(f"LLM: {len(calls)} productos, {sum(o['calls'] for o in calls)} llamadas, {sum(o['input_tokens'] for o in calls)}/"
              f"{sum(o['output_tokens'] for o in calls)} tokens, US${cost:.4f}, errores {sum(1 for o in calls if o['decision'] is None)}, "
              f"latencia media {sum(o['latency_ms'] for o in calls) / max(len(calls), 1):.0f} ms ({s.model}, umbral {threshold})")
    else:
        est = len(asked) * (EST_TOKENS[0] * s.price_in + EST_TOKENS[1] * s.price_out) / 1e6
        print(f"Con --llm se harían ~{len(asked)} llamadas, unos US${est:.4f} con {s.model} (más un reintento si alguna salida no valida)")
    out = path.with_name(path.stem + "_resultados.csv")
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, list(results[0]))
        w.writeheader()
        w.writerows(results)
    print(f"Detalle por par: {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
