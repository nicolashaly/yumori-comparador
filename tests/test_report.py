"""El informe de un evento cuenta solo lo que vimos: días leídos, sin errores de carga, con stock, y dice de cuándo es el precio de antes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from catalog import Catalog
from db import connect, save
from report import event_report

EV = dict(slug="black-friday", name="Black Friday", start="2026-11-27", end="2026-11-30", early="2026-11-23")


def item(i, title, price):
    return dict(ext_id=str(i), sku=None, title=title, variant=None, vendor="Cosrx", url=f"https://x/{i}",
                price=price, compare_at=None, available=1)


def test_event_report_counts_only_what_we_saw():
    db = connect(":memory:")
    save(db, "a.cl", [item(1, "Snail 96 Mucin Essence 100ml", 1), item(2, "Low pH Cleanser 150ml", 1), item(3, "Aloe Sun Cream 50ml", 1)])
    save(db, "b.cl", [item(4, "Snail 96 Mucin Essence 100ml", 1)])
    ids = dict(db.execute("SELECT ext_id, id FROM listing"))
    db.execute("DELETE FROM price")
    at = lambda day: f"{day}T15:00:00+00:00"  # mediodía en Chile: el mismo día local
    db.executemany("INSERT INTO price VALUES(?,?,?,?,?)", [
        (ids["1"], at("2026-11-01"), 20000, None, 1), (ids["1"], at("2026-11-24"), 15000, None, 1), (ids["1"], at("2026-12-03"), 20000, None, 1),
        (ids["2"], at("2026-11-01"), 30000, None, 1), (ids["2"], at("2026-11-24"), 1000, None, 1),  # bajó 97%: error de carga
        (ids["3"], at("2026-11-01"), 10000, None, 1), (ids["3"], at("2026-11-24"), 5000, None, 0),  # rebajado pero sin stock
        (ids["4"], at("2026-10-20"), 18000, None, 1), (ids["4"], at("2026-11-26"), 17000, None, 1)])
    db.executemany("INSERT INTO scrape_run(run, store, started, status) VALUES('r', ?, ?, ?)", [
        ("a.cl", at(d), "ok") for d in ("2026-11-15", "2026-11-24", "2026-11-29", "2026-12-05")] + [
        ("a.cl", at("2026-11-25"), "error"), ("b.cl", at("2026-10-20"), "ok"), ("b.cl", at("2026-11-26"), "parcial")])
    save(db, "www.paris.cl", [item(5, "Snail 96 Mucin Essence 100ml", 9000)])  # lectura parcial por diseño: no se sabe qué se vio en el evento
    lid = db.execute("SELECT id FROM listing WHERE ext_id='5'").fetchone()[0]
    db.execute("UPDATE price SET ts=? WHERE listing_id=?", (at("2026-11-24"), lid))
    db.execute("INSERT INTO scrape_run(run, store, started, status) VALUES('r', 'www.paris.cl', ?, 'parcial')", (at("2026-11-24"),))
    r = event_report(db, Catalog(db, sync=False), EV, "2026-12-09")
    # 1 bajó 25% y volvió a su precio; 2 no cuenta su error de carga (no bajó); 3 nunca tuvo stock durante el evento (no entra);
    # 4 bajó menos de 10% frente al último precio que vimos (20-oct)
    assert r["totals"] == dict(listings=3, discounted=1, discounted_pct=33, median_drop=25, products=2, stores=2)
    assert r["after"] == {"measured": 1, "igual-o-menos": 0, "subio": 0, "volvio": 1, "sin-stock": 0}
    assert [b["count"] for b in r["bands"]] == [0, 1, 0, 0, 0]
    assert r["spread"] == dict(products=1, median_pct=13)  # el mismo producto: $15.000 en a.cl y $17.000 en b.cl
    a, b = r["stores"]  # orden alfabético
    assert (a["store"], a["read_days"], a["last_before"], a["before_gap"]) == ("a.cl", ["2026-11-24", "2026-11-29"], "2026-11-15", False)
    assert (b["store"], b["last_before"], b["before_gap"], b["discounted"]) == ("b.cl", "2026-10-20", True, 0)
    assert r["excluded"] == ["Paris"]
    assert r["missing_days"] == ["2026-11-23", "2026-11-25", "2026-11-27", "2026-11-28", "2026-11-30"]  # la lectura con error no cuenta


if __name__ == "__main__":
    test_event_report_counts_only_what_we_saw()
    print("OK")
