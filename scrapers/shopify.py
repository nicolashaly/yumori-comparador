"""Adaptador Shopify: products.json."""
import re
import time

from scrapers.common import ScrapeCompletion, gtin, images_of, text_of
from scrapers.http import DELAY, get


OPTIONS = re.compile(r"\s*\(\s*\d+ (?:ton[oa]s?|colou?res|tama[ñn]os?|aromas?|frag[a-z]*ncias?|variantes?|formatos?|tipos?|versiones)\b[^)]*\)", re.I)


def yeppo_title(title):
    """"Ink Tint (8 Tonos)" -> "Ink Tint": cuántas opciones tiene la ficha no es parte del nombre e impedía cruzarla con otras tiendas."""
    return OPTIONS.sub("", title)


def not_cosmetic(p):
    """Yeppo vende además libros (Moondo), suplementos y artículos propios (giftcard, bolsas, "producto sorpresa"): no son cosmética."""
    kind = p["product_type"].lower()
    return (p["vendor"].lower() in {"moondo", "mind nutrition", "karunlife"} or "suplemento" in kind
            or p["vendor"].startswith("Yeppo") and kind in {"otro", "otros"})


def shopify(domain, currency="CLP", vendor=None, skip=lambda p: False, clean=str):
    """currency="USD" guarda centavos de dólar. vendor fuerza la marca en tiendas oficiales de una sola marca ("COSRX official" -> "COSRX").
    skip(producto) deja fuera lo que no es cosmética en una tienda mixta; clean(título) quita lo que la tienda le agrega al nombre."""
    page, last = 1, None
    mult = 100 if currency == "USD" else 1
    while True:
        products = get(f"https://{domain}/products.json?limit=250&page={page}", sign=True)["products"]
        if not products:
            # Solo una última página corta prueba que se leyó todo (Bom Beauty: 76 -> 58 de verdad, sin quedar parcial por el 80%).
            # Sin productos, o vacía justo tras una llena, puede ser un corte: decide la regla del 80% de db.short_read.
            return ScrapeCompletion(complete=last is not None and last < 250)
        last = len(products)
        for p in products:
            if p.get("product_type") == "FREEGIFT_HIDDEN" or skip(p):  # regalos ocultos de tiendas oficiales
                continue
            title = re.sub(r"^\s*\([^)]*Free Gift\s*\)\s*|_CPNP\b", "", clean(p["title"]), flags=re.I).strip()  # "($80+ Free Gift) X_CPNP" -> "X"
            for v in p["variants"]:
                price = round(float(v["price"]) * mult)
                was = round(float(v["compare_at_price"]) * mult) if v["compare_at_price"] else None
                yield dict(
                    ext_id=str(v["id"]),
                    sku=v["sku"] or None,
                    # products.json NO trae `barcode` (solo /products/<handle>.js, 1 request por producto). Algunas tiendas ponen el código
                    # de barras como SKU (¡Qué Coreana!: 513 de 519). Se exigen 12+ dígitos: un SKU interno de 8 dígitos (Nooki) pasa el
                    # verificador EAN-8 por azar (9 de 157) y no es un código.
                    gtin=gtin(v["sku"]) if len(v["sku"] or "") >= 12 else None,
                    title=title,
                    variant=None if v["title"] == "Default Title" else v["title"],
                    vendor=vendor or p["vendor"],
                    url=f"https://{domain}/products/{p['handle']}",
                    image=p["images"][0]["src"] if p["images"] else None,
                    price=price,
                    compare_at=was if was and was > price else None,  # un "antes" igual o menor al precio no es descuento (se veía "$24.900 tachado $24.900")
                    available=int(bool(v["available"])),
                    currency=currency,
                    description=text_of(p.get("body_html")),
                    images=images_of(i["src"] for i in p["images"]),
                )
        page += 1
        time.sleep(DELAY)
