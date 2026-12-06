# SEO

## Hecho (2026-10-02)
Todo sale de `server.py`: `head_meta()` arma el `<head>` y cada página le pasa lo suyo.
- **Meta description, canonical, Open Graph y `twitter:card`** en cada página. La descripción se recorta a ~158 caracteres (`clip()`) y `og:image` es la foto del producto.
- **URL absolutas:** salen de `YUMORI_URL` (**definirla al publicar**, ej. `https://yumori.cl`). Sin ella se usa el Host de la solicitud (`REQ.base`, por hilo), que en local es `http://127.0.0.1:8000`.
- **Títulos con intención de búsqueda:**
  - producto: "Marca Nombre [variante] Tamaño: precio en Chile · Yumori" (`full_name()`);
  - marca y categoría: "X: precios en Chile · Yumori".
- **Qué se indexa:** inicio, `/explorar` y `/packs` sin filtros, por marca, por categoría y su paginación, los productos, `/marcas`, `/tiendas` y las páginas legales.
  - Búsquedas, filtros, orden, marcas inexistentes y listados vacíos llevan `noindex, follow`: son combinaciones casi infinitas del mismo contenido, pero sus enlaces a productos sí se siguen.
  - `/favoritos` y el 404 también llevan `noindex`.
- **Dermocosmética** (2026-10-04): `/dermocosmetica` y `/dermocosmetica/packs` siguen la misma regla que `/explorar` y `/packs` (por marca, categoría y página son indexables; búsquedas, filtros, orden y vacío llevan `noindex, follow`). Sin productos no entran al sitemap.
- **`/robots.txt`** bloquea `/fragmento/` y `/favoritos`. **`/sitemap.xml`** tiene ~8.200 URL; el `lastmod` de los productos es la última revisión de precios.
- **JSON-LD** (`ld_json()`, escapa `<`; la CSP no lo bloquea porque no se ejecuta):
  - `WebSite` en el inicio;
  - `Product` y `BreadcrumbList` en cada producto;
  - `AggregateOffer` (CLP, mínimo, máximo, cantidad) **solo con tiendas chilenas con stock confirmado**: nunca la estimación del extranjero ni una oferta sin conexión o que ya no aparece en la tienda;
  - **sin `aggregateRating`, a propósito:** las notas son de las tiendas y Google no admite reseñas tomadas de otros sitios.
- **Nombres repetidos (`Product.variant`):** 1.050 productos, sobre todo tonos de maquillaje ("Ink Velvet" en 30 tonos), se llamaban igual en el sitio y para Google.
  - Si dos productos comparten marca, nombre, tamaño, mini y pack, cada uno muestra la variante de la tienda que da el nombre ("001 Good Brick"; "Default Title" se ignora).
  - Se ve en la card, las sugerencias, el subtítulo, el título y la descripción.
  - Quedan 16 repetidos: el mismo producto partido en dos grupos por el matching (ej. Dynasty Cream 100 ml). Es un tema de matching, no de SEO.
- `tests/test_compliance.py` permite `<link rel="canonical">` absoluto: es del propio sitio y no carga nada de terceros.

## Next.js (2026-10-17)
Producción sirve Next (Caddy → `api:3000`), así que el SEO se portó ahí con las mismas reglas que Python (`frontend/lib/seo.ts`).
- **Interruptor:** `YUMORI_URL` (ej. `https://yumori.cl`, en el `.env` de la EC2; `docker-compose.yml` lo pasa a `web`). Sin ella el sitio sigue siendo piloto: `noindex`, `robots.txt` con `Disallow: /` y sitemap vacío. Con ella: indexable, `metadataBase`, canónicas absolutas, `robots.txt` con `Sitemap:`.
- **Search Console:** `GOOGLE_SITE_VERIFICATION=<token>` agrega `<meta name="google-site-verification">`.
- **Producto:** título "Marca Nombre Tamaño: precio en Chile", descripción, canónica, Open Graph/Twitter con imagen, JSON-LD `Product` (AggregateOffer solo con tiendas chilenas con stock; sin `aggregateRating`) y `BreadcrumbList`. Inicio: `WebSite`.
- **Listados** (`listingMeta`): indexables solo con `marca`, `cat` y `pagina`; el resto lleva `noindex, follow` y canónica limpia. `/favoritos`: `noindex`.
- **Sitemap** (`app/sitemap.ts`): páginas, categorías, marcas, evento vigente y todos los productos, vía `/api/v1/sitemap` (solo ids). Las páginas legales entran cuando `LEGAL_VISIBLE` sea true.

