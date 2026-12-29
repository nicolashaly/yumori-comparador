# Funciones del sitio

Se levanta con `python server.py` (http://127.0.0.1:8000). El servidor no recarga solo el código Python: hay que reiniciarlo tras editarlo. Los cambios en `static/` se ven al recargar.

## Páginas
- `/`: inicio, con el buscador, el banner de ofertas y "Mayor diferencia entre tiendas".
- `/explorar`: grilla con filtros.
- `/packs`: el mismo explorador, solo para packs.
- `/dermocosmetica` y `/dermocosmetica/packs`: el mismo explorador para la sección de dermocosmética (ver más abajo).
- `/p/<id>`: un producto.
- `/marcas` y `/tiendas`. En `/tiendas` (Next, desde el 2026-11-25), una tarjeta por tienda chilena con una franja por sección en la que vende (rosa: belleza asiática; verde: dermocosmética), cada una con su conteo con stock y su enlace, y los botones "Ver catálogo" (la sección con más productos) e "Ir a la tienda". Las internacionales van aparte, con el mismo formato: una franja lila ("N productos en Yumori · M también en Chile") y solo "Ir a la tienda", porque Explorar no filtra por tienda extranjera.
- `/favoritos`.
- `/privacidad`, `/terminos` y `/cookies`.
- Fragmentos: `/fragmento/cards` y `/fragmento/sugerencias`. Para buscadores: `/robots.txt` y `/sitemap.xml` (ver [SEO](../seo/strategy.md)).

## Diseño
- **Filosofía de UI de MangaDex** (simple, poco ruido, buscador protagonista, responsive de verdad), con identidad propia: pastel claro, blanco y beige, rosa, lavanda, durazno y verde salvia como acento.
- **Design system en `static/style.css`:** variables de color, spacing en base 4 px, radios, sombras y tipografía. Los contrastes pasan 4,5:1. El pastel es solo acento y el botón primario usa un tono más oscuro.
- **Animaciones** de 150-300 ms, siempre con `prefers-reduced-motion`.
- **No es una tienda:** no hay carrito, y el botón primario es "Ver en [tienda]".
- **Navbar:**
  - "Categorías" y "Marcas" abren menús con chips. "Marcas" muestra las 5 marcas con más productos y "Mostrar todas".
  - "Tiendas" es un enlace simple, sin ranking ni destacadas, para no mostrar preferencia.
  - "Packs" y "Dermocosmética" son enlaces simples. En móvil todo va en el menú de la hamburguesa.
  - Si algún día hay publicidad, irá marcada y nunca dentro de esos menús.
  - Con 6 enlaces, la base del buscador de la barra es 14rem (con 22rem partía la barra en dos filas entre 940 y 1100 px).
- **Inicio (rediseñado el 2026-10-04):** ya no habla solo de belleza asiática.
  - Etiquetas de color (K-beauty, J-beauty y Dermocosmética, esta última solo si hay productos), título "Tu skincare favorito, *al mejor precio*" y una descripción con los números reales: productos, y tiendas chilenas, farmacias y del extranjero.
  - Destellos y flores propios (`server.HERO_DECO`, `aria-hidden`) alrededor del título.
  - **Tipografía del título: Fraunces**, alojada en `static/fonts/` (dos archivos woff2 de ~20 KB con el subconjunto latin, licencia SIL OFL en `OFL.txt`, bajados de Fontsource). Variable `--font-display`. Al ser del propio sitio, la CSP la permite y no hay recursos de terceros. `font-display: swap`: si tarda, se ve primero una serif del sistema.
  - Ojo: insertar CSS buscando `:root` cayó dentro del comentario del inicio de `style.css` y dejó el sitio sin estilos. Buscar `
:root {`.
- **Fondo de cerezos:** 3 SVG propios en `static/`, en una capa fija con opacidad 0,4. Un comentario XML no puede contener `--`: eso rompió el SVG una vez sin dar error.
- **CSS Grid:** los hijos que deben encogerse llevan `min-width: 0` (bug real de cards cortadas en móvil, 2026-09-22).

## Cards y producto
- **La card agrupa un producto:** muestra "desde $X" y "en N tiendas". Si solo lo vende una tienda internacional, dice "Estimado $X · Solo en el extranjero".
- **Clics en la card (2026-10-04):** toda la tarjeta lleva al producto (el `::after` de `.card-link` la cubre) y la **marca es un enlace aparte**, encima, a todos sus productos en su sección (`/explorar`, `/packs` o `/dermocosmetica`, con `?marca=`). Un enlace no puede ir dentro de otro, por eso el de la marca va fuera de `.card-link` con `z-index` mayor. El corazón de favoritos también va encima. Sin marca ("sin-marca"), es texto.
- **Valoración en la card:** solo "★ 4,9", la de la tienda con más reseñas, y solo si esa tienda tiene 5 o más reseñas (`MIN_REVIEWS`). La página de producto muestra todas las notas, por tienda y con su cantidad. Nunca se muestra el texto de las reseñas ni un "0".
- **Página de producto:**
  - precios por tienda, stock e historial (sin precios repetidos seguidos);
  - galería de hasta 4 imágenes, priorizando las de la tienda más barata;
  - la sección "Desde el extranjero".
  - bajo el precio destacado, el precio más bajo con stock que vimos en una tienda chilena y desde cuándo seguimos el producto (ver [SEO](../seo/strategy.md), "Mínimo histórico en la ficha").
- **"¿Es buen momento para comprar?" (2026-12-22):** una etiqueta bajo el precio compara el mejor precio de hoy con el **habitual**: la mediana diaria del mejor precio con stock de los últimos 90 días (`catalog.usual_price`).
  - Desde 5% bajo lo habitual dice "Buen momento" (y si además es el mínimo que vimos, lo dice); desde 5% sobre, "Más caro que de costumbre"; entremedio, "Precio habitual". No predice precios.
  - No aparece sin stock, con menos de 30 días de historial ni si el mejor precio es de una tienda que seguimos hace menos de 30 días: una tienda nueva más barata no es una baja.
  - Medido el 2026-12-22 con 4.502 productos con stock: 3.108 habituales, 414 más baratos, 74 en su mínimo, 383 más caros y 523 sin veredicto.
- **Minis, regalos y novedades (2026-12-22):** cuatro listados con el explorador de siempre; cada uno fija un filtro de `Catalog._match()`. Salvo Regalos, que son solo packs, juntan packs y sueltos (`packs=todos`).
  - `/minis`: miniaturas y formatos de viaje (`Product.mini`).
  - `/regalos`: sets que no son "el mismo producto x N" ni herramientas o recambios (`NOT_A_GIFT`, lista por palabras del nombre), con topes de presupuesto. No promete que llegue a tiempo.
  - `/novedades`: aparecieron hace 14 días o menos en una tienda que ya seguíamos hacía 14. El catálogo de una tienda recién agregada no cuenta, ni lo de las tiendas que se leen por partes.
  - `/novedades/stock`: volvieron hace 14 días o menos tras 3 o más sin stock en ninguna tienda chilena.
  - Con marca o categoría llevan noindex.
- **Cambio de página (2026-12-22):** la foto viaja de la tarjeta a la ficha y de vuelta (`@view-transition` en `style.css`, marcado en `theme.js`). Es una mejora progresiva: sin soporte (Firefox) o con movimiento reducido, se navega como siempre.
- **Fotos livianas (2026-12-22):** `lib/image-sizes.mjs` pide tamaños menores a Shopify, Jumpseller y Paris, los que los ofrecen en su dirección. Si la versión chica falla, se usa la original y luego la de otra tienda. Una plataforma nueva se agrega ahí, con su prueba.
- **Cerezos (2026-12-22):** solo en los márgenes, nunca detrás del texto; en el inicio, alrededor del título. En celular, solo la rama del inicio.
- **Orden de la ficha (2026-12-22):** nombre, precio, tamaños y botones van antes que los datos y la descripción. En celular el precio estaba en la segunda pantalla.
  - Barra fija (`.buy-bar`), solo en celular y solo con precio confirmado en Chile. Si empatan varias tiendas dice "Mismo precio en N tiendas" y lleva a la lista: no elige una.
  - En cada tienda, la palabra "Despacho" es el enlace a sus condiciones.
- **Nombre que se muestra (2026-12-22):** `catalog.show_name` quita la marca repetida al final y pone la mayúscula inicial. No toca la clave de `match.py` (los ids no cambian) ni los alias de los packs, que usan `clean()`.
- **Lo que cambió esta semana (2026-12-22):** bajo el buscador del inicio, cuántos precios bajaron y subieron, las dos tiendas con más bajas y hasta 4 bajas destacadas, cada una de una marca en una tienda ("SKIN1004 en Dermotienda"). `Catalog.week`.
  - Compara los precios de hoy con los de hace 7 días: una oferta que empezó y terminó en el medio no cuenta. Un solo día dejaba casi solo farmacias.
  - Solo destaca bajas de 10% o más que además están bajo el precio habitual y son el mejor precio del producto: París y Dermotienda suben y bajan decenas de precios cada semana. No destaca lo que está por vencer.
  - Dos lugares por sección (asiática y dermocosmética), que se ceden si faltan, y una marca por tienda en cada una. Orden: más productos, mayor baja, nombre. Sin bajas que destacar, no aparece.
- **Comparar productos (2026-12-22):** `/comparar?producto=<id>&producto=<id>` muestra hasta 3 productos lado a lado con los datos de sus fichas (la misma API, sin reglas nuevas). Se llega desde la ficha ("Comparar"), desde Favoritos o buscando ahí mismo.
  - Solo marca "El más bajo" en precio confirmado y en precio por ml o g (nunca ml contra g), y calla si empatan todos. No declara un producto ganador, y las valoraciones no se comparan: vienen de tiendas distintas (`lib/compare.mjs`).
  - Un dato que falta dice "Sin datos". Fuera de buscadores: repite lo que ya dicen las fichas.
- **Portadas de maquillaje y cabello (2026-12-22):** `/categorias/maquillaje` y `/categorias/cabello` abren con sus tipos de producto, sus marcas y hasta dos filas (bajas, recién llegados o distinto precio) antes del listado. Solo sin filtros y en la primera página; una fila con menos de 4 productos no se muestra (`api.cover`).
  - Lo de cabello ahora tiene tipos propios (shampoo, acondicionador, mascarilla o tratamiento, aceite o sérum), también en dermocosmética: `describe.HAIR_TYPES`. No cambia ids ni matching.
- **Arma tu rutina (2026-12-22):** `/rutina` propone limpiador, tónico, sérum, crema y protector según tipo de piel y presupuesto total (`routine.py`).
  - Solo entran productos sueltos con stock en Chile cuyas tiendas mencionan esa piel, o "todo tipo de piel". Prefiere los que la nombran, están en más tiendas y tienen mejores reseñas (`routine.score`); a igual puntaje, el más barato. Sin patrocinio.
  - Nunca propone retinoides, ácidos exfoliantes ni microagujas, formatos de prueba ni lo que está por vencer.
  - **Es una guía:** el aviso de que no todas las pieles reaccionan igual va siempre visible, antes de los productos, con o sin rutina armada. Los textos sugieren; nunca prometen resultados.
  - Si el presupuesto no alcanza, deja fuera el tónico y después el sérum. Cada paso se puede cambiar (los ids van en la URL) y la rutina se guarda en favoritos, donde se ve en qué tiendas conviene comprarla con despacho.
  - **Diseño (2026-12-23):** las preguntas quedan a un lado y la rutina al otro. Arriba, los productos juntos en una repisa con el total y cuánto ocupa del presupuesto; abajo, cada paso con su color y para qué sirve. Sin rutina armada, se explican los cinco pasos. Las pistas de cada piel ("Brilla en frente y nariz") son orientación general, no un diagnóstico.
- **Míralo en video (2026-12-23):** la ficha enlaza a la búsqueda del producto en YouTube y TikTok (`api.VIDEO_SITES`), en ese orden porque TikTok pide cuenta para buscar desde el computador. Son solo enlaces, con el ícono de cada app dibujado en el sitio (`app-icon.tsx`): no se carga nada de esos sitios, y la ficha dice que Yumori no elige los videos. Se busca con el nombre que más se repite entre las tiendas (`catalog.video_query`), casi siempre el original en inglés, y no con el que se muestra, que puede estar traducido. **En pantallas táctiles (2026-12-26)** TikTok lleva al hashtag de la marca (`api.tiktok_tag`), porque su app no abre las búsquedas; si el hashtag sería ambiguo ("VT", "Rude") queda la búsqueda.
- **Ingredientes (2026-12-22):** `/ingredientes` y una página por ingrediente, con el mismo filtro `ing` de Explorar. Salen de lo que mencionan las tiendas, no de la lista INCI, y la página lo advierte. La ficha enlaza hasta 3.
- **Empate en el precio más bajo:** dice "Mismo precio en N tiendas", con un botón por tienda en orden alfabético.
- **Diferencia de más de 40% entre tiendas:** aviso para confirmar que sea el mismo tamaño y versión.
- **Descripción propia** (`describe.py`):
  - No copia ni parafrasea a las tiendas: extrae datos (tipo, beneficios, compuestos, SPF, tipo de piel) y redacta con plantillas.
  - Una negación no cuenta. Un beneficio necesita 2 o más menciones o aparecer en el nombre. Sin datos no se muestra nada.
  - Proteger del sol solo se afirma con SPF en el texto, si el producto es un protector solar o si el nombre lo dice, y nunca en limpiadores.
  - Lleva el aviso de que es un resumen elaborado por Yumori, con enlace a la tienda.
  - **Maquillaje (2026-10-04, auditoría pedida por el usuario):** con la misma regla de 2 menciones, `traits()` agrega el acabado ("Tiene un acabado mate", satinado, aterciopelado, glossy, luminoso, natural, con destellos) y lo que dicen las tiendas: larga duración, resistencia al agua, alta pigmentación, cobertura, fórmula vegana y producción sin pruebas en animales.
    - Salvaguardas: si la página nombra más acabados de los que sostiene, no se elige ninguno; los packs no reciben rasgos; duración, agua, pigmentación y cobertura solo en maquillaje; la resistencia al agua nunca en limpiadores.
    - **El nombre del tono no cuenta** (`shade_of()`, `prepare()`): "Honey Lemon" decía "destaca miel" (6 productos con ese falso positivo).
  - **Texto de los sitios oficiales de las marcas (2026-10-04, opción 1 aprobada por el usuario):** `scrapers/brand_text.py` lee una vez por semana `/products.json` de Unleashia (unleashiaworld.com), TirTir (tirtir.global), Mixsoon (mixsoon.us), Tocobo (tocobo.us), Missha (misshaus.com) y Centellian24 (centellian24.com), y guarda solo el texto en la tabla `brand_text`: no son ofertas ni tocan el matching de precios ni los ids.
    - `catalog.official_text` suma ese texto a `Product.text` (lo que lee describe.py) solo si calza UN producto oficial: misma marca y formato (mini o no), mismo tamaño si los dos lo dicen, y las palabras de un nombre contenidas en el otro (al menos 2 en común). Packs nunca. Se excluyen los regalos y promos con texto de relleno (`GIFT`).
    - Medido: 399 productos reciben el texto oficial y **86 pasan a tener descripción** (de 2.874 a 2.788 sin descripción); ~150 ganan tipos de piel o ingredientes (también en los filtros). Ids idénticos y ningún tipo o categoría cambió. Revisión manual de 30 cruces: todos correctos (tonos y versiones "Jumbo" o con fecha corta calzan con su producto oficial).
    - El aviso de la descripción dice "a partir de lo que informan las tiendas y el sitio oficial de la marca" cuando corresponde (`Product.brand_site`).
    - Descartadas (ver tiendas): Rom&nd, Lily by Red y Elizavecca (`Disallow: /`), Apivita (403), y THE SAEM, Banila Co, Numbuzin y Frudia (sitio solo en coreano). Pendiente: dermocosmética con sitio en Chile (La Roche-Posay y Vichy por GTIN, luego Avène, Eucerin y Uriage) y Peripera y Colorgram (sus sitios no respondieron).
  - **Cobertura medida (2026-10-04):** de 10.897 productos, 2.874 (26%) quedan sin descripción, antes 3.505 (32%). De esos, ~2.055 son productos cuya tienda no entrega ninguna descripción (YesStyle, Stylevana, Ahumada, Paris, Novasalud, Farmaloop y parte de Moonbow): sin eso no hay nada que resumir sin inventar. Volver a leer las fichas no conviene (Ahumada la tiene vacía, Paris las veta en robots, Stylevana pesa ~1 MB por ficha). **No se baja la regla a 1 mención:** ganaría 549 productos, pero afirmaría con muy poca base.
- **"Precio por confirmar":** se muestra cuando el precio de una tienda parece un error de carga (fuera de rango o con un salto brusco, según `db.anomaly`). Se ve con su aviso, pero no cuenta como mejor precio. Ver [esquema](../database/schema.md#anomalías-de-precio).
- **Productos internacionales:** se incluyen aunque ninguna tienda chilena los venda. Ver [ADR-005](../decisions/ADR-005-productos-internacionales.md).

## "También te podría interesar" (2026-10-04)
- Al final de cada producto, hasta 8 tarjetas de `Catalog.related()`: mismo tipo de producto (si no se sabe, misma categoría), misma sección, packs con packs y solo con stock.
- **Orden por afinidad:** ingredientes destacados en común (valen doble), tipos de piel en común y misma marca; después, en cuántas tiendas está.
- **Variedad:** a lo más 2 por marca, y nunca otra versión del mismo producto (`catalog.same_line`: misma marca y al menos 50% de las palabras del nombre en común, que cubre otro tamaño, su miniatura, otro tono o el nombre mal escrito).
- Sin tipo ni categoría no se muestra nada: no se recomienda al azar (11% de los productos).
- Medido: 1-2 ms por producto y las 10.897 páginas sin errores.

## Explorar
- **Filtros:** marca, tienda, precio, categoría, tipo, tipo de piel, ingrediente, "en 2+ tiendas", "Solo con descuento" e "Incluir productos sin stock" (por defecto se ocultan los agotados).
- **Los números de cada filtro** se calculan con los demás filtros aplicados (`Catalog.counts`), para que coincidan con la lista.
- **Órdenes:** relevancia, precio, mayor diferencia, nombre y mayor descuento.
- **Categorías:** ~45 tipos agrupados en Facial, Maquillaje, Cabello, Cuerpo y manos, y Accesorios.

## Dermocosmética (2026-10-04)
Sección aparte para marcas no asiáticas que se venden mucho en farmacias chilenas (Eucerin, La Roche-Posay, Vichy, CeraVe, ISDIN...). Los datos están en [el contrato](../architecture/overview.md#contratos-entre-capas); lo visual es esto.
- **Qué entra:** se decide por marca (`DERMO_BRANDS` en `catalog.py`, armada desde la lista de `scrapers/dermo.py`). El sitio asiático de siempre no cambia: `search`/`counts` sin `section` solo devuelven productos asiáticos. Una marca asiática vendida en una farmacia (SKIN1004 en Ahumada) sigue en la comparación asiática.
- **`/dermocosmetica`:** `explore(cat, qs, section="dermocosmetica")`, el mismo explorador que `/explorar`. Lista, filtros, categorías, marcas y tiendas usan esa sección, así que los números cuadran con la lista. Lleva título y descripción propios (con las 3 marcas con más productos) y la misma regla SEO que `/explorar` (canónica, `noindex, follow` con búsqueda, filtros u orden, y en el sitemap).
- **Sin productos** (aún no se lee ninguna farmacia): `derm_empty()` muestra "Estamos sumando farmacias a Yumori" con `noindex`, sin explorador, y la sección no entra al sitemap. El enlace de la barra se mantiene; el acceso del inicio se oculta.
- **Packs de dermocosmética:** `/dermocosmetica/packs`, igual que `/packs`: los packs no se mezclan con los productos sueltos y cada pack se compara solo con el mismo pack. Se llega desde "También hay N packs que coinciden". No van dentro del explorador porque `Catalog._match` ya separa productos y packs, y mezclarlos rompería los números de los filtros.
- **Buscador:** cada búsqueda mira una sola sección. Si la otra también tiene resultados se avisa: con resultados, una línea chica "También hay N productos de dermocosmética que coinciden · Ver en Dermocosmética"; sin resultados, un botón destacado en el estado vacío. En `/dermocosmetica` el buscador de la barra busca dentro de esa sección (`search_action`).
- **Inicio:** sigue siendo asiático (el contador "N productos" usa `section_counts["asiatica"]`). Solo hay una línea discreta al final, "¿Buscas dermocosmética de farmacia? Ver dermocosmética", y solo si la sección tiene productos.
- **`/marcas` y `/tiendas`:** con productos de dermocosmética, una segunda parte "Dermocosmética" (`derm_brands`, `derm_stores`), de la A a la Z y en orden alfabético, sin ranking. Sin ellos, las dos páginas quedan como antes.
- **"Búscalo también en"** (2026-10-04): en cada producto suelto de dermocosmética, enlaces al buscador de Cruz Verde, Falabella y Salcobrand con la marca y el nombre (`server.SEARCH_ELSEWHERE`). Son tiendas que no leemos (JavaScript, bloqueo o términos que prohíben extraer): no mostramos su precio ni lo comparamos, solo el enlace (`rel="noopener nofollow"`, sin "sponsored"). El formato de Salcobrand se verificó en su formulario; los de Cruz Verde y Falabella son los conocidos, pendientes de un clic de prueba.
- **Página de producto:** una marca de dermocosmética lleva la ruta "Inicio / Dermocosmética / [Categoría] / Marca", también en el JSON-LD.
- **Precio con tarjeta** (ej. "CMR Falabella"), `Product.card_offers`: bloque "Con tarjeta de la tienda" bajo "Precios por tienda", solo si hay alguna oferta con stock y con precio de tarjeta menor que el normal.
  - Una fila por oferta, con el formato de las filas de precios: tienda, etiqueta "Con [tarjeta]", precio con tarjeta, "Precio normal: $X" (texto, sin tachado) y "Ver en [tienda]" (la tarjeta y "se abre en otra pestaña" van para lector de pantalla).
  - Nota: "Precio exclusivo con [tarjeta]; no lo paga cualquier cliente, por eso no cuenta como mejor precio." (en plural si las tarjetas son distintas).
  - El precio destacado de arriba, el empate y el "Mejor precio" siguen siendo los normales.
  - **No va en "Precios por tienda"** (duplicaría el bloque que está justo debajo y mezclaría un precio condicionado con los que paga cualquiera) **ni en las cards:** casi todo Ahumada tiene precio CMR, así que una etiqueta en cada card sería ruido y destacaría a una sola tienda.

## Ofertas detectadas (2026-10-03)
Ver [ADR-006](../decisions/ADR-006-ofertas-contra-historial-propio.md).
- **`/ofertas` (2026-12-10):** el listado de las bajas reales con su propia dirección, indexable. Belleza asiática, sin packs y por mayor descuento si no se elige otro orden (lo pone la API con `oferta=1`). El selector de orden muestra "Mayor descuento" en ofertas y eventos.
- **Franja de ofertas en el inicio (desde el 2026-10-04; antes era una diapositiva por tienda):** 24 tarjetas de productos (`Catalog.deal_picks`) cuyo mejor precio bajó al menos `DEAL_SHOW` (20%), con stock y sin packs.
  - **Sin favoritismo:** se agrupan por la tienda que tiene ese precio y se intercalan en orden alfabético (una por tienda por vuelta), así Sokobox con cientos de rebajas no tapa a las demás. A lo más 2 por marca y sin otras versiones del mismo producto (`same_line`).
  - **Rota cada hora:** el orden dentro de cada tienda sale de un sorteo con la hora como semilla (mismo resultado durante toda esa hora).
  - **Con mouse** (`(hover: hover) and (pointer: fine)`) avanza sola una tarjeta cada 5 s, con flechas y pausa; se detiene con el mouse encima o el foco dentro, y no avanza sola con `prefers-reduced-motion`. **En celular y tablet** no se mueve sola: se desliza con el dedo (`scroll-snap`) y se asoma la tarjeta siguiente como pista. Sin JS, se desliza igual.
  - Lleva la nota "No es publicidad".
- **Aviso de TikTok (2026-12-28):** justo debajo del buscador y sus etiquetas, antes de "Lo que cambió esta semana", un aviso grande y llamativo (`frontend/app/tiktok-callout.tsx`) que lleva a `@yumori_chile`. Es solo un enlace: no carga nada de TikTok, y el celular es un dibujo propio, sin precios que envejezcan.
- **"Ver las N ofertas"** lleva a Explorar con `oferta=1&orden=descuento`, y N es exactamente el total que se ve ahí (lo verifica una prueba). `Catalog.deals` (resumen por tienda) se mantiene para los conteos.
- **Etiqueta "−N%"** en las cards y en las sugerencias.
- **Precio "antes" tachado** al lado del precio, en las cards y en las sugerencias, solo cuando hay etiqueta "−N%" (`server.was`, `Product.drop_ref`, `Offer.ref`). Es la misma referencia del descuento (el precio más alto que vimos en esa tienda en los últimos 14 días), **nunca el precio tachado que publica la tienda**. Con varias tiendas, es el de la tienda con el mejor precio que más bajó (2026-10-04).

## Eventos de ofertas: Cyber, Black Friday, CyberDay (2026-10-04)
- **Calendario, `catalog.EVENTS`:** cada evento tiene `slug` (su dirección: `/cyber`, `/black-friday`, `/cyberday`, cada una con `/packs`), `name`, fechas (hora de Chile, ambos días incluidos) y `theme` (su logo).
  - **Black Friday se calcula solo cada año** (`black_friday()`): el viernes siguiente al cuarto jueves de noviembre, hasta el lunes (Cyber Monday). En 2026, del 27 al 30 de noviembre.
  - **CyberDay (junio) y el Cyber de octubre los fija cada año la Cámara de Comercio de Santiago:** hay que anotarlos en `EVENTS` cuando se anuncian. Hoy está el Cyber del 5 al 7 de octubre de 2026 (fechas que anuncia ¡Qué Coreana!).
  - **Previa (`early`, opcional):** muchas tiendas adelantan sus rebajas. Desde ese día se activa la sección y se cuentan las bajas, pero las fechas que se muestran siguen siendo las del evento y la página aclara desde cuándo contamos. El Cyber de 2026 tiene previa desde el 1 de octubre (Arumi bajó 58 productos el 1-oct y Sokobox 835 el 2-oct; pedido del usuario).
    - Black Friday la toma de `catalog.BLACK_FRIDAY_EARLY` (por año). En 2026 empezó el lunes 23-nov con la "Black Week": ese día bajaron Ahumada (78) y Farmaloop (15), el 24 Quecoreana (110), y el 26 Sokobox (943), Rakuen (528), Dermotienda (346) y DBS (154). Sin previa, la sección contaba 0 productos el primer día; con ella, 2.405 en 12 tiendas (2026-11-27).
  - **Para agregar un evento:** una línea en `EVENTS`. Si es de un tipo nuevo, un ícono en `server.EVENT_ICONS` y sus colores (`.ev-<theme>`) en `style.css`.
- **Qué entra:** el mejor precio de hoy es una baja de al menos `DEAL_PCT` (10%) que **empezó durante el evento** (`catalog.in_event`, `Product.event_drop`). Se mide igual que las ofertas ([ADR-006](../decisions/ADR-006-ofertas-contra-historial-propio.md)). "Empezó" es el día del precio actual en nuestro historial: `Offer.since`, de `catalog.price_since`.
  - Las tiendas no marcan sus productos como "Cyber" en lo que leemos (revisado en las etiquetas de 6 tiendas Shopify): por eso no se usa lo que diga cada tienda.
  - Una rebaja que ya venía de antes no cuenta (ej. la de Sokobox, que empezó el 2 de octubre de 2026).
- **Página:** el mismo explorador (filtros, conteos y orden), con la belleza asiática y la dermocosmética juntas, ordenado por mayor descuento.
  - Los packs rebajados se avisan en un recuadro destacado (`server.packs_callout`, el mismo que en Explorar "N packs también coinciden con tu búsqueda").
  - `catalog.event_for(slug)` elige qué edición mostrar: la que está en curso; si no, la que terminó hace menos de 14 días; si no, la próxima.
  - Sin rebajas detectadas muestra un aviso propio, no "sin resultados con esos filtros".
- **Solo mientras dura el evento** (`catalog.live_event`): su logo va **primero en el menú, a la izquierda de Categorías**, más grande y también en celular. El inicio muestra un aviso con el total de productos y tiendas (si ya hay rebajas), y la página entra al sitemap. Antes y después la página existe, pero no se promueve.
- **Logos propios** (`server.event_logo`): Cyber con un rayo y degradado rosa a lavanda; Black Friday en una pastilla negra con una etiqueta dorada; CyberDay también con el rayo, pero con degradado lavanda a verde salvia. **No se usan los logos oficiales:** son marcas registradas (el de CyberDay, de la Cámara de Comercio de Santiago) y darían a entender que Yumori participa oficialmente.
- Depende de que el scraping corra durante el evento: hoy corre una vez al día, al iniciar sesión en el PC.

## Informes de eventos (2026-12-09)
- **`/informes/black-friday-2026`:** cuánto bajaron de verdad los precios en Black Friday, con cifras agregadas (totales, por tipo, por sección y por tienda en orden alfabético) y nunca el precio de cada producto en cada tienda. Va en el pie, en `paginas.xml` y en `/black-friday`.
- **Congelado:** `python report.py black-friday 2026 2026-12-09` (evento, año y día "después") escribe `frontend/content/informes/<slug>.json`, y `lib/reports.ts` lo publica. Las cifras de un informe publicado no cambian aunque cambie el matching. Para otro evento: correr `report.py` y sumar su JSON a `REPORTS`.
- **Metodología** (`report.event_report`): solo cuenta lo que vimos los días en que se leyó cada tienda (`scrape_run`, sin errores), con stock y sin errores de carga (`db.anomaly`). "Antes": el máximo de los 14 días previos al inicio con previa (ADR-006); sin lecturas en esa ventana, el último precio visto, y la página dice de qué día es. Una publicación (producto en una tienda, una por tienda como en `Product.offers`) bajó si su mínimo del evento es al menos `DEAL_PCT` menor.
- **Black Friday 2026:** se incluyen todas las tiendas aunque 8 (Sokobox, Rakuen, ¡Qué Coreana!, Arumi, Moonbow, Nooki, Coreana Chile y Dermotienda) no se leyeron entre el 21-oct y el 24-nov, y ninguna el 27 ni el 28-nov; la página lo dice en "Limitaciones". Resultado: 5.529 publicaciones en 17 tiendas, 63% bajó al menos 10%, mediana 30%, y el 61% de las rebajadas había vuelto a su precio de antes el 9-dic. **Corregido el 2026-12-24** sin Paris ni Farmaloop (`db.PARTIAL`: su lectura diaria es parcial y no se sabe qué productos se vieron en el evento): 4.853 publicaciones en 15 tiendas, 64%, mediana 26% y 62%.

## Despacho por tienda (2026-10-04; última revisión 2026-12-22)
- **`shipping.py`:** por tienda chilena, el despacho más barato publicado (`desde`), el mínimo para envío gratis (`gratis`), su alcance (`donde`), una nota y la página de donde se leyó. Revisado a mano en el sitio de cada tienda (`REVIEWED`).
- **Nunca se suma al precio** ni cambia el mejor precio: el despacho se cobra por pedido, depende de la comuna y el envío gratis depende del total del carro.
- Se muestra bajo cada tienda en "Precios por tienda" (`server.shipping_text`), con la nota "Los precios no incluyen despacho" y la fecha de revisión, y en las tarjetas de `/tiendas`.
- Lo que una tienda no publica en texto queda como "Despacho no informado". Sin revisar: EcoFarmacias (403 en su portada el 2026-12-22, se retiró su dato), Kosmeticos, Belleza Coreana y K Belleza. Novasalud, Farmaloop y Paris no muestran montos en texto. Sokobox y Nooki dejaron de publicar su tarifa, y la de Dermotienda está en `/policies/`, vetado por su robots.txt.
- Hay que volver a revisarlo cada tanto: estas condiciones cambian (por ejemplo, en eventos como el Cyber).

## Buscador (2026-09-28)
- Desde 2 letras, sugiere hasta 6 productos en tarjetas horizontales (`/fragmento/sugerencias`, con 150 ms de espera entre teclas), más "Ver los N resultados en Explorar".
- Orden de las sugerencias: con stock primero, individuales antes que packs y más tiendas primero.
- Combobox accesible: flechas, Enter y Escape.
- **Dermocosmética en las sugerencias:** primero lo asiático y, si sobra espacio hasta las 6, productos de dermocosmética con la etiqueta "Dermocosmética ·" al inicio de su línea. Al final, un enlace por sección que tenga resultados ("Ver los N resultados en Explorar" y "... en Dermocosmética"), con el total real de cada una. Así "eucerin" se encuentra desde cualquier página sin mezclar los listados.

## Favoritos
Se guardan en el navegador (`localStorage`, clave `yumori:fav`), por id de producto.
- Se valida que el dato sea una lista de strings. La página solicita lotes de hasta 100 ids para no truncar listas grandes; solo actualiza tarjetas y almacenamiento tras completar todos los lotes. Una respuesta HTTP fallida o un error de red conserva los favoritos y muestra un botón de reintento. Si la lista cambia durante la carga, se vuelve a leer antes de reemplazarla.
- **Cambio de precio (2026-12-23):** la tarjeta dice "Bajó $3.000 desde el 23 dic 2026" (o "Subió"). El precio y la fecha se anotan al guardar, en otra clave (`yumori:fav:precio`), y nunca salen del navegador. Los favoritos anteriores, o guardados desde la rutina, cuentan desde la primera visita a `/favoritos`. Solo compara precios chilenos confirmados y con stock.
- **Si el matching cambia un id**, el favorito no se pierde: `/fragmento/cards` lo resuelve con `Catalog.resolve`, y al abrir `/favoritos` la lista del navegador se reescribe con los ids actuales. Un enlace viejo a `/p/<id>` redirige con 301.

## ¿Dónde me conviene comprar mi lista? (2026-12-22)
En `/favoritos`, sobre las tarjetas. Lo calcula `basket.py` (`/api/v1/basket`); `frontend/app/basket.tsx` solo elige productos y zona.
- **Diseño:** una boleta por tienda que sale de una ranura, fotos que se tocan para elegir y un selector de 1, 2 o 3 tiendas que muestra una opción a la vez. Tras el primer cálculo, cambiar un producto o la zona recalcula solo. Cada boleta dice cuánto falta para el despacho gratis, solo si su alcance cubre la zona.
- **Opciones:** la mejor combinación de 1, 2 y 3 tiendas chilenas. Una con más tiendas solo se muestra si cubre más productos o sale más barata. Solo cuenta ofertas con stock y precio confirmado; no entran las internacionales ni los precios con tarjeta.
- **Despacho:** el de `shipping.py`, siempre como estimación. La persona elige Región Metropolitana u otra región, porque hay envíos gratis que solo rigen en la RM (`donde`) y tarifas distintas (`regiones`).
- **Lo que una tienda no informa nunca cuenta como $0:** el total lo deja fuera y lo dice, y solo para ordenar se le supone el despacho más caro que conocemos en esa zona. Un envío gratis de alcance no aclarado (Ahumada, KoryoBeauty) no se da por hecho.
- **Límites:** 30 productos, una unidad de cada uno, y no prueba pagar más por un producto para alcanzar un envío gratis.

## Precio por ml o gramo (2026-12-22)
- **Dónde se ve:** en la ficha, en el orden "Precio por ml o g" de los listados (cada tarjeta lo muestra solo con ese orden) y, si el producto viene en varios tamaños, en una fila compacta bajo el precio que los compara y dice cuál conviene (estaba en una sección aparte más abajo). Solo en el frontend Next.
- **Cálculo (`Product.unit_price`):** el mejor precio chileno con stock dividido por el contenido. Sin despacho, sin precios con tarjeta y sin tiendas internacionales.
- **Solo con tamaño seguro (`catalog.net_content`):** no se calcula en packs, sin tamaño en el título, con más de uno, ni si algún título dice que trae varias unidades ("x2", "10 sobres", "6 unidades"). Tampoco en pads, parches y accesorios, que rinden por unidad.
- **ml y g no se cruzan** al comparar tamaños. En el listado van juntos y cada tarjeta dice su unidad.

## Tema oscuro (2026-12-22)
- **Cómo funciona:** `frontend/public/static/theme.js` pone `data-theme` en `<html>` antes de pintar. Sigue al sistema hasta que la persona usa el botón del encabezado; la elección queda en `yumori:theme` (almacenamiento local, declarado en la política de cookies).
- **Colores:** el bloque final de `frontend/app/style.css` cambia los tokens de `:root`. Un color fijo nuevo necesita su versión oscura ahí. Las fotos siguen sobre blanco, porque así las publican las tiendas.
- Solo en el frontend Next. La imagen general para redes (`/og.png`) es siempre clara.

## Compartir un producto (2026-12-22)
- **"Compartir" en la ficha** dibuja una tarjeta de 1080x1350 en el navegador (`frontend/lib/share-card.mjs`). Se puede descargar, enviar con el menú del celular o mandar el enlace por WhatsApp.
- **Dice lo mismo que la ficha:** mejor precio confirmado y su tienda, "≈" si es estimado, o ningún precio. Lleva el día en que se vio, y "Bajó N%" solo si es una oferta contra nuestro historial.
- **Foto:** solo si alguna tienda del producto permite reutilizarla (CORS; hoy Shopify y Tiendanube). El 2026-12-22 eran 2.497 de 4.502 productos con stock. En el resto va la flor de Yumori; no se descarga la foto desde el servidor para saltarse ese límite.

## Límites conocidos
- **Imágenes:** se cargan desde cada tienda (hotlink), así que si una tienda se cae sus fotos no cargan (caso real: kosmeticos.cl, 2026-10-04). Desde ese día cada producto lleva fotos de respaldo, una por cada otra tienda que lo vende (`Product.alts`, en `data-alts`). `static/app.js` cambia a la siguiente si la foto da error o no carga en 6 s; el plazo corre recién cuando la imagen está en pantalla. Una tienda que falló se recuerda en la página: sus demás fotos pasan directo al respaldo y sus miniaturas se ocultan. Un producto que solo vende la tienda caída queda sin foto. Al publicar conviene cachear las imágenes.
- **Contador de favoritos del menú:** puede contar ids de productos que ya no existen hasta que se abre `/favoritos`, que limpia la lista.
- **Chips de categoría al llegar desde el banner:** cuentan búsqueda, marca y stock, y no la tienda ni las ofertas, así que no coinciden con el título.
