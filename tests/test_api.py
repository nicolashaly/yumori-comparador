"""Contrato de lectura JSON probado mediante server.route y SQLite propia."""
import json
import io
import re
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs

import api
import server
from catalog import Catalog, PAGE_SIZE
from db import connect, save


def item(ext_id, title, price=20000, vendor="Cosrx", **extra):
    return dict(ext_id=str(ext_id), sku=None, title=title, variant=None,
                vendor=vendor, url=f"https://fixture.invalid/{ext_id}",
                price=price, compare_at=None, available=1, **extra)


class Cards(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "card-link" in attrs.get("class", "").split():
            self.ids.append(attrs["href"].removeprefix("/p/"))


class ApiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="yumori-api-")
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "fixture.db"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
        self.cat = None
        self.enterContext(patch.object(server, "DB", self.path))
        self.enterContext(patch.object(server, "get_catalog", lambda: self.cat))
        self.enterContext(patch("urllib.request.urlopen", side_effect=AssertionError("No live network")))

    def build(self):
        self.db.commit()
        self.cat = Catalog(self.db, sync=False)
        return self.cat

    def request(self, path="/api/v1/products", query="", status=200):
        result = server.route(path, parse_qs(query, keep_blank_values=True))
        self.assertEqual(result[0], status, result[2].decode())
        self.assertEqual(result[1], "application/json; charset=utf-8")
        self.assertIsInstance(result[2], bytes)
        data = json.loads(result[2])
        self.assertEqual(data["version"], 1)
        if status >= 400:
            self.assertEqual(data["error"]["code"], "invalid_parameters" if status == 400 else "not_found")
        return data

    def detail(self, pid):
        return self.request(f"/api/v1/products/{pid}")["product"]

    def seed_list(self):
        save(self.db, "a.cl", [
            item(1, "Advanced Snail Essence 100ml"),
            item(2, "Low pH Good Morning Gel Cleanser 150ml", 15000),
            {**item(3, "Agotado Cream 50ml"), "available": 0},
            item(4, "Snail Essence 100ml 2-Pack", 35000),
            item(5, "Effaclar Gel 200ml", vendor="La Roche Posay"),
            item(6, "Effaclar Gel 200ml 2-Pack", vendor="La Roche Posay"),
        ])
        save(self.db, "b.cl", [item(10, "Advanced Snail Essence 100ml", 19000)])
        return self.build()

    def assert_parity(self, query, html_path, filters, q="", sort="", page=1):
        data = self.request(query=query)
        products, total = self.cat.search(q, sort=sort, page=page, **filters)
        self.assertEqual([p["id"] for p in data["items"]], [p.id for p in products])
        self.assertEqual(data["total"], total)
        self.assertEqual(data["facets"], {k: dict(v) for k, v in self.cat.counts(q, **filters).items()})
        result = server.route(html_path, parse_qs(query, keep_blank_values=True))
        self.assertEqual(result[0], 200)
        html = result[2].decode()
        self.assertEqual(Cards(html).ids, [p["id"] for p in data["items"]])
        noun = "packs" if filters.get("packs") else "productos"
        self.assertIn(f'{server.fmt(total)} {noun}</p>', html)
        return data

    def test_overview_counts_only_confirmed_chilean_prices(self):
        # el texto de marca y tipo ("en 2 tiendas, desde $19.000"): un precio sin stock no es "desde", aunque sea el más bajo
        save(self.db, "a.cl", [item(1, "Advanced Snail Essence 100ml"), {**item(3, "Agotado Cream 50ml", 1000), "available": 0}])
        save(self.db, "b.cl", [item(10, "Advanced Snail Essence 100ml", 19000)])
        self.build()
        for query in ("", "sinstock=1", "marca=cosrx"):
            with self.subTest(query=query):
                self.assertEqual(self.request(query=query)["overview"],
                                 {"stores": 2, "min_price": {"amount": 19000, "currency": "CLP", "decimals": 0}})
        self.assertEqual(self.request(query="q=agotado&sinstock=1")["overview"], {"stores": 0, "min_price": None})
        self.assertEqual(self.request(query="tienda=a.cl")["overview"]["stores"], 2)  # mismos productos que la lista: el filtro de tienda elige productos, no ofertas

    def test_detail_gtin13_only_when_a_single_product_owns_the_code(self):
        save(self.db, "a.cl", [{**item(1, "Advanced Snail Essence 100ml"), "gtin": "08809416470009"},
                               {**item(2, "Low pH Good Morning Gel Cleanser 150ml"), "gtin": "08809416470016"},
                               {**item(3, "Aloe Sun Cream 50ml"), "gtin": "08809416470016"},  # la tienda repite el código: no identifica nada
                               {**item(4, "Snail Essence 100ml 12-Pack"), "gtin": "18809416470006"}])  # GTIN-14 de caja: no es la unidad
        self.build()
        by_name = {p.name: p.id for p in self.cat.products}
        gtin = lambda part: next(self.detail(pid)["gtin13"] for name, pid in by_name.items() if part in name)
        self.assertEqual(gtin("Advanced"), "8809416470009")
        self.assertIsNone(gtin("Cleanser"))
        self.assertIsNone(gtin("Aloe"))
        self.assertIsNone(gtin("Pack"))

    def test_deals_list_defaults_to_biggest_drop(self):
        # /ofertas y "Ver las N ofertas": con oferta=1 y sin orden elegido, por mayor descuento (como en los eventos)
        self.assertEqual(api.filters(parse_qs("oferta=1"))[2], "descuento")
        self.assertEqual(api.filters(parse_qs("oferta=1&orden=precio_asc"))[2], "precio_asc")
        self.assertEqual(api.filters(parse_qs(""))[2], "")

    def test_default_stock_sections_and_pack_lists_match_html(self):
        self.seed_list()
        cases = [
            ("", "/explorar", {"stock": True}, 2),
            ("sinstock=1", "/explorar", {"stock": False}, 3),
            ("seccion=dermocosmetica", "/dermocosmetica", {"stock": True, "section": "dermocosmetica"}, 1),
            ("packs=1", "/packs", {"stock": True, "packs": True}, 1),
            ("packs=1&seccion=dermocosmetica", "/dermocosmetica/packs",
             {"stock": True, "packs": True, "section": "dermocosmetica"}, 1),
        ]
        for query, html_path, filters, total in cases:
            with self.subTest(query=query):
                self.assertEqual(self.assert_parity(query, html_path, filters)["total"], total)
        all_sections = self.request(query="seccion=todas")
        self.assertEqual(all_sections["total"], 3)
        self.assertEqual({p["section"] for p in all_sections["items"]}, {"asiatica", "dermocosmetica"})

    def test_site_is_remembered_per_catalog_and_hour(self):
        self.seed_list()
        cat = self.build()
        with patch.object(api, "datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 19, 15, 5)
            first = api.site(cat)
            clock.now.return_value = datetime(2026, 12, 19, 15, 59)
            self.assertIs(api.site(cat), first)  # misma hora, mismo catálogo: no se vuelve a armar
            clock.now.return_value = datetime(2026, 12, 19, 16, 0)
            later = api.site(cat)
            self.assertIsNot(later, first)  # otra hora: las ofertas del inicio rotan
            self.assertEqual(later, api.build_site(cat, "2026-12-19 16"))  # lo recordado es lo mismo que se arma
            self.assertIsNot(api.site(self.build()), later)  # catálogo nuevo (se publicó la base): se arma de nuevo

    def test_site_uses_catalog_picks_directories_and_plain_legal_blocks(self):
        self.seed_list()
        data = self.request("/api/v1/site")
        self.assertEqual(data["home"]["product_count"], len(self.cat.products))
        self.assertEqual(data["home"]["section_counts"], dict(self.cat.section_counts))
        for key, picks in [("spread", self.cat.top_spread()), ("drops", self.cat.drops())]:
            self.assertEqual([p["id"] for p in data["home"][key]], [p.id for p in picks])
        for section in ("asiatica", "dermocosmetica"):
            counts = self.cat.counts(stock=True, section=section)["tienda"]
            self.assertEqual({s["domain"]: s["count"] for s in data["stores"][section]},
                             {s: counts.get(s, 0) for s in (self.cat.stores if section == "asiatica" else self.cat.derm_stores)})
        # /tiendas: una entrada por tienda chilena, con el conteo de cada sección en la que vende, en orden alfabético
        # in_stock de cada marca: el total que muestra su página por defecto (la misma regla que search); decide su indexación
        for section in ("asiatica", "dermocosmetica"):
            for b in data["brands"][section]:
                self.assertEqual(b["in_stock"], self.cat.search(brand=b["slug"], stock=True, section=section)[1], b)
        self.assertEqual(next(b["in_stock"] for b in data["brands"]["asiatica"] if b["slug"] == "cosrx"), 2)  # sin el agotado ni el pack
        chile = data["stores"]["chile"]
        self.assertEqual([s["domain"] for s in chile], sorted(set(self.cat.stores) | set(self.cat.derm_stores), key=lambda d: api.words(api.store_name(d))))
        for s in chile:
            self.assertNotIn("count", s)
            self.assertEqual(s["counts"], {section: row["count"] for section in ("asiatica", "dermocosmetica")
                                           for row in data["stores"][section] if row["domain"] == s["domain"]})
        self.assertEqual({b["slug"]: [b["name"], b["count"]] for b in data["brands"]["asiatica"]}, self.cat.brands)
        # tipos: el mismo número que la lista de /explorar?tipo= (son páginas indexables y van al sitemap)
        self.assertTrue(data["kinds"]["asiatica"])
        for section, rows in data["actives"].items():  # el número de /ingredientes es el de su listado
            for row in rows:
                self.assertEqual(row["count"], self.cat.search(actives=[row["name"]], stock=True, section=section)[1])
        for section in ("asiatica", "dermocosmetica"):
            for kind in data["kinds"][section]:
                self.assertEqual(kind["count"], self.cat.search(kinds=[kind["name"]], stock=True, section=section)[1])
        blocks = data["legal"]["cookies"]["blocks"]
        self.assertTrue(any("yumori:fav" in block["text"] for block in blocks))
        with patch.dict(api.legal.OPERATOR, {"Nombre o razón social": "<script>alert(1)</script>"}):
            self.build()  # OPERATOR solo cambia con un deploy (que reinicia la API): catálogo nuevo para no leer el site() recordado
            blocks = self.request("/api/v1/site")["legal"]["terminos"]["blocks"]
        self.assertTrue(any("<script>alert(1)</script>" in block["text"] for block in blocks))
        self.assertTrue(all(set(block) == {"tag", "text", "inline"} for block in blocks))
        self.request("/api/v1/site", "q=x", status=400)

    def test_favorites_resolve_aliases_deduplicate_and_distinguish_missing(self):
        self.seed_list()
        pid = self.cat.products[0].id
        old, missing = "0123456789", "fffffffffe"
        self.db.execute("INSERT INTO product_alias VALUES(?,?,?)", (old, pid, "2026-10-01T00:00:00+00:00"))
        self.db.commit()
        self.cat = Catalog(self.db)
        data = self.request("/api/v1/favorites", f"ids={old},{pid},{missing},{old}")
        self.assertEqual([p["id"] for p in data["items"]], [pid])
        self.assertEqual(data["resolutions"], {old: pid, pid: pid, missing: None})
        self.assertEqual(data["missing_ids"], [missing])
        self.assertEqual(self.request("/api/v1/favorites")["items"], [])
        self.assertEqual(len(self.request("/api/v1/favorites", "ids=" + ",".join([pid] * 100))["items"]), 1)
        for query in ("ids=x", "ids=" + pid + ",", "ids=" + ",".join([pid] * 101), "ids=&ids=", "q=x"):
            self.request("/api/v1/favorites", query, status=400)

    def test_unit_price_compares_sizes_and_sorts_only_what_is_certain(self):
        save(self.db, "sokobox.cl", [item(1, "Advanced Snail Essence 100ml", 20000), item(2, "Advanced Snail Essence 30ml", 9000),
                                     item(3, "Advanced Snail Essence 50g", 1000), item(4, "Calming Mist 2x50ml", 1000),
                                     {**item(5, "Advanced Snail Essence 200ml", 1000), "available": 0}])
        self.build()
        ids = {p.size + p.name[:4]: p.id for p in self.cat.products}
        detail = self.request("/api/v1/products/" + ids["30 mlAdva"])["product"]
        self.assertEqual(detail["unit_price"], {"price": {"amount": 300, "currency": "CLP", "decimals": 0}, "unit": "ml"})
        # ni el de 50 g (otra unidad) ni el agotado entran a la comparación
        self.assertEqual([(s["product"]["size"], s["current"], s["lowest_unit_price"]) for s in detail["sizes"]],
                         [("30 ml", True, False), ("100 ml", False, True)])
        items = self.request(query="orden=precio_ml&sinstock=1")["items"]
        self.assertEqual([(p["size"], p["unit_price"] and p["unit_price"]["price"]["amount"]) for p in items[:3]],
                         [("50 g", 20), ("100 ml", 200), ("30 ml", 300)])
        self.assertEqual([p["unit_price"] for p in items[3:]], [None, None])

    def test_basket_plans_use_confirmed_chilean_offers_and_published_shipping(self):
        save(self.db, "sokobox.cl", [item(1, "Advanced Snail Essence 100ml", 20000), {**item(3, "Agotado Cream 50ml"), "available": 0}])
        save(self.db, "arumi.cl", [item(1, "Advanced Snail Essence 100ml", 19000)])
        self.build()
        ids = {p.name: p.id for p in self.cat.products}
        both = ",".join(ids.values())
        data = self.request("/api/v1/basket", f"ids={both},fffffffffe&zona=regiones")
        self.assertEqual([p["id"] for p in data["unavailable"]], [ids["Agotado Cream"]])
        plan, = data["plans"]
        self.assertEqual([s["store_name"] for s in plan["stores"]], ["Arumi"])
        self.assertEqual((plan["total"]["amount"], plan["unknown_shipping"], plan["stores"][0]["shipping_cost"]), (19000, ["Arumi"], None))
        self.assertEqual(plan["stores"][0]["items"][0]["url"], "https://fixture.invalid/1")
        self.assertEqual(self.request("/api/v1/basket")["plans"], [])
        for query in ("ids=x", f"ids={both}&zona=luna", "ids=" + ",".join([ids["Agotado Cream"]] * 31), "q=x", "ids=&ids="):
            self.request("/api/v1/basket", query, status=400)

    def test_sitemap_lists_products_listed_in_chile_with_lastmod(self):
        save(self.db, "www.yesstyle.com", [{**item(20, "Solo Afuera Toner 150ml", 1500), "currency": "USD"}])
        self.seed_list()
        data = self.request("/api/v1/sitemap")
        ids = [p["id"] for p in data["products"]]
        self.assertEqual(ids, [p.id for p in self.cat.products if p.listed_in_chile])
        names = {p.id: p.name for p in self.cat.products}
        self.assertIn("Agotado Cream", {names[i] for i in ids})  # sin stock sigue: la tienda chilena lo lista
        self.assertTrue(any("Solo Afuera" in n for n in names.values()))
        self.assertFalse(any("Solo Afuera" in names[i] for i in ids))  # solo extranjero: fuera del sitemap
        self.assertTrue(all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", p["lastmod"]) for p in data["products"]), data["products"])
        by_id = {p.id: p for p in self.cat.products}
        for entry in data["products"]:  # segmento = tiendas chilenas con stock
            stores = len({o.store for o in by_id[entry["id"]].in_stock})
            self.assertEqual(entry["segment"], "comparables" if stores > 1 else "con-stock" if stores else "sin-stock")
        self.assertEqual(next(e["segment"] for e in data["products"] if names[e["id"]].startswith("Agotado Cream")), "sin-stock")
        self.request("/api/v1/sitemap", "q=x", status=400)

    def test_suggestions_preserve_asian_priority_and_section_totals(self):
        self.seed_list()
        for q in ("cosrx", "effaclar", "no-such-product", ""):
            data = self.request("/api/v1/suggestions", "q=" + q)
            expected = self.cat.suggest(q)
            if len(expected) < 6:
                expected += self.cat.suggest(q, n=6 - len(expected), section="dermocosmetica")
            self.assertEqual([p["id"] for p in data["items"]], [p.id for p in expected])
            for row in data["sections"]:
                self.assertEqual(row["total"], self.cat.search(q, stock=True, section=row["section"])[1])
        for query in ("q=x&q=y", "unknown=x", "q=" + "x" * 201):
            self.request("/api/v1/suggestions", query, status=400)

    def test_remaining_route_callouts_and_detail_links_follow_legacy(self):
        self.seed_list()
        data = self.request(query="q=cosrx&tienda=b.cl")
        self.assertEqual(data["category_counts"], self.request(query="q=cosrx")["category_counts"])
        self.assertEqual(data["related_counts"]["packs"], self.cat.search("cosrx", stock=True, packs=True)[1])
        self.assertEqual(data["related_counts"]["other_section"], self.cat.search("cosrx", stock=True, section="dermocosmetica")[1])
        self.assertEqual(data["section_product_count"], self.cat.section_counts["asiatica"])
        self.assertEqual(self.request(query="packs=1&q=cosrx")["related_counts"], {"packs": 0, "other_section": 0})
        derm = next(p for p in self.cat.products if p.section == "dermocosmetica" and not p.is_pack)
        detail = self.detail(derm.id)
        html = server.product(self.cat, derm.id)[1]
        from html import escape
        for link in detail["search_elsewhere"]:
            self.assertIn(escape(link["url"]), html)
        self.assertTrue(detail["search_elsewhere"])
        self.assertEqual([(v["name"], v["url"].split("=")[0]) for v in detail["videos"]], [("YouTube", "https://www.youtube.com/results?search_query"), ("TikTok", "https://www.tiktok.com/search?q")])
        self.assertNotIn(" ", detail["videos"][0]["url"])
        self.assertIsNone(detail["videos"][0]["mobile"])  # YouTube sí abre su app con una búsqueda
        for brand, tag in (("La Roche-Posay", "larocheposay"), ("Avène", "avene"), ("Mary & May", "marymay"), ("VT", None), ("Rude", None), ("", None), (None, None)):
            self.assertEqual(api.tiktok_tag(brand), tag)
        pack = next(p for p in self.cat.products if p.section == "dermocosmetica" and p.is_pack)
        self.assertEqual(self.detail(pack.id)["search_elsewhere"], [])
        asian = next(p for p in self.cat.products if len(p.offers) == 2)
        asian.offers[0].price = 1000
        self.assertTrue(self.detail(asian.id)["price_spread_warning"])
        data = self.request("/api/v1/site")
        self.assertEqual(len({ev["slug"] for ev in data["events"]}), len(data["events"]))
        self.assertEqual(data["events"], [api.event_for(ev["slug"]) for ev in data["events"]])

    def test_repeated_filters_search_sort_and_facets_preserve_catalog_behavior(self):
        self.seed_list()
        query = "q=cosrx&tienda=a.cl&tienda=b.cl&tipo=esencia&tipo=limpiador&orden=precio_asc&min=10000&max=25000"
        filters = dict(stock=True, stores=["a.cl", "b.cl"], kinds=["esencia", "limpiador"], pmin=10000, pmax=25000)
        data = self.assert_parity(query, "/explorar", filters, q="cosrx", sort="precio_asc")
        self.assertEqual(data["total"], 2)
        self.assertEqual([p["display_price"]["amount"] for p in data["items"]], [15000, 19000])
        p = next(p for p in self.cat.products if p.kind == "esencia")
        # Repetición OR en cada faceta; se mantiene la intersección entre facetas.
        p.skin[:] = ["Piel seca"]
        p.actives[:] = ["niacinamida"]
        query = "piel=Piel+seca&piel=Piel+sensible&ing=niacinamida&ing=retinol"
        data = self.assert_parity(query, "/explorar", dict(stock=True,
                                  skins=["Piel seca", "Piel sensible"], actives=["niacinamida", "retinol"]))
        self.assertEqual([x["id"] for x in data["items"]], [p.id])

    def test_pagination_has_no_duplicates_and_total_is_not_page_length(self):
        save(self.db, "a.cl", [item(i, f"Fixture Serum Variante{i} 50ml") for i in range(PAGE_SIZE + 3)])
        self.build()
        seen = []
        for page, size in [(1, PAGE_SIZE), (2, 3), (3, 0)]:
            with self.subTest(page=page):
                data = self.assert_parity(f"orden=nombre&pagina={page}", "/explorar",
                                         {"stock": True}, sort="nombre", page=page)
                self.assertEqual((data["page"], data["page_size"], data["pages"]), (page, PAGE_SIZE, 2))
                self.assertEqual(data["total"], PAGE_SIZE + 3)
                self.assertEqual(len(data["items"]), size)
                seen.extend(p["id"] for p in data["items"])
        self.assertEqual(len(set(seen)), PAGE_SIZE + 3)

    def test_detail_history_low_needs_enough_history_and_is_marked_current(self):
        save(self.db, "a.cl", [item(1, "Snail Essence 100ml", 20000)])
        self.build()
        pid = self.cat.products[0].id
        fresh = self.detail(pid)
        self.assertIsNone(fresh["history_low"])  # recién leído: no hay historial para afirmar un mínimo
        self.assertRegex(fresh["tracked_since"], r"^\d{4}-\d{2}-\d{2}$")
        self.db.execute("UPDATE price SET ts = '2026-09-01T15:00:00+00:00'")  # el mismo precio, visto hace meses
        self.db.commit()
        self.cat = Catalog(self.db)
        low = self.detail(pid)["history_low"]
        self.assertEqual((low["price"]["amount"], low["store"], low["since_day"][:7], low["current"]), (20000, "a.cl", "2026-09", True))

    def test_week_summary_counts_net_changes_and_highlights_real_drops(self):
        from datetime import datetime, timedelta, timezone
        ago = lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        titles = {"sokobox.cl": ["Snail Essence 100ml", "Rice Toner 150ml", "Honey Serum 30ml", "Daily Cream 50ml", "Silk Balm 20ml [VENCIMIENTO PRÓXIMO]", "Green Foam 150ml"],
                  "moonbow.cl": ["Aloe Gel 100ml"]}
        for store, names in titles.items():
            save(self.db, store, [item(n, title, 20000) for n, title in enumerate(names)])
        self.db.execute("UPDATE price SET ts = ?", (ago(60),))
        self.db.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('scraped:sokobox.cl', ?)", (ago(0),))
        def change(title, days, price):
            lid = self.db.execute("SELECT id FROM listing WHERE title = ?", (title,)).fetchone()[0]
            self.db.execute("INSERT INTO price(listing_id, ts, price, available) VALUES (?, ?, ?, 1)", (lid, ago(days), price))
        week = lambda: self.request("/api/v1/site")["home"]["week"]
        self.build()
        self.assertIsNone(week())  # nada cambió: la sección no aparece
        change("Snail Essence 100ml", 2, 15000)
        change("Rice Toner 150ml", 3, 17000)
        change("Honey Serum 30ml", 1, 25000)
        change("Daily Cream 50ml", 4, 10000), change("Daily Cream 50ml", 1, 20000)  # bajó y volvió: no cuenta
        change("Silk Balm 20ml [VENCIMIENTO PRÓXIMO]", 1, 5000)  # cuenta como baja, pero no se destaca
        change("Green Foam 150ml", 20, 12000)  # bajó antes de esta semana
        change("Aloe Gel 100ml", 1, 19500)  # baja menor: cuenta, no se destaca
        self.build()
        data = week()
        self.assertEqual((data["down"], data["up"]), (4, 1))
        self.assertEqual([s["count"] for s in data["stores"]], [3, 1])
        self.assertEqual([(h["store"], h["count"], h["percent"], h["before"]["amount"], h["price"]["amount"]) for h in data["highlights"]],
                         [("sokobox.cl", 2, 25, 20000, 15000)])

    def test_detail_timing_compares_with_the_usual_price_of_stores_we_have_followed(self):
        from datetime import datetime, timedelta, timezone
        ago = lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        save(self.db, "a.cl", [item(1, "Snail Essence 100ml", 20000)])
        self.db.execute("UPDATE price SET ts = ?", (ago(20),))
        def timing():
            self.db.commit()
            self.cat = Catalog(self.db)
            t = self.detail(self.cat.products[0].id)["timing"]
            return t and (t["verdict"], t["usual_price"]["amount"], t["percent"])
        self.assertIsNone(timing())  # 20 días de historial no bastan
        self.db.execute("UPDATE price SET ts = ?", (ago(60),))
        self.assertEqual(timing(), ("habitual", 20000, 0))
        lid = self.db.execute("SELECT id FROM listing").fetchone()[0]
        change = lambda days, price, stock=1: self.db.execute("INSERT INTO price(listing_id, ts, price, available) VALUES (?, ?, ?, ?)", (lid, ago(days), price, stock))
        change(5, 16000)
        self.assertEqual(timing(), ("minimo", 20000, -20))
        change(2, 24000)
        self.assertEqual(timing(), ("alto", 20000, 20))
        change(1, 18000)
        self.assertEqual(timing(), ("bajo", 20000, -10))  # barato, pero hace 5 días costó 16.000
        save(self.db, "b.cl", [item(1, "Snail Essence 100ml", 12000)])
        self.assertIsNone(timing())  # el mejor precio es de una tienda recién agregada: no sabemos si bajó
        self.db.execute("DELETE FROM price WHERE listing_id != ?", (lid,))
        change(0, 18000, 0)
        self.assertIsNone(timing())  # sin stock no hay veredicto

    def test_minis_gifts_new_and_back_in_stock(self):
        from datetime import datetime, timedelta, timezone
        ago = lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        save(self.db, "sokobox.cl", [item(1, "Snail Essence 100ml"), item(2, "Mini Snail Cream 10ml"), item(3, "Snail Gift Set"), item(4, "Set de Brochas"),
                                     item(5, "Calming Mist 50ml"), item(6, "Rice Toner 150ml"), item(7, "Lotion One Day Gap 80ml")])
        lid = {t: i for i, t in self.db.execute("SELECT id, title FROM listing")}
        self.db.execute("UPDATE price SET ts = ?", (ago(60),))
        self.db.execute("UPDATE price SET ts = ? WHERE listing_id = ?", (ago(5), lid["Rice Toner 150ml"]))
        change = lambda title, days, stock: self.db.execute("INSERT INTO price(listing_id, ts, price, available) VALUES (?, ?, 20000, ?)", (lid[title], ago(days), stock))
        change("Calming Mist 50ml", 20, 0), change("Calming Mist 50ml", 4, 1)
        change("Lotion One Day Gap 80ml", 5, 0), change("Lotion One Day Gap 80ml", 4, 1)  # un día sin stock no es noticia
        save(self.db, "arumi.cl", [item(1, "Tienda Nueva Serum 30ml")])  # tienda recién agregada: su catálogo no es novedad
        self.db.commit()
        self.cat = Catalog(self.db)
        names = lambda query: sorted(p["name"] for p in self.request(query=query + "&packs=todos")["items"])
        self.assertEqual([len(names(q)) for q in ("mini=1", "regalo=1", "nuevo=1", "volvio=1")], [1, 1, 1, 1], [names(q) for q in ("mini=1", "regalo=1", "nuevo=1", "volvio=1")])
        self.assertIn("Snail Cream", names("mini=1")[0])
        self.assertIn("Gift", names("regalo=1")[0])
        self.assertIn("Rice Toner", names("nuevo=1")[0])
        self.assertIn("Calming Mist", names("volvio=1")[0])
        self.assertTrue(self.request(query="volvio=1")["items"][0]["back_since"])
        self.assertEqual(sum(self.request(query="mini=1&packs=todos")["category_counts"].values()), 1)
        for query in ("nuevo=x", "packs=x", "mini=todos"):
            self.request(query=query, status=400)

    def test_routine_respects_skin_budget_and_choices(self):
        skin = lambda text: {"description": f"Producto para {text}."}
        rows = [("Green Foam Cleanser 150ml", 10000, "piel seca"), ("Milky Foam Cleanser 150ml", 14000, "piel seca"),
                ("Rice Toner 150ml", 9000, "piel seca"), ("Honey Serum 30ml", 12000, "todo tipo de piel"), ("Retinol Serum 30ml", 1000, "piel seca"),
                ("Barrier Cream 50ml", 11000, "piel seca"), ("Tiny Cream 10ml", 500, "piel seca"), ("Eye Cream 50ml", 600, "piel seca"),
                ("Oil Control Cream 50ml", 700, "piel grasa"), ("Daily Sunscreen 50ml", 13000, "piel seca")]
        save(self.db, "sokobox.cl", [{**item(n, title, price), **skin(text)} for n, (title, price, text) in enumerate(rows, 1)])
        self.build()
        def plan(query, status=200):
            data = self.request("/api/v1/routine", query, status=status)
            return data if status != 200 else (data, {s["slug"]: s["choice"] and s["choice"]["product"]["name"] for s in data["steps"]})
        data, names = plan("piel=seca&presupuesto=60000")
        self.assertEqual([names[k] for k in ("limpiador", "tonico", "serum", "crema", "solar")],
                         ["Green Foam Cleanser", "Rice Toner", "Honey Serum", "Barrier Cream", "Daily Sunscreen"])
        self.assertEqual(data["total"]["amount"], 55000)
        self.assertFalse(next(s for s in data["steps"] if s["slug"] == "serum")["choice"]["skin_named"])  # solo dice "todo tipo de piel"
        # si no alcanza para todo, se deja fuera primero el tónico y después el sérum; nunca se pasa del presupuesto
        self.assertEqual([k for k, v in plan("piel=seca&presupuesto=46000")[1].items() if not v], ["tonico"])
        self.assertEqual([k for k, v in plan("piel=seca&presupuesto=34000")[1].items() if not v], ["tonico", "serum"])
        self.assertEqual(plan("piel=seca&presupuesto=1")[0]["total"]["amount"], 0)
        # lo que elige la persona se respeta
        other = next(p.id for p in self.cat.products if p.name.startswith("Milky"))
        data, names = plan(f"piel=seca&presupuesto=60000&producto={other}")
        self.assertEqual((names["limpiador"], data["total"]["amount"]), ("Milky Foam Cleanser", 59000))
        self.assertEqual(plan("")[0]["steps"], [])
        for query in ("piel=azul", "piel=seca&presupuesto=0", "piel=seca&presupuesto=x", "q=x", "&".join(["producto=a"] * 6)):
            plan(query, 400)

    def test_cover_numbers_match_the_listings_it_links(self):
        save(self.db, "sokobox.cl", [item(1, "Juicy Lip Tint 5g"), item(2, "Glow Cushion 15g"), item(3, "Silk Shampoo 300ml"), item(4, "Silk Conditioner 300ml"),
                                     item(5, "Hair Wax Stick 16g"), {**item(6, "Velvet Lip Tint 5g"), "available": 0}])
        self.build()
        self.assertEqual([k["name"] for k in self.request("/api/v1/cover", "cat=cabello")["kinds"]][-1], "producto para el cabello")
        for group in ("maquillaje", "cabello", "facial"):
            data = self.request("/api/v1/cover", f"cat={group}")
            for kind in data["kinds"]:
                self.assertEqual(kind["count"], self.cat.search(kinds=[kind["name"]], stock=True)[1], kind["name"])
            for brand in data["brands"]:
                self.assertEqual(brand["count"], self.cat.search(brand=brand["slug"], group=group, stock=True)[1])
        self.request("/api/v1/cover", "cat=otra", status=400)

    def test_detail_alias_returns_canonical_id_without_redirect(self):
        save(self.db, "a.cl", [item(1, "Snail Essence 100ml")])
        self.build()
        pid = self.cat.products[0].id
        old = "0123456789"
        self.db.execute("INSERT INTO product_alias VALUES(?,?,?)", (old, pid, "2026-10-01T00:00:00+00:00"))
        self.db.commit()
        self.cat = Catalog(self.db)
        canonical = self.request(f"/api/v1/products/{pid}")
        alias = self.request(f"/api/v1/products/{old}")
        self.assertEqual((alias["requested_id"], alias["canonical_id"]), (old, pid))
        self.assertEqual(canonical["canonical_id"], pid)
        self.assertEqual(alias["product"], canonical["product"])
        self.assertEqual(alias["product"]["path"], f"/p/{pid}")
        history = self.request(f"/api/v1/products/{old}/history")
        self.assertEqual((history["requested_id"], history["canonical_id"]), (old, pid))
        self.assertEqual(history["stores"], self.request(f"/api/v1/products/{pid}/history")["stores"])
        self.assertEqual(server.route(f"/p/{old}", {})[3]["Location"], f"/p/{pid}")

    def test_deals_follow_own_history_and_selected_store_not_strikethrough(self):
        save(self.db, "a.cl", [item(1, "Snail Essence 100ml", 20000)])
        save(self.db, "b.cl", [{**item(2, "Snail Essence 100ml", 18000), "compare_at": 50000}])
        old = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat(timespec="seconds")
        self.db.execute("UPDATE price SET ts=?", (old,))
        save(self.db, "a.cl", [item(1, "Snail Essence 100ml", 15000)])
        self.build()
        data = self.assert_parity("oferta=1&multi=1", "/explorar", dict(stock=True, deals=True, multi=True))
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["facets"]["tienda"], {"a.cl": 1})
        for store, total in [("a.cl", 1), ("b.cl", 0)]:
            with self.subTest(store=store):
                data = self.assert_parity(f"oferta=1&tienda={store}", "/explorar",
                                          dict(stock=True, deals=True, stores=[store]))
                self.assertEqual(data["total"], total)

    def test_clp_usd_cents_and_estimate_do_not_mix_best_prices(self):
        self.db.execute("INSERT INTO fx VALUES('2026-10-01', 958.42)")
        save(self.db, "a.cl", [item(1, "Snail Essence 100ml", 20000)])
        save(self.db, "foreign.invalid", [item(2, "Snail Essence 100ml", 1732, currency="USD"),
                                           item(3, "Foreign Only Toner 250ml", 1732, currency="USD")])
        self.build()
        mixed = next(p for p in self.cat.products if p.domestic)
        foreign = next(p for p in self.cat.products if not p.domestic)
        data = self.detail(mixed.id)
        self.assertEqual(data["domestic_offers"][0]["price"], {"amount": 20000, "currency": "CLP", "decimals": 0})
        self.assertEqual(data["international_offers"][0]["price"], {"amount": 1732, "currency": "USD", "decimals": 2})
        self.assertEqual(data["international_offers"][0]["estimate"], {"amount": 19754, "currency": "CLP", "decimals": 0})
        self.assertEqual(data["best_store_ids"], ["a.cl"])
        self.assertTrue(data["display_price_confirmed"])
        abroad = self.detail(foreign.id)
        self.assertTrue(abroad["display_is_estimate"])
        self.assertTrue(abroad["display_price_confirmed"])
        self.assertEqual(abroad["display_price"]["amount"], 19754)
        self.assertEqual(abroad["best_store_ids"], [])
        self.assertEqual(abroad["primary_offer_store_ids"], ["foreign.invalid"])
        self.assertEqual(abroad["card_prefix"], "Estimado")
        self.assertIn("Solo en el extranjero", abroad["card_meta"])
        meta = self.request()
        self.assertEqual(meta["exchange_rate"], {"usd_clp": 958.42, "date": "2026-10-01"})
        self.assertTrue(meta["estimate_includes_vat"])
        self.assertFalse(meta["estimate_includes_shipping"])
        self.db.execute("DELETE FROM fx")
        self.build()
        no_fx = self.detail(foreign.id)
        self.assertIsNone(no_fx["display_price"])
        self.assertFalse(no_fx["display_is_estimate"])
        self.assertIsNone(no_fx["international_offers"][0]["estimate"])
        self.assertEqual(no_fx["international_offers"][0]["price"]["amount"], 1732)
        self.assertIn(foreign.id, [p["id"] for p in self.request()["items"]])

    def test_unconfirmed_states_never_win_even_when_cheaper(self):
        title = "Snail Essence 100ml"
        for store, price in [("valid.cl", 20000), ("tie.cl", 20000), ("stale.cl", 10000),
                             ("gone.cl", 11000), ("suspect.cl", 50)]:
            save(self.db, store, [item(1, title, price)], seen_at="2026-10-01T00:00:00+00:00")
        save(self.db, "gone.cl", [item(2, "Other Cleanser 150ml")], seen_at="2026-10-02T00:00:00+00:00")
        for store in ("valid.cl", "tie.cl", "gone.cl", "suspect.cl", "stale.cl"):
            ts = "2026-10-01T00:00:00+00:00" if store == "stale.cl" else "2026-10-02T00:00:00+00:00"
            self.db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", ("scraped:" + store, ts))
        self.db.execute("INSERT INTO meta VALUES('run:done','2026-10-02T00:00:00+00:00')")
        self.build()
        p = next(p for p in self.cat.products if "Snail" in p.name)
        data = self.detail(p.id)
        offers = {o["store"]: o for o in data["domestic_offers"]}
        for store, state, label in [("stale.cl", "stale", "Sin conexión"),
                                    ("gone.cl", "missing", "No aparece en la tienda"),
                                    ("suspect.cl", "suspect", "Precio por confirmar")]:
            with self.subTest(store=store):
                self.assertEqual((offers[store]["status"], offers[store]["status_label"]), (state, label))
                self.assertFalse(offers[store]["available"])
                self.assertNotIn(store, data["best_store_ids"])
        self.assertEqual(data["best_store_ids"], ["tie.cl", "valid.cl"])
        self.assertEqual(data["primary_offer_store_ids"], ["tie.cl", "valid.cl"])
        self.assertEqual(data["card_prefix"], "desde")
        self.assertIn("100 ml", data["card_meta"])
        self.assertIn("en 5 tiendas", data["card_meta"])
        self.assertEqual(data["display_price"]["amount"], 20000)
        self.db.execute("UPDATE price SET available=0 WHERE listing_id IN (SELECT id FROM listing WHERE store IN ('valid.cl','tie.cl'))")
        self.build()
        unconfirmed = self.detail(p.id)
        self.assertEqual(unconfirmed["best_store_ids"], [])
        self.assertEqual(len(unconfirmed["primary_offer_store_ids"]), 1)
        self.assertFalse(unconfirmed["display_price_confirmed"])
        self.assertNotIn(p.id, [x["id"] for x in self.request()["items"]])

    def test_conditional_card_offer_is_separate_and_not_used_by_price_filter(self):
        save(self.db, "a.cl", [item(1, "Snail Essence 100ml", 25000, card_price=9000, card_name="Tarjeta fixture")])
        save(self.db, "b.cl", [item(2, "Snail Essence 100ml", 20000)])
        self.build()
        data = self.detail(self.cat.products[0].id)
        self.assertEqual(data["best_store_ids"], ["b.cl"])
        self.assertEqual(data["display_price"]["amount"], 20000)
        self.assertEqual(data["card_offers"][0]["normal_price"], {"amount": 25000, "currency": "CLP", "decimals": 0})
        self.assertEqual([(o["store"], o["price"]["amount"], o["card_name"]) for o in data["card_offers"]],
                         [("a.cl", 9000, "Tarjeta fixture")])
        self.assertEqual({o["store"]: o["price"]["amount"] for o in data["domestic_offers"]}, {"a.cl": 25000, "b.cl": 20000})
        self.assertEqual(self.request(query="max=10000")["total"], 0)

    def test_pack_links_keep_pack_sizes_and_unit_quantities(self):
        save(self.db, "a.cl", [
            item(1, "Pine Calming Cica Cleanser 150ml", vendor="Round Lab"),
            item(2, "Pine Calming Cica Toner 250ml", vendor="Round Lab"),
            item(3, "Pine Calming Cica Trial Kit", vendor="Round Lab",
                 description="Rutina mini. Incluye: Pine Calming Cica Cleanser 30ml Pine Calming Cica Toner 20 ml."),
            item(4, "Pine Calming Cica Cleanser 150ml 2-Pack", 35000, vendor="Round Lab"),
        ])
        self.build()
        cleanser = next(p for p in self.cat.products if not p.is_pack and "Cleanser" in p.name)
        toner = next(p for p in self.cat.products if not p.is_pack and "Toner" in p.name)
        kit = next(p for p in self.cat.products if "Trial Kit" in p.name)
        twin = next(p for p in self.cat.products if p.is_pack and p.id != kit.id)
        data = self.detail(kit.id)
        self.assertTrue(data["small_format"])
        self.assertTrue(data["pack_size_warning"])
        # Incluso sin la palabra mini, el tamaño del pack exige el mismo aviso.
        kit.small_format = False
        self.assertTrue(self.detail(kit.id)["pack_size_warning"])
        self.assertFalse(self.detail(twin.id)["pack_size_warning"])
        self.assertEqual({x["product_id"]: x["pack_size"] for x in data["includes"]}, {cleanser.id: "30 ml", toner.id: "20 ml"})
        self.assertEqual({x["product_id"]: x["size"] for x in data["contents"]}, {cleanser.id: "30 ml", toner.id: "20 ml"})
        self.assertEqual([(x["product_id"], x["quantity"]) for x in self.detail(twin.id)["includes"]], [(cleanser.id, 2)])
        single = self.detail(cleanser.id)
        self.assertEqual(single["size"], "150 ml")
        self.assertEqual({x["product_id"]: x["quantity"] for x in single["included_in"]}, {kit.id: 1, twin.id: 2})
        self.assertEqual(single["domestic_store_count"], 1)

    def test_history_uses_own_source_raw_utc_and_readonly_without_writes(self):
        save(self.db, "a.cl", [item(1, "Snail Essence 100ml")])
        save(self.db, "b.cl", [item(2, "Snail Essence 100ml", 22000)])
        self.db.execute("DELETE FROM price")
        ids = dict(self.db.execute("SELECT store,id FROM listing"))
        observations = [("2026-10-01T02:00:00+00:00", 21000, 1),
                        ("2026-10-01T02:00:00+00:00", 21000, 0),
                        ("2026-10-02T02:00:00+00:00", 20000, 1)]
        self.db.executemany("INSERT INTO price VALUES(?,?,?,NULL,?)", [(ids["a.cl"], *row) for row in observations])
        self.db.execute("INSERT INTO price VALUES(?, '2026-10-03T02:00:00+00:00', 22000, NULL, 1)", (ids["b.cl"],))
        self.build()
        pid = self.cat.products[0].id
        before = self.path.read_bytes()
        dump = list(self.db.iterdump())
        original_connect = sqlite3.connect
        opened = []

        def readonly(database, *args, **kwargs):
            self.assertEqual(database, self.path.resolve().as_uri() + "?mode=ro")
            self.assertTrue(kwargs.get("uri"))
            con = original_connect(database, *args, **kwargs)
            opened.append(con)
            with self.assertRaises(sqlite3.OperationalError):
                con.execute("CREATE TABLE forbidden_write(x)")
            return con

        with patch.object(api.sqlite3, "connect", side_effect=readonly), \
             patch("db.connect", side_effect=AssertionError("No migrations during API reads")):
            self.request()
            self.detail(pid)
            pages = [self.request(f"/api/v1/products/{pid}/history", f"pagina={n}&limite=2") for n in (1, 2, 3)]
        for con in opened:
            con.close()
        gathered = []
        for page, data in enumerate(pages, 1):
            self.assertEqual((data["page"], data["limit"], data["canonical_id"]), (page, 2, pid))
            stores = {x["store"]: x for x in data["stores"]}
            self.assertEqual(stores["a.cl"]["total"], 3)
            self.assertEqual(stores["b.cl"]["total"], 1)
            self.assertEqual(len(stores["b.cl"]["observations"]), 1 if page == 1 else 0)
            gathered.extend(stores["a.cl"]["observations"])
        self.assertEqual([(x["captured_at"], x["price"]["amount"], x["available"]) for x in gathered], observations)
        for x in gathered:
            self.assertEqual(datetime.fromisoformat(x["captured_at"]).utcoffset(), timezone.utc.utcoffset(None))
            self.assertEqual((x["price"]["currency"], x["price"]["decimals"]), ("CLP", 0))
        self.assertEqual(list(self.db.iterdump()), dump)
        self.assertEqual(self.path.read_bytes(), before)

    def test_malformed_queries_and_unknown_routes_return_json_errors(self):
        self.seed_list()
        bad = ["unknown=1", "pagina=0", "pagina=-1", "pagina=1.5", "pagina=100001", "pagina=%D9%A1",
               "pagina=1&pagina=2", "min=abc", "min=25000&max=100", "max=1000000001",
               "sinstock=true", "multi=2", "oferta=yes", "packs=2", "seccion=otra", "orden=otro",
               "cat=otra", "evento=no-existe", "q=" + "a" * 201, "&".join(["tienda=a.cl"] * 21)]
        for query in bad:
            with self.subTest(query=query):
                self.request(query=query, status=400)
        pid = self.cat.products[0].id
        self.request(f"/api/v1/products/{pid}", "q=x", status=400)
        for query in ("limite=0", "limite=1001", "limite=x", "pagina=0", "limite=1&limite=2", "q=x"):
            with self.subTest(history=query):
                self.request(f"/api/v1/products/{pid}/history", query, status=400)
        for path in ("/api", "/api/v2/products", "/api/v1/nope", "/api/v1/products/nope",
                     "/api/v1/products/fffffffffe", f"/api/v1/products/{pid}/other",
                     f"/api/v1/products/{pid}/history/extra"):
            with self.subTest(path=path):
                self.request(path, status=404)
        self.assertEqual(self.request(query="q=")["total"], 2)

    def test_executable_urls_are_sanitized_in_list_detail_and_cards(self):
        save(self.db, "a.cl", [{**item(1, "Snail Essence 100ml", card_price=10000, card_name="Fixture"),
                               "url": "javascript:alert(1)", "image": "javascript:alert(2)",
                               "images": json.dumps(["javascript:alert(2)", "https://images.invalid/safe.jpg"])}])
        save(self.db, "foreign.invalid", [{**item(2, "Snail Essence 100ml", 1732, currency="USD"), "url": "javascript:alert(3)"}])
        self.build()
        listed = self.request()["items"][0]
        data = self.detail(listed["id"])
        self.assertIsNone(listed["image"])
        self.assertIsNone(data["domestic_offers"][0]["url"])
        self.assertIsNone(data["international_offers"][0]["url"])
        self.assertIsNone(data["card_offers"][0]["url"])
        self.assertEqual(data["images"], ["https://images.invalid/safe.jpg"])
        self.assertNotRegex(json.dumps([listed, data]), re.compile(r"javascript:", re.I))

    def http_get(self, target):
        # BaseHTTPRequestHandler completo, con una conexión de memoria sin sockets.
        connection = Mock()
        connection.makefile.return_value = io.BytesIO(
            f"GET {target} HTTP/1.0\r\nHost: fixture.invalid\r\n\r\n".encode("ascii"))
        chunks = []
        connection.sendall.side_effect = chunks.append
        server.Handler(connection, ("127.0.0.1", 12345), Mock())
        headers, body = b"".join(chunks).split(b"\r\n\r\n", 1)
        lines = headers.decode("ascii").split("\r\n")
        status = int(lines[0].split()[1])
        headers = dict(line.split(": ", 1) for line in lines[1:])
        self.assertEqual(headers["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual(int(headers["Content-Length"]), len(body))
        self.assertEqual(headers["Cache-Control"], "no-cache")
        for name, value in server.SECURITY_HEADERS.items():
            self.assertEqual(headers[name], value)
        return status, json.loads(body)

    def test_http_handler_preserves_blank_values_and_repeated_filters(self):
        self.seed_list()
        status, data = self.http_get("/api/v1/products?tienda=a.cl&tienda=b.cl")
        self.assertEqual(status, 200)
        self.assertEqual(data, self.request(query="tienda=a.cl&tienda=b.cl"))
        for query in ("q=&q=snail", "unknown=", "pagina=&pagina=1"):
            with self.subTest(query=query):
                status, data = self.http_get("/api/v1/products?" + query)
                self.assertEqual(status, 400)
                self.assertEqual(data["error"]["code"], "invalid_parameters")

    def test_http_handler_bounds_url_and_field_count_before_catalog_access(self):
        with patch.object(server, "get_catalog", side_effect=AssertionError("Rejected requests must not open catalog")):
            for target, expected_status, code in [
                ("/api/v1/products?q=" + "x" * 8192, 414, "uri_too_long"),
                ("/api/v1/products?" + "&".join(["tienda=a.cl"] * 81), 400, "invalid_parameters"),
            ]:
                with self.subTest(status=expected_status):
                    status, data = self.http_get(target)
                    self.assertEqual(status, expected_status)
                    self.assertEqual(data["error"]["code"], code)

    def test_http_handler_internal_failure_is_generic_json(self):
        with patch.object(server, "get_catalog", side_effect=RuntimeError("private fixture diagnostic")), \
             patch.object(server.traceback, "print_exc"):
            status, data = self.http_get("/api/v1/products")
        self.assertEqual(status, 500)
        self.assertEqual(data, {"version": 1, "error": {"code": "internal_error", "message": "Error interno"}})
        self.assertNotIn("private fixture diagnostic", json.dumps(data))