## Revisión del 2026-11-24
- Search Console: 310 páginas indexadas y 12.094 sin indexar (de ~1.800 indexadas el 2026-10-22 a ~310 desde el 2026-10-24). Avisos: "Google eligió otra canónica", noindex, 404, redirección, y Product sin `offers`/`review`/`aggregateRating` (crítico para fragmentos de producto). 15 clics en 28 días; GA: 127 usuarios del 20-oct al 16-nov.
- **Corregido:** el port a Next dejó a todos los listados por marca y categoría (~1.100 URL del sitemap) con el mismo título y descripción. `listingMeta` los nombra ahora ("COSRX: precios en Chile", "Eucerin (dermocosmética): …") y pone noindex a una marca o categoría inexistente. El aviso de cookies ya no enlaza `/cookies` mientras `LEGAL_VISIBLE` sea false (daba 404).
- **Product sin stock en Chile:** ya no se emite el JSON-LD `Product` (solo `BreadcrumbList`). Sin offers era un error crítico de Google, y un `OutOfStock` con el último precio mostraría un precio no confirmado.
- **Motivos de no indexación (Search Console, 2026-11-25):** 8.552 "Discovered – currently not indexed", 1.691 "Crawled – currently not indexed", 1.697 alternativas con canónica (filtros, `?rango=`, alias: esperado), 125 noindex (esperado), 25 "Google eligió otra canónica", 3 redirecciones y 1 404. El grueso es prioridad de rastreo (sitio nuevo, poca autoridad, respuestas de 0,7–1,8 s), no un error técnico. Revisado el 2026-12-06 (datos al 29-nov): sin cambios de fondo (309 indexadas; 8.837 descubiertas sin rastrear). El 404 es `/privacidad`, oculta a propósito (`LEGAL_VISIBLE = false`). Las 25 "otra canónica" son combinaciones `?cat=…&marca=…` de octubre. El sitemap se leyó por última vez el 19-nov.
- **Sitemap (2026-11-25):** solo productos que alguna tienda chilena aún lista (`Product.listed_in_chile`, con o sin stock y aunque esté sin conexión: ~7.300 de ~10.600), y `lastmod` por producto = día de su último cambio de precio, stock o precio tachado (`api.sitemap_products`). Se descartó "solo con stock": una tienda sin conexión marca todo sin stock, y el sitemap habría subido y bajado con cada bloqueo (p. ej. las 11 Shopify pausadas del 22-oct al 24-nov) y cada quiebre. Las fichas que salen siguen en el sitio, sin noindex. El sitemap de Python (`server.py`) no se cambió: producción sirve Next.
- **Error corregido:** el título de un listado por marca se arrastraba a otras visitas (`listingMeta` reasignaba sus parámetros); estuvo en producción unas horas del 2026-11-25 y se corrigió en el PR #31.
- **Abierto:** páginas legales ocultas con GA activo; listados vacíos siguen indexables. (`og:image` fuera de productos: resuelto el 2026-12-06.)

