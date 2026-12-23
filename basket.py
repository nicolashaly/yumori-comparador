"""¿Dónde conviene comprar una lista? Combina las tiendas chilenas de cada producto y suma el despacho que cada una publica.

Solo usa ofertas chilenas con stock y precio confirmado (Product.in_stock). El despacho sale de shipping.py, revisado a mano: es "desde" y
depende de la comuna, así que todo total es estimado. Un despacho que la tienda no informa nunca cuenta como $0: el total lo deja fuera y lo
dice (`unknown_shipping`), y solo para ORDENAR las opciones se le supone el más caro que conocemos en esa zona."""
from itertools import combinations

from catalog import store_name
from match import words
from shipping import SHIPPING

MAX_ITEMS = 30
MAX_STORES = 3  # con más tiendas son más pedidos que ahorro, y las combinaciones crecen rápido (18 tiendas: 987 con 3, 262.143 con todas)
ZONES = {"rm": {"todo Chile", "la Región Metropolitana", "Santiago"}, "regiones": {"todo Chile"}}  # SHIPPING[...]["donde"] que cubre cada zona


def base_cost(store, zone):
    """Despacho más barato publicado para esa zona, o None si la tienda no lo informa."""
    s = SHIPPING.get(store, {})
    return s.get("regiones", s.get("desde")) if zone == "regiones" else s.get("desde")


def delivery(store, subtotal, zone):
    """-> (estado, monto): ("gratis", 0), ("desde", monto) o ("no_informado", None). Un envío gratis cuyo alcance la tienda no aclara
    ("", "comunas seleccionadas") no se da por hecho."""
    s = SHIPPING.get(store, {})
    if s.get("gratis") and subtotal >= s["gratis"] and s["donde"] in ZONES[zone]:
        return "gratis", 0
    cost = base_cost(store, zone)
    return ("desde", cost) if cost else ("no_informado", None)


def to_free(store, subtotal, zone):
    """Cuánto falta para el envío gratis, o None si ya se alcanzó, no existe o su alcance no cubre la zona con certeza."""
    s = SHIPPING.get(store, {})
    return s["gratis"] - subtotal if s.get("gratis") and s["donde"] in ZONES[zone] and subtotal < s["gratis"] else None


def plans(products, zone):
    """-> (opciones, productos sin oferta). Una opción por cantidad de tiendas (1 a MAX_STORES), y solo si mejora a la de menos tiendas:
    cubre más productos o sale más barata. La última es la mejor.
    shortcut: dentro de una combinación cada producto va a su tienda más barata; no se prueba pagar más por uno para alcanzar un envío gratis."""
    prices, names = {}, {}
    for p in products:
        best = {}
        for o in p.in_stock:  # de menor a mayor precio: la primera de cada tienda es la más barata
            best.setdefault(o.store, o)
        if best:
            prices[p.id], names[p.id] = best, p
    stores = sorted({s for row in prices.values() for s in row}, key=lambda s: (words(store_name(s)), s))  # empates en orden alfabético
    assumed = max(filter(None, (base_cost(s, zone) for s in SHIPPING)))
    out, last = [], None
    for size in range(1, MAX_STORES + 1):
        top = None
        for combo in combinations(stores, size):
            chosen = {}
            for pid, row in prices.items():
                options = [row[s] for s in combo if s in row]
                if options:
                    chosen.setdefault((o := min(options, key=lambda o: o.price)).store, []).append((pid, o))
            if len(chosen) < size:
                continue  # una tienda sobra: es la misma opción que con menos tiendas
            subtotals = {s: sum(o.price for _, o in rows) for s, rows in chosen.items()}
            costs = {s: delivery(s, total, zone) for s, total in subtotals.items()}
            covered = sum(map(len, chosen.values()))
            rank = (-covered, sum(subtotals.values()) + sum(assumed if c is None else c for _, c in costs.values()))
            if top is None or rank < top[0]:
                top = rank, combo, chosen, subtotals, costs
        if top is None or (last is not None and top[0] >= last):
            continue
        last, combo, chosen, subtotals, costs = top
        taken = {pid for rows in chosen.values() for pid, _ in rows}
        known = sum(c or 0 for _, c in costs.values())
        out.append(dict(
            stores=[dict(store=s, items=[(names[pid], o) for pid, o in chosen[s]], subtotal=subtotals[s],
                         shipping_status=costs[s][0], shipping=costs[s][1], to_free=to_free(s, subtotals[s], zone)) for s in combo],
            products_total=sum(subtotals.values()), total=sum(subtotals.values()) + known,
            unknown_shipping=[s for s in combo if costs[s][1] is None], missing=[names[pid] for pid in prices if pid not in taken]))
    return out, [p for p in products if p.id not in prices]
