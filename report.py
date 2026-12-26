"""Informes con cifras agregadas de un evento de ofertas (Black Friday, Cyber...), medidos contra nuestro propio historial (ADR-006).

Se congelan en un JSON que publica el frontend (frontend/content/informes/<slug>.json): las cifras de un informe ya publicado no cambian
aunque cambie el matching. Solo totales y medianas, nunca el precio de cada producto en cada tienda (términos de algunas tiendas).

Solo cuenta lo que vimos: un precio entra si la tienda se leyó ese día (scrape_run). Sin lecturas en las dos semanas previas, el precio
"de antes" es el último que vimos, y el informe dice de qué día es.

Uso: python report.py black-friday 2026 2026-12-09   (evento, año y día "después" con el que se mide si la rebaja duró)
"""
import json
import sqlite3
import statistics
import sys
from bisect import bisect_right
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from catalog import DB, DEAL_DAYS, DEAL_PCT, Catalog, all_events, local_day, opens, store_name
from db import PARTIAL, anomaly
from match import words

OUT = Path(__file__).parent / "frontend" / "content" / "informes"
KIND_ROWS = 30  # publicaciones mínimas para que un tipo de producto tenga su fila (con menos, la mediana no dice nada)
DROP_BANDS = (10, 20, 30, 40, 50)  # tramos de la baja: 10-19 %, 20-29 %... y 50 % o más


def histories(db):
    """{listing_id: [(día local, precio, con stock)]} en CLP, sin los precios que parecen errores de carga (la regla de price_lows)."""
    out, accepted = defaultdict(list), {}
    for lid, price, available, ts in db.execute("""SELECT p.listing_id, p.price, p.available, p.ts FROM price p
                                                   JOIN listing l ON l.id = p.listing_id WHERE l.currency = 'CLP'
                                                   ORDER BY p.listing_id, p.ts, p.rowid"""):
        if price and not anomaly(price, accepted.get(lid)):
            accepted[lid] = price
            out[lid].append((local_day(ts), price, bool(available)))
    return out


def read_days(db):
    """{tienda: [días locales en que se leyó]}, ordenados; una lectura con error no cuenta."""
    out = defaultdict(set)
    for store, started in db.execute("SELECT store, started FROM scrape_run WHERE status != 'error'"):
        out[store].add(local_day(started))
    return {s: sorted(d) for s, d in out.items()}


def at(rows, day):
    """(precio, con stock) vigente al cierre de `day`, o None."""
    i = bisect_right([r[0] for r in rows], day)
    return rows[i - 1][1:] if i else None


def pct(part, whole):
    return round(100 * part / whole) if whole else 0


def summary(drops, n):
    """Fila de una tabla: publicaciones, cuántas bajaron al menos DEAL_PCT y la baja mediana de esas."""
    return dict(listings=n, discounted=len(drops), discounted_pct=pct(len(drops), n),
                median_drop=round(statistics.median(drops)) if drops else None)


