import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # módulos de la raíz

import db
import scrapers.vierose as vierose
from scrapers.http import Blocked
from scrapers.vierose import brand_of, brands, parse_listing

FIXTURE = Path(__file__).parent / "fixtures" / "vierose_tienda.html"  # menú de marcas, 4 tarjetas reales de /tienda/ y la paginación (56 páginas)


def page():
    return FIXTURE.read_text(encoding="utf-8")


def by_slug(items, slug):
    return next(i for i in items if slug in i["url"])


def test_card_fields():
    items, last = parse_listing(page())
    assert len(items) == 4 and last == 56
    a = by_slug(items, "345-relief-cream-50ml")
    assert a["ext_id"] == a["url"] == "https://vierosecosmetics.cl/producto/345-relief-cream-50ml-dr-althea-vierose/"
    assert (a["title"], a["vendor"], a["price"], a["compare_at"], a["available"], a["currency"]) == ("345 Relief Cream 50ML - Dr. Althea", "Dr. Althea", 29990, 31990, 1, "CLP")
    assert a["image"].startswith("https://vierosecosmetics.cl/uploads/") and a["images"] is None  # None conserva la galería guardada


def test_stock_any_branch_and_all_out():
    items, _ = parse_listing(page())
    assert by_slug(items, "2-salicylic-acid-clear-pads")["available"] == 0  # sin stock en las tres sucursales
    assert by_slug(items, "1025dokdocleanser")["available"] == 1  # sin stock en una, con stock en otra


def test_brand_from_store_menu():
    names = brands(page())
    assert "Beauty of Joseon" in names and names.index("Beauty of Joseon") < names.index("Anua")  # los más largos primero
    assert by_slug(parse_listing(page())[0], "1025dokdocleanser")["vendor"] == "Round Lab"  # sin guion: la marca va pegada al final
    assert brand_of("Cushion Rom&nd – Bare Wather", names) == "Rom&nd"  # WooCommerce guardaba "Bare Wather"
    assert brand_of("Lip Balm – Marca Nueva", names) == "Marca Nueva"  # fuera del menú: la del final del título
    assert brand_of("Esponja de maquillaje", names) is None


def test_reads_every_page_and_marks_failed_page_partial():
    calls, saved = [], (vierose.get, vierose.time.sleep, vierose.log)

    def fake(url, **kw):
        calls.append(url)
        if url.endswith("pag=2"):
            raise OSError("timeout")
        return page().replace("pag=55", "pag=2").replace("pag=56", "pag=3")  # 3 páginas en total

    vierose.get, vierose.time.sleep, vierose.log = fake, (lambda s: None), (lambda m: None)
    try:
        gen = vierose.vierose("vierosecosmetics.cl")
        items = []
        while True:
            try:
                items.append(next(gen))
            except StopIteration as stop:
                result = stop.value
                break
    finally:
        vierose.get, vierose.time.sleep, vierose.log = saved
    assert calls[-1].endswith("pag=3") and len(calls) == 3
    assert len(items) == 4 and result.partial  # la página 3 repite las mismas tarjetas: no se duplican


def test_block_stops_reading():
    calls, saved = [], (vierose.get, vierose.time.sleep, vierose.log)

    def fake(url, **kw):
        calls.append(url)
        if len(calls) > 1:
            raise Blocked("HTTP 429")
        return page()

    vierose.get, vierose.time.sleep, vierose.log = fake, (lambda s: None), (lambda m: None)
    try:
        items = list(vierose.vierose("vierosecosmetics.cl"))
    finally:
        vierose.get, vierose.time.sleep, vierose.log = saved
    assert len(items) == 4 and len(calls) == 2  # tras el 429 no se piden las otras 54


def test_connect_moves_woocommerce_ids_to_url_keeping_history():
    url = "https://vierosecosmetics.cl/producto/345-relief-cream-50ml-dr-althea-vierose/"
    item = dict(ext_id="32196", sku=None, title="345 Relief Cream 50ML – Dr. Althea", variant=None, vendor="Dr. Althea", url=url,
                price=29990, compare_at=None, available=1)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "t.db"
        con = db.connect(path)
        db.save(con, "vierosecosmetics.cl", [item])
        db.save(con, "otra.cl", [dict(item, url="https://otra.cl/p/1")])
        con.close()
        con = db.connect(path)  # al abrir la base se migra
        db.save(con, "vierosecosmetics.cl", [dict(item, ext_id=url, price=27990)])
        rows = con.execute("SELECT store, ext_id, (SELECT COUNT(*) FROM price WHERE listing_id = listing.id) FROM listing ORDER BY store").fetchall()
        con.close()
    assert rows == [("otra.cl", "32196", 1), ("vierosecosmetics.cl", url, 2)]  # un solo listing con los dos precios; otra tienda no cambia

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("OK")
