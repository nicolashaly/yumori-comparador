"""Arma tu rutina: un producto por paso según el tipo de piel que indican las tiendas y un presupuesto total.

No es consejo dermatológico y no usa nada que no esté en el catálogo: solo productos con stock en Chile cuyas tiendas mencionan ese tipo
de piel (o "todo tipo de piel"). El orden de preferencia es `score`, igual para todas las marcas y tiendas; nada patrocinado."""
import re

from match import words

SKINS = {"grasa": "Piel grasa", "seca": "Piel seca", "mixta": "Piel mixta", "sensible": "Piel sensible", "normal": "Piel normal",
         "acneica": "Piel con tendencia acneica"}
ANY_SKIN = "Todo tipo de piel"
BUDGETS = (50000, 70000, 100000, 150000)
STEPS = (("limpiador", "Limpiador", ("limpiador",)), ("tonico", "Tónico", ("tónico",)), ("serum", "Sérum", ("sérum", "ampolla", "esencia")),
         ("crema", "Crema", ("crema", "emulsión")), ("solar", "Protector solar", ("protector solar",)))
OPTIONAL = ("tonico", "serum")  # si el presupuesto no alcanza para los cinco, se dejan fuera en este orden
ALTERNATIVES = 3
# Retinoides y ácidos exfoliantes se incorporan de a poco y no se combinan a ciegas: la rutina no los propone (la página lo dice)
STRONG = {"retinol", "retinal", "AHA", "ácido salicílico (BHA)", "ácido azelaico"}
# Tampoco formatos de prueba (el mínimo es en ml o g por paso) ni lo que no cumple ese paso a diario: otra zona, tratamientos puntuales,
# microagujas, lo que está por vencer o una base con SPF en lugar del protector
MIN_NET = {"limpiador": 80, "tonico": 80, "serum": 20, "crema": 40, "solar": 18}
OTHER_USE = re.compile(r"\b(reedle|spicules?|microneedle|bb|cc|cushion|spot|localizada|vencimiento|fecha corta|peeling|mask|mascarilla|ojos?|eyes?|labios?|labial|lips?|hair|cabello|hands?|manos|foot|pies|body|cuerpo|corporal|scrub|neck|cuello)\b")


def score(p, skin):
    """Puntaje de preferencia: que las tiendas nombren esa piel (10), en cuántas tiendas hay stock (3 por tienda, tope 5) y la valoración
    (0 a 10, acercada a 4,2 cuando hay pocas reseñas para que un 5,0 con una reseña no gane)."""
    r = p.rating
    rated = min(10, max(0, ((r.rating * r.reviews + 4.2 * 10) / (r.reviews + 10) - 4) * 10)) if r and r.reviews else 0
    return 10 * (SKINS[skin] in p.skin) + 3 * min(5, len({o.store for o in p.in_stock})) + rated


def candidates(products, skin):
    """{paso: productos posibles, el preferido primero (a igual puntaje, el más barato)}."""
    out = {}
    for slug, _, kinds in STEPS:
        rows = [p for p in products if p.kind in kinds and p.in_stock and p.section == "asiatica" and not p.is_pack and not p.mini and p.net and p.net[0] >= MIN_NET[slug]
                and {SKINS[skin], ANY_SKIN} & set(p.skin) and not STRONG & set(p.actives) and not OTHER_USE.search(words(p.name))]
        out[slug] = sorted(rows, key=lambda p: (-score(p, skin), p.display_price, words(p.name)))
    return out


def best(options, steps, skin, budget):
    """La combinación de un producto por paso con mayor puntaje total dentro del presupuesto (a igual puntaje, la más barata), o None."""
    front = [(0, 0, ())]  # (precio, puntaje, productos): solo combinaciones que ninguna otra supera en las dos cosas
    for slug in steps:
        combos = sorted(((price + p.display_price, points + score(p, skin), chosen + (p,)) for price, points, chosen in front
                         for p in options[slug] if price + p.display_price <= budget), key=lambda c: (c[0], -c[1]))
        front, top = [], -1
        for combo in combos:
            if combo[1] > top:
                front.append(combo)
                top = combo[1]
    return dict(zip(steps, front[-1][2])) if front else None


def build(products, skin, budget, pinned=()):
    """[(paso, nombre, producto o None, alternativas)]. `pinned`: ids que eligió la persona; se respetan mientras sigan siendo opciones
    de su paso, aunque juntos superen el presupuesto (la página lo dice). Las alternativas que caben van primero."""
    options, pinned = candidates(products, skin), set(pinned)
    chosen = {slug: p for slug, rows in options.items() for p in rows if p.id in pinned}
    left = budget - sum(p.display_price for p in chosen.values())
    for drop in range(len(OPTIONAL) + 1):
        found = best(options, [slug for slug, *_ in STEPS if options[slug] and slug not in chosen and slug not in OPTIONAL[:drop]], skin, left)
        if found is not None:
            chosen |= found
            break
    left = budget - sum(p.display_price for p in chosen.values())
    out = []
    for slug, name, _ in STEPS:
        p = chosen.get(slug)
        room = left + (p.display_price if p else 0)
        others = sorted((x for x in options[slug] if x is not p), key=lambda x: x.display_price > room)  # estable: conserva la preferencia
        out.append((slug, name, p, others[:ALTERNATIVES]))
    return out
