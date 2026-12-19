"""Vierose Cosmetics: parseo puro del listado `/tienda/?pag=N` (sin red ni base de datos) y el adaptador `vierose()`.

Hasta el 11-dic-2026 era WooCommerce. Desde el 12-dic su sitio es propio y la API de WooCommerce responde 410 ("Este recurso ya no
existe"). Las fichas mantienen su URL (`/producto/<slug>/`), y por eso el ext_id es la URL: los ids numéricos de WooCommerce se
migraron a la URL en db.connect() y conservan su historial. El robots.txt permite `/tienda/` con `?pag=` (veta `?orden=` y `/buscar/`).

Cada tarjeta (`article.pcard`) trae nombre, URL, imagen, precio (`<b>`, con el normal tachado en `<del>` si está rebajado) y stock por
sucursal (Curicó, Rancagua y "Envío a Región"; `li.is-in` / `li.is-out`): cuenta como disponible si alguna lo tiene, como hacía el stock
total de WooCommerce. No trae marca, SKU ni código de barras. La marca se busca en el título con los nombres del menú de marcas de la propia
tienda (viene en cada página) y, si no aparece, con `brand_from_title`. Son unas 56 páginas de 24: ~10 min con la pausa de DELAY.
"""
import html
import re
import time

from scrapers.common import ScrapeCompletion, brand_from_title
from scrapers.http import DELAY, Blocked, get, log

BASE = "https://vierosecosmetics.cl"
CARD = re.compile(r'<article class="pcard"[^>]*>(.*?)</article>', re.S)
NAME = re.compile(r'class="pcard__t"><a href="([^"]+)">([^<]+)</a>')
PRICE = re.compile(r'class="price">(.*?)</span>', re.S)
IMAGE = re.compile(r'<img src="([^"]+)"')
BRAND = re.compile(r'<a[^>]*href="/categoria-producto/marcas/[a-z0-9-]+/[a-z0-9-]+/"[^>]*>(.*?)</a>', re.S)
LAST = re.compile(r'href="/tienda/\?pag=(\d+)"')


def pesos(text):
    """"$31.990" -> 31990."""
    return int(re.sub(r"\D", "", text))


def brands(page):
    """Nombres del menú de marcas de la tienda, los más largos primero (así "Beauty of Joseon" gana a un "Joseon" suelto)."""
    names = {" ".join(html.unescape(re.sub(r"<[^>]+>", "", t)).split()) for t in BRAND.findall(page)}
    return sorted((n for n in names if n), key=len, reverse=True)


def brand_of(title, names):
    """Primera marca del menú que aparece en el título como palabra completa; si ninguna, la del final del título (brand_from_title)."""
    low = title.lower()
    return next((n for n in names if re.search(r"(?<![\w])" + re.escape(n.lower()) + r"(?![\w])", low)), None) or brand_from_title(title)


def parse_listing(page, names=None):
    """-> (ofertas, última página). Ofertas = dicts compatibles con db.save, precios en pesos. `names`: marcas del menú (si no, las de la página)."""
    names = brands(page) if names is None else names
    out = []
    for card in CARD.findall(page):
        name, price = NAME.search(card), PRICE.search(card)
        if not name or not price:
            continue
        now = re.search(r"<b>([^<]+)</b>", price.group(1))
        was = re.search(r"<del>([^<]+)</del>", price.group(1))
        if not now:
            continue
        url, title = BASE + name.group(1), " ".join(html.unescape(name.group(2)).split())
        img = IMAGE.search(card)
        price_now, price_was = pesos(now.group(1)), pesos(was.group(1)) if was else None
        out.append(dict(
            ext_id=url, sku=None, title=title, variant=None, vendor=brand_of(title, names), url=url,
            image=BASE + html.unescape(img.group(1)) if img else None,
            images=None,  # la tarjeta trae una sola foto: None conserva la galería que ya guardó WooCommerce (COALESCE en save)
            price=price_now, compare_at=price_was if price_was and price_was > price_now else None,
            available=int('<li class="is-in">' in card), currency="CLP", gtin=None, description=None,
        ))
    pages = [int(n) for n in LAST.findall(page)]
    return out, max(pages, default=1)


def vierose(domain):
    """Todas las páginas de `/tienda/`, una solicitud por página."""
    seen, missing = set(), []
    page = get(f"{BASE}/tienda/", text=True)
    names = brands(page)
    items, last = parse_listing(page, names)
    if not items:  # ni una tarjeta en la primera página: cambió el HTML
        raise RuntimeError("/tienda/ sin tarjetas de producto (¿cambió el HTML de Vierose?)")
    n = 1
    while True:
        new = [i for i in items if i["ext_id"] not in seen]
        seen.update(i["ext_id"] for i in new)
        yield from new
        n += 1
        if n > last:
            break
        time.sleep(DELAY)
        try:
            items, _ = parse_listing(get(f"{BASE}/tienda/?pag={n}", text=True), names)  # el total de páginas se toma de la primera
        except Blocked as e:  # nos pidieron parar: se corta y se guarda lo ya leído
            log(f"{domain}: {e}. Se detiene hasta la próxima corrida ({len(seen)} productos leídos)")
            return ScrapeCompletion(True)
        except Exception as e:  # una página que falla no debe perder las demás
            log(f"{domain} /tienda/?pag={n}: ERROR {e}")
            missing.append(n)
            items = []
    if missing:
        log(f"{domain}: páginas sin leer: {', '.join(map(str, missing))}")
    return ScrapeCompletion(bool(missing))