## Revisión del 2026-12-05 (producción, vista como Googlebot)
- **Bien:** http→https y www→raíz con 301/308; `robots.txt` con `Sitemap:`; sitemap de 7.565 URL (7.269 productos, 284 marcas, 5 categorías); títulos, descripciones y canónicas correctas en inicio, marca, dermo y producto; 404 real en un producto inexistente; iconos declarados (`/favicon.ico` da 404, menor). HTML ~27 KB con gzip; ~0,4–0,5 s de render en el servidor (`no-store` en todo, por el nonce de la CSP).
- **Hueco principal:** el filtro `?tipo=` (sérum, protector solar, tónico…) ya existe, pero lleva `noindex` y canónica a `/explorar`. Solo hay 5 categorías amplias, así que las búsquedas genéricas con volumen ("protector solar coreano", "bloqueador coreano", "sérum coreano") no tienen página que las reciba.
- **Contenido escaso:** los listados por marca muestran solo el H1 y 24 productos, sin texto propio.
- **Fuera de Google:** sin Bing Webmaster Tools ni IndexNow (Bing alimenta Copilot, DuckDuckGo y la búsqueda de ChatGPT).
- **Hecho el mismo día (1):** `/explorar?tipo=X` y `/dermocosmetica?tipo=X` son indexables con un solo tipo (y su página). Llevan título "Protector solar (belleza asiática): precios en Chile", H1 con el tipo, descripción con "bloqueador" para el protector solar y canónica propia, y entran al sitemap (45 el 2026-12-05). Con marca, categoría, otro tipo, en packs o en eventos siguen con `noindex, follow`. Un tipo con menos de `KIND_MIN` (5) productos con stock también lleva noindex y queda fuera del sitemap. La lista sale de `kinds` en `/api/v1/site` (`catalog.counts`, el mismo número que la lista).
- **Hecho (2), 2026-12-06:** la marca sola y el tipo solo (las páginas indexables, también en dermocosmética) llevan un párrafo propio bajo el H1: "Precios de COSRX con stock en 8 tiendas de Chile, desde $4.490. Revisamos los precios a diario…". Sale de `overview` en `/api/v1/products` (`Catalog.overview`, mismo `_match` que la lista): solo cuentan ofertas chilenas con stock (sin conexión, ya no listado, anómalo, estimación del extranjero y precio con tarjeta no cuentan). No se muestra con búsqueda, otros filtros, `sinstock`, packs ni eventos, porque ahí "con stock" o "desde" dejarían de ser ciertos. Pendiente posible: usar el mismo dato en la meta description (hoy genérica).
- **Hecho (3), 2026-12-06:** IndexNow tras cada publicación de la base (`publish_db.notify_indexnow`, ver [Docker en EC2](../operations/docker-ec2.md)): solo las fichas que cambiaron ese día (60 el 2026-12-05). **Bing Webmaster Tools:** registrado el 2026-12-06 importando desde Search Console (el inicio ya figuraba indexado). La importación no trajo el sitemap: `https://yumori.cl/sitemap.xml` se envió a mano el mismo día.
- **Hecho (4), 2026-12-06:** imagen para compartir por defecto (`/og.png`, 1200×630, flor de `app/icon.svg` y colores del sitio, sin cifras que envejezcan), generada una vez en el build con `next/og` (`app/og.png/route.tsx`). La usan el inicio, los listados y las páginas fijas; el producto sigue con su foto y solo sin foto cae en la de por defecto. `twitter:card` pasa a `summary_large_image`. De paso se corrigió que listados y productos perdían `og:site_name` y `og:locale`: Next mezcla `openGraph` de forma superficial, así que todos parten de `OG` en `lib/seo.ts`. No se usó el archivo `app/opengraph-image.*`: tiene prioridad sobre la configuración y podía pisar la foto de los productos.
- **Hecho (5), 2026-12-06:** URL limpias de listados ([ADR-011](../decisions/ADR-011-urls-limpias-de-listados.md)): `/marcas/cosrx`, `/tipos/protector-solar`, `/categorias/facial` y lo mismo bajo `/dermocosmetica/`, con 308 desde `?marca=`/`?tipo=`/`?cat=`. El sitemap ya no tiene URL con `?`. De paso: la paginación (`/marcas/cosrx?pagina=2`) es indexable; antes arrastraba `seccion` y `packs` y quedaba con noindex. Productos sin cambio (`/p/<id>`).
- **Prioridad propuesta:** 1) páginas por tipo indexables y en el sitemap; 2) texto con datos propios en marca y tipo (cuántos productos, tiendas, rango de precios); 3) Bing + IndexNow al publicar la base; 4) `og:image` por defecto fuera de productos; 5) URL limpias (abajo).

## Pendiente
1. ~~Al publicar: definir `YUMORI_URL` y `GOOGLE_SITE_VERIFICATION`, registrar Search Console y enviar el sitemap~~: hecho (verificado en producción el 2026-11-24).
2. ~~**URL limpias**~~: hecho el 2026-12-06 solo para listados (ADR-011); los productos siguen en `/p/<id>`.
3. ~~Redirecciones de productos que cambien de id~~: hecho el 2026-10-04 (301 con `Catalog.resolve`, ver [matching](../database/matching.md#ids-estables-alias)).
