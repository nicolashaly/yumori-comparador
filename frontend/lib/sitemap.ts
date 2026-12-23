import { sitemapProducts, site, type SitemapSegment } from './api';
import { BRAND_MIN, INDEXABLE, KIND_MIN, abs } from './seo';
import { listingPath } from './listing-path.mjs';
import { LEGAL_VISIBLE } from '../app/legal-page';
import { REPORTS, reportPath } from './reports';

// El sitemap va en archivos separados (páginas y productos según cuántas tiendas chilenas los tienen con stock) para ver en
// Search Console qué parte indexa Google. Qué URL entran no cambia: ver api.sitemap_products.
export const SITEMAPS = ['paginas', 'productos-comparables', 'productos-con-stock', 'productos-sin-stock'] as const;
export type SitemapName = typeof SITEMAPS[number];
type Entry = { url: string; lastmod?: string | null };

const xml = (body: string) => new Response(`<?xml version="1.0" encoding="UTF-8"?>\n${body}\n`, { headers: { 'Content-Type': 'application/xml; charset=utf-8' } });
const esc = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

export function sitemapIndex() {
  const items = INDEXABLE ? SITEMAPS.map(name => `<sitemap><loc>${esc(abs(`/sitemaps/${name}.xml`))}</loc></sitemap>`).join('\n') : '';
  return xml(`<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${items}\n</sitemapindex>`);
}

export function urlset(entries: Entry[]) {
  const items = entries.map(e => `<url>\n<loc>${esc(e.url)}</loc>${e.lastmod ? `\n<lastmod>${esc(e.lastmod)}</lastmod>` : ''}\n</url>`).join('\n');
  return xml(`<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${items}\n</urlset>`);
}

// Las páginas indexables: listados, marcas, categorías, tipos de producto con stock, legales, el evento vigente y los informes.
async function pages(): Promise<Entry[]> {
  const data = await site().catch(() => null);
  if (!data) return [];
  const q = (base: string, key: string, value: string) => listingPath(base, { [key]: value });  // /marcas/cosrx, /tipos/serum…
  const derm = data.home.section_counts.dermocosmetica > 0;
  const paths = ['/', '/explorar', '/ofertas', '/packs', '/minis', '/regalos', '/novedades', '/novedades/stock', '/rutina', '/marcas', '/tiendas', '/bot', ...(LEGAL_VISIBLE ? Object.keys(data.legal).map(slug => `/${slug}`) : []),
    ...(data.live_event ? [`/${data.live_event.slug}`] : []), ...[...REPORTS.keys()].map(reportPath),
    ...data.categories.filter(c => c.count).map(c => q('/explorar', 'cat', c.slug)),
    ...data.brands.asiatica.filter(b => b.slug !== 'sin-marca' && b.in_stock >= BRAND_MIN).map(b => q('/explorar', 'marca', b.slug)),
    ...data.kinds.asiatica.filter(k => k.count >= KIND_MIN).map(k => q('/explorar', 'tipo', k.name)),
    '/ingredientes', ...data.actives.asiatica.filter(a => a.count >= KIND_MIN).map(a => q('/explorar', 'ing', a.name)),
    ...(derm ? ['/dermocosmetica', ...data.actives.dermocosmetica.filter(a => a.count >= KIND_MIN).map(a => q('/dermocosmetica', 'ing', a.name)), ...data.brands.dermocosmetica.filter(b => b.slug !== 'sin-marca' && b.in_stock >= BRAND_MIN).map(b => q('/dermocosmetica', 'marca', b.slug)),
      ...data.kinds.dermocosmetica.filter(k => k.count >= KIND_MIN).map(k => q('/dermocosmetica', 'tipo', k.name))] : [])];
  return paths.map(url => ({ url: abs(url) }));
}

// Los productos que alguna tienda chilena aún lista, del segmento pedido, con el día de su último cambio de precio o stock.
async function products(segment: SitemapSegment): Promise<Entry[]> {
  const map = await sitemapProducts().catch(() => null);
  return (map?.products ?? []).filter(p => p.segment === segment).map(p => ({ url: abs(`/p/${p.id}`), lastmod: p.lastmod }));
}

export async function sitemapEntries(name: SitemapName): Promise<Entry[]> {
  if (!INDEXABLE) return [];
  return name === 'paginas' ? pages() : products(name.slice('productos-'.length) as SitemapSegment);
}
