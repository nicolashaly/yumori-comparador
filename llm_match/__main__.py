"""Uso:
  python -m llm_match                  una pasada sobre los productos nuevos (modo según LLM_MATCHING_MODE)
  python -m llm_match --dias 60        idem, contando como nuevos los listings de los últimos 60 días (relleno)
  python -m llm_match resumen          decisiones por estado, llamadas, tokens y costo
  python -m llm_match revisar          decisiones pendientes de revisión manual
  python -m llm_match aprobar ID ...   las une (el catálogo las toma al recargarse)
  python -m llm_match rechazar ID ...  también separa una unión ya aplicada o aprobada
"""
import dataclasses
import json
import sys
from datetime import datetime, timezone

from db import DB, connect
from llm_match.core import load_env, run, settings


def review(db):
    rows = db.execute("SELECT id, confidence, title_a, key_b, candidates, reason FROM llm_review ORDER BY id").fetchall()
    for did, conf, title, key_b, cands, reason in rows:
        match = next((c for c in json.loads(cands) if c["key"] == key_b), {})
        print(f"#{did}  confianza {conf:.2f}\n  {title}\n  = {' | '.join(match.get('titulos', []))} ({', '.join(match.get('tiendas', []))})\n  {reason}\n")
    print(f"{len(rows)} pendientes")


def decide(db, ids, status):
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    from_ = ("revision", "aplicada", "aprobada") if status == "rechazada" else ("revision",)
    with db:
        n = sum(db.execute(f"UPDATE llm_decision SET status = ?, reviewed_at = ? WHERE id = ? AND status IN ({','.join('?' * len(from_))})", (status, ts, int(i), *from_)).rowcount
                for i in ids)
    print(f"{n} de {len(ids)} marcadas como {status}")


def summary(db):
    for row in db.execute("SELECT status, COUNT(*), SUM(calls), SUM(input_tokens), SUM(output_tokens), ROUND(SUM(cost_usd), 4), "
                          "ROUND(AVG(latency_ms)) FROM llm_decision GROUP BY status ORDER BY status"):
        print("{:<10} decisiones {:>5}  llamadas {:>5}  tokens {}/{}  US${}  latencia media {} ms".format(*row))


def main(args):
    db = connect(DB)
    cmd = args[0] if args else ""
    if cmd == "revisar":
        review(db)
    elif cmd in ("aprobar", "rechazar"):
        decide(db, args[1:], "aprobada" if cmd == "aprobar" else "rechazada")
    elif cmd == "resumen":
        summary(db)
    elif cmd in ("", "--dias"):
        load_env()
        s = settings()
        if cmd == "--dias":
            s = dataclasses.replace(s, lookback_days=int(args[1]))
        run(db, s)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
