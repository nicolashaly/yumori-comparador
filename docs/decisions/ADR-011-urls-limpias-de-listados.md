# ADR-011: URL limpias solo para los listados indexables

**Estado:** aceptada (2026-12-06).

**Contexto:**
- Los listados indexables (una marca, un tipo o una categoría, con su página) vivían en `/explorar?marca=cosrx`, `?tipo=protector+solar` y `?cat=facial`, y lo mismo bajo `/dermocosmetica`.
- Los enlaces de paginación arrastraban `seccion` y `packs`. Por eso la página 2 de cada listado, tal como Google la descubre, llevaba `noindex`.
- Los ~7.300 productos (`/p/<id>`) son las URL que Google está recién descubriendo (unas 310 indexadas el 2026-11-24). Además, el id es la clave de los favoritos y de los alias (ADR-002).

**Decisión:**
- Los listados con una sola marca, tipo o categoría tienen ruta propia, con `?pagina=N` como único parámetro:
  - asiática: `/marcas/<slug>`, `/tipos/<slug>` y `/categorias/<slug>`;
  - dermocosmética: lo mismo bajo `/dermocosmetica/…`.
- El slug de un tipo sale de su nombre, sin tildes y con guiones ("sérum" → `serum`).
- La forma vieja redirige con 308 (permanente) a la nueva. Una marca, tipo o categoría que no existe da 404.
- Las búsquedas, los filtros y las combinaciones (marca + tipo, por ejemplo) siguen en `base?query`, con `noindex, follow`.
- **Los productos no cambian:** siguen en `/p/<id>`.
- Toda URL de listado (enlaces, canónicas, sitemap y redirecciones) sale de una sola función: `listingPath()` en `frontend/lib/listing-path.mjs`. Los parámetros que fija cada página (`seccion`, `packs`, `evento`) nunca entran en la URL.

- **Ampliada el 2026-12-22:** un solo ingrediente también tiene ruta propia (`/ingredientes/<slug>` y `/dermocosmetica/ingredientes/<slug>`), con índice en `/ingredientes`. Mismo mínimo para indexar que los tipos (`KIND_MIN`).

**Consecuencias:**
- Unas 330 URL de listados cambian una sola vez. Las 308 trasladan las señales que ya tenían las URL viejas.
- Cambiar el nombre de un tipo cambia su URL, y la vieja daría 404. Si llega a pasar, hay que agregar un alias.
- Descartado: dar a los productos una URL con nombre (`/producto/<nombre>-<id>`). Las palabras en la URL pesan poco, y Google tendría que volver a descubrir ~7.300 URL justo cuando el sitio aún tiene poca autoridad.