def event_report(db, cat, ev, after):
    """Cifras del evento `ev` (de catalog.all_events). `after`: día con el que se mide si la rebaja duró."""
    first, end = opens(ev), ev["end"]
    ref_from = (date.fromisoformat(first) - timedelta(days=DEAL_DAYS)).isoformat()
    hist, reads = histories(db), read_days(db)
    rows_out, spreads = [], []
    for p in cat.products:
        bf_by_store = {}
        for o in p.offers:
            if o.store in PARTIAL:  # cada día trae solo una parte: no sabemos qué productos vimos durante el evento
                continue
            rows, days = hist.get(o.listing_id), reads.get(o.store, [])
            during = [d for d in days if first <= d <= end]
            if not rows or not during:
                continue
            seen = [at(rows, d) for d in during]
            bf = min((s[0] for s in seen if s and s[1]), default=None)
            before = [s[0] for s in (at(rows, d) for d in days if ref_from <= d < first) if s]
            if not before:  # sin lecturas en la ventana: el último precio que vimos antes del evento
                last = at(rows, (date.fromisoformat(first) - timedelta(days=1)).isoformat())
                before = [last[0]] if last else []
            if bf is None or not before:
                continue
            ref = max(before)
            drop = 100 * (1 - bf / ref)
            later = [d for d in days if end < d <= after]
            now = at(rows, after) if later else None
            rows_out.append(dict(product=p.id, store=o.store, section=p.section, kind=p.kind, drop=drop if drop >= DEAL_PCT else None,
                                 after=None if now is None or drop < DEAL_PCT else
                                 "sin-stock" if not now[1] else "igual-o-menos" if now[0] <= bf else "volvio" if now[0] >= ref else "subio"))
            bf_by_store[o.store] = min(bf, bf_by_store.get(o.store, bf))
        if len(bf_by_store) > 1:
            spreads.append(100 * (max(bf_by_store.values()) / min(bf_by_store.values()) - 1))

    def table(key, keep=lambda k, n: True):
        groups = defaultdict(list)
        for r in rows_out:
            groups[r[key]].append(r["drop"])
        return {k: summary([d for d in v if d is not None], len(v)) for k, v in groups.items() if k and keep(k, len(v))}

    drops = [r["drop"] for r in rows_out if r["drop"] is not None]
    bands = [sum(lo <= d < hi for d in drops) for lo, hi in zip(DROP_BANDS, (*DROP_BANDS[1:], 101))]
    afters = [r["after"] for r in rows_out if r["after"]]
    window = [(date.fromisoformat(first) + timedelta(days=i)).isoformat() for i in range((date.fromisoformat(end) - date.fromisoformat(first)).days + 1)]
    stores = sorted({r["store"] for r in rows_out}, key=lambda s: words(store_name(s)))  # el mismo orden que /tiendas
    by_store = table("store")
    return dict(
        slug=f"{ev['slug']}-{ev['start'][:4]}", event=dict(name=ev["name"], start=ev["start"], end=end, opens=first),
        reference_days=DEAL_DAYS, deal_pct=DEAL_PCT, kind_min=KIND_ROWS, after_day=after, generated=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        totals=dict(**summary(drops, len(rows_out)), products=len({r["product"] for r in rows_out}), stores=len(stores)),
        bands=[dict(min=lo, max=hi - 1 if hi <= 100 else None, count=c) for lo, hi, c in zip(DROP_BANDS, (*DROP_BANDS[1:], 101), bands)],
        after=dict(measured=len(afters), **{k: afters.count(k) for k in ("igual-o-menos", "subio", "volvio", "sin-stock")}),
        spread=dict(products=len(spreads), median_pct=round(statistics.median(spreads)) if spreads else None),
        sections=table("section"),
        kinds=dict(sorted(table("kind", lambda k, n: n >= KIND_ROWS).items(), key=lambda kv: -kv[1]["listings"])),
        stores=[dict(store=s, name=store_name(s), **by_store[s], read_days=[d for d in reads.get(s, []) if first <= d <= end],
                     last_before=next((d for d in reversed(reads.get(s, [])) if d < first), None),
                     before_gap=not any(ref_from <= d < first for d in reads.get(s, []))) for s in stores],
        excluded=sorted({store_name(o.store) for p in cat.products for o in p.offers if o.store in PARTIAL}, key=words),
        missing_days=[d for d in window if not any(d in reads.get(s, []) for s in stores)],
    )


def main(slug, year, after):
    ev = next((e for e in all_events(date(int(year), 12, 31)) if e["slug"] == slug and e["start"].startswith(year)), None)
    if not ev:
        sys.exit(f"No hay un evento {slug} en {year} (ver catalog.EVENTS y black_friday).")
    date.fromisoformat(after)
    with sqlite3.connect(DB.resolve().as_uri() + "?mode=ro", uri=True) as db:
        data = event_report(db, Catalog(db, sync=False), ev, after)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{data['slug']}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    t = data["totals"]
    print(f"{path}: {t['listings']} publicaciones en {t['stores']} tiendas, {t['discounted_pct']}% bajó al menos {DEAL_PCT}% (mediana {t['median_drop']}%)")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
