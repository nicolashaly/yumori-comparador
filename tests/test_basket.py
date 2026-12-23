"""Combinaciones de compra: totales, despacho por zona, faltantes y empates (basket.py)."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import basket

SHIP = {
    "a.cl": dict(desde=3000, gratis=50000, donde="todo Chile"),
    "b.cl": dict(desde=2000, regiones=4000, gratis=20000, donde="la Región Metropolitana"),
    "c.cl": dict(desde=None, gratis=15000, donde="comunas seleccionadas"),
}


def product(pid, **prices):
    """Producto con sus ofertas con stock, de menor a mayor precio como en el catálogo ("a" -> "a.cl")."""
    offers = [NS(store=f"{s}.cl", price=n) for s, n in prices.items()]
    return NS(id=pid, name=pid, in_stock=sorted(offers, key=lambda o: o.price))


@patch.object(basket, "SHIPPING", SHIP)
class BasketTests(unittest.TestCase):
    def stores(self, plan):
        return {s["store"]: [p.id for p, _ in s["items"]] for s in plan["stores"]}

    def test_split_only_when_it_saves_more_than_the_extra_shipping(self):
        plans, _ = basket.plans([product("x", a=10000, b=9000), product("y", a=10000, b=11500)], "rm")
        self.assertEqual([self.stores(p) for p in plans], [{"b.cl": ["x", "y"]}])  # 20.500 y envío gratis; separar costaría 19.000 + 5.000
        plans, _ = basket.plans([product("x", a=10000, b=4000), product("y", a=10000, b=18000)], "regiones")
        self.assertEqual([self.stores(p) for p in plans], [{"a.cl": ["x", "y"]}, {"a.cl": ["y"], "b.cl": ["x"]}])
        self.assertEqual([p["total"] for p in plans], [23000, 21000])  # 20.000 + 3.000 / 14.000 + 3.000 + 4.000 (tarifa de regiones)

    def test_free_shipping_depends_on_zone(self):
        self.assertEqual(basket.delivery("b.cl", 20000, "rm"), ("gratis", 0))
        self.assertEqual(basket.delivery("b.cl", 20000, "regiones"), ("desde", 4000))
        self.assertEqual(basket.delivery("a.cl", 50000, "regiones"), ("gratis", 0))
        self.assertEqual(basket.delivery("a.cl", 49999, "rm"), ("desde", 3000))
        self.assertEqual(basket.delivery("c.cl", 99999, "rm"), ("no_informado", None))  # alcance sin aclarar: no se da por gratis
        self.assertEqual(basket.delivery("nueva.cl", 99999, "rm"), ("no_informado", None))

    def test_amount_left_for_free_shipping(self):
        self.assertEqual(basket.to_free("a.cl", 49800, "regiones"), 200)
        self.assertIsNone(basket.to_free("a.cl", 50000, "rm"))  # ya es gratis
        self.assertIsNone(basket.to_free("b.cl", 1000, "regiones"))  # solo rige en la RM
        self.assertIsNone(basket.to_free("c.cl", 1000, "rm"))  # alcance sin aclarar
        self.assertIsNone(basket.to_free("nueva.cl", 1000, "rm"))

    def test_metropolitan_only_cost_is_not_assumed_elsewhere(self):
        with patch.object(basket, "SHIPPING", {"d.cl": dict(desde=3400, regiones=None, gratis=None, donde="")}):
            self.assertEqual(basket.delivery("d.cl", 1000, "rm"), ("desde", 3400))
            self.assertEqual(basket.delivery("d.cl", 1000, "regiones"), ("no_informado", None))

    def test_unknown_shipping_is_reported_and_never_wins_as_free(self):
        plans, _ = basket.plans([product("x", a=10000, c=10500)], "rm")
        self.assertEqual(self.stores(plans[0]), {"a.cl": ["x"]})  # 13.000; c.cl solo ganaría si su despacho contara como $0
        plans, _ = basket.plans([product("x", c=9500)], "rm")
        self.assertEqual((plans[0]["total"], plans[0]["unknown_shipping"]), (9500, ["c.cl"]))

    def test_missing_and_unavailable_products(self):
        plans, unavailable = basket.plans([product("x", a=1000), product("y", b=1000), product("z", c=1000), product("agotado")], "rm")
        self.assertEqual([p.id for p in unavailable], ["agotado"])
        self.assertEqual([len(p["missing"]) for p in plans], [2, 1, 0])  # cubrir más productos vale más que el precio
        self.assertEqual(basket.plans([product("agotado")], "rm")[0], [])

    def test_ties_are_alphabetical(self):
        with patch.object(basket, "SHIPPING", {s: dict(desde=1000, gratis=None, donde="") for s in ("a.cl", "b.cl")}):
            self.assertEqual(self.stores(basket.plans([product("x", b=5000, a=5000)], "rm")[0][0]), {"a.cl": ["x"]})


if __name__ == "__main__":
    unittest.main()
