// Rutas limpias de los listados indexables: una sola marca, tipo, categoría o ingrediente (y su página) en /explorar o /dermocosmetica
// (/marcas/cosrx, /dermocosmetica/tipos/protector-solar). Búsquedas, filtros y combinaciones siguen en base?query. Es la única
// fuente de esas URL: enlaces, canónicas, sitemap y redirecciones 301 desde la forma vieja (?marca=). Los productos siguen en /p/<id>.
export const PREFIX = { '/explorar': '', '/dermocosmetica': '/dermocosmetica' };
export const SEGMENT = { marca: 'marcas', tipo: 'tipos', cat: 'categorias', ing: 'ingredientes' };

// "Delineador o máscara de pestañas" -> "delineador-o-mascara-de-pestanas" (los tipos se nombran en español, con tildes).
export const slugify = text => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');

// `ignore`: parámetros que la página ya fija (seccion, packs, evento): no cambian el listado, así que no van en la URL.
export function listingPath(base, query, ignore = {}) {
  const entries = Object.entries(query).flatMap(([key, value]) => key in ignore ? []
    : [value].flat().filter(v => typeof v === 'string' && v.trim()).map(v => [key, v]));
  const dims = entries.filter(([key]) => key in SEGMENT), pages = entries.filter(([key]) => key === 'pagina');
  if (base in PREFIX && dims.length === 1 && pages.length <= 1 && entries.length === dims.length + pages.length) {
    const [[key, value]] = dims, page = pages[0]?.[1];
    const slug = key === 'tipo' || key === 'ing' ? slugify(value) : encodeURIComponent(value);
    return `${PREFIX[base]}/${SEGMENT[key]}/${slug}${page && page !== '1' ? `?pagina=${encodeURIComponent(page)}` : ''}`;
  }
  const params = new URLSearchParams(entries);
  return params.size ? `${base}?${params}` : base;
}
