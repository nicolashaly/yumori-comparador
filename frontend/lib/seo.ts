import type { Metadata } from 'next';
import { site, type Query } from './api';
import { listingPath } from './listing-path.mjs';

// Origen público (ej. https://yumori.cl). Sin él el sitio sigue siendo el piloto: noindex y sin sitemap.
export const SITE_URL = (process.env.YUMORI_URL || '').replace(/\/+$/, '');
export const INDEXABLE = SITE_URL !== '';
export const SITE_DESC = 'Compara precios de skincare, maquillaje y cuidado personal coreano, japonés y chino en tiendas de Chile, y encuentra dónde está más barato.';

export const abs = (path: string) => SITE_URL + path;
// Base de Open Graph para todas las páginas: Next mezcla `openGraph` de forma superficial, así que una página que define el suyo
// pierde lo del layout si no parte de esto. La imagen (app/og.png) es la de compartir cuando no hay foto de producto.
export const OG = { siteName: 'Yumori', locale: 'es_CL', type: 'website' as const, images: [{ url: '/og.png', width: 1200, height: 630, alt: 'Yumori: compara precios de belleza asiática y dermocosmética en Chile' }] };
export const clip = (text: string, n = 158) => text.length <= n ? text : text.slice(0, n).replace(/\s+\S*$/, '').replace(/[,;:·]+$/, '') + '…';
// Escapa < > & y los separadores de línea Unicode: el JSON sigue válido y un texto con "</script>" no cierra la etiqueta.
const BACKSLASH = String.fromCharCode(92);
export const jsonLd = (data: unknown) => JSON.stringify(data).replace(/[<>&\u2028\u2029]/g, c => `${BACKSLASH}u${c.charCodeAt(0).toString(16).padStart(4, '0')}`);

// Tipos de producto (sérum, protector solar…) e ingredientes (niacinamida, centella…): indexables solos (con su página) y solo donde Explorar los filtra; con marca o
// categoría serían miles de combinaciones casi vacías. Reciben las búsquedas genéricas ("protector solar coreano").
const KIND_SECTION: Record<string, 'asiatica' | 'dermocosmetica'> = { '/explorar': 'asiatica', '/dermocosmetica': 'dermocosmetica' };
export const KIND_MIN = 5;  // con menos productos la página queda casi vacía: noindex y fuera del sitemap (rubor, 2 el 2026-12-05)
// Marcas con menos productos con stock: su página queda casi vacía (sin stock no se muestran por defecto). Siguen existiendo,
// con noindex,follow y fuera del sitemap; vuelven solas cuando les entra stock. 127 de 238 marcas asiáticas el 2026-12-10.
export const BRAND_MIN = 3;
// Secciones propias (minis, regalos, novedades): se indexan solas. Con marca o categoría quedan casi vacías o cambian a diario.
const PLAIN_ONLY = new Set(['/minis', '/regalos', '/novedades', '/novedades/stock']);
const COVER_TITLES: Record<string, string> = { maquillaje: 'Maquillaje coreano, japonés y más', cabello: 'Shampoo y cuidado del cabello coreano' };  // como se busca
const KIND_WORDS: Record<string, string> = { 'protector solar': 'protector solar o bloqueador' };  // como se busca en Chile

// Indexables: el listado general, por marca, por categoría y por tipo (con su página). Búsquedas, filtros y orden son
// combinaciones casi infinitas del mismo contenido: noindex,follow para que sus enlaces a productos se sigan.
// Por marca o categoría el título y la descripción las nombran (si no, cientos de páginas comparten título),
// y una marca o categoría que no existe lleva noindex. `scope` distingue la sección: "COSRX (packs y sets)".
export function listingMeta(baseTitle: string, baseDescription: string, base: string, scope = '') {
  return async ({ searchParams }: { searchParams: Promise<Query> }): Promise<Metadata> => {
    // Locales a cada solicitud: reasignar los parámetros de listingMeta dejaba el título de una marca a las visitas siguientes.
    let title = baseTitle, description = baseDescription;
    // seccion, packs y evento los fija la página (no cambian el listado): los enlaces viejos de paginación los arrastraban.
    const { seccion: _s, packs: _p, evento: _e, ...query } = await searchParams;
    const first = (key: string) => { const v = query[key]; return (Array.isArray(v) ? v[0] : v) || ''; };
    const used = Object.entries(query).filter(([, v]) => [v].flat().some(x => x?.trim())).map(([k]) => k);
    // Solo un entero positivo es página ("2.5" o "1e3" no van al título ni a la canónica, y llevan noindex).
    const pageNumber = /^\d{1,6}$/.test(first('pagina')) ? Number(first('pagina')) : 0;
    let clean = used.every(k => ['marca', 'cat', 'tipo', 'ing', 'pagina'].includes(k)) && (!first('pagina') || pageNumber >= 1);
    const active = first('ing'), kind = active || first('tipo'), section = KIND_SECTION[base];
    if (kind && (!section || first('marca') || first('cat') || [query.tipo, query.ing].flat().filter(v => v?.trim()).length > 1)) clean = false;
    if (PLAIN_ONLY.has(base) && (first('marca') || first('cat'))) clean = false;
    const canonical = listingPath(base, { cat: first('cat'), marca: first('marca'), tipo: first('tipo'), ing: active, pagina: pageNumber > 1 ? String(pageNumber) : undefined });
    if (first('marca') || first('cat') || kind) {
      const data = await site().catch(() => null);
      if (!data) clean = false;  // sin catálogo no se puede validar la marca ni la categoría: noindex
      else {
        // Igual que explorer.tsx: dermocosmética y asiática tienen sus marcas; los eventos, ambas.
        const brands = base.startsWith('/dermocosmetica') ? data.brands.dermocosmetica : ['/explorar', '/packs'].includes(base) ? data.brands.asiatica : [...data.brands.asiatica, ...data.brands.dermocosmetica];
        const brand = first('marca') ? brands.find(b => b.slug === first('marca')) : undefined;
        const category = first('cat') ? data.categories.find(c => c.slug === first('cat')) : undefined;
        const kindInfo = kind ? (active ? data.actives : data.kinds)?.[section ?? 'asiatica']?.find(k => k.name === kind) : undefined;
        if (kindInfo && kindInfo.count < KIND_MIN) clean = false;  // existe, con su título, pero casi vacía: noindex
        if (brand && brand.in_stock < BRAND_MIN) clean = false;  // idem para las marcas
        if ((first('marca') && !brand) || (first('cat') && !category) || (kind && !kindInfo)) clean = false;
        else {
          const kindName = active ? `Productos con ${active}` : kind && kind.charAt(0).toUpperCase() + kind.slice(1);
          const where = scope || (kind && !active ? 'belleza asiática' : '');
          const subject = [kindName, category?.name, brand?.name].filter(Boolean).join(' ') + (where ? ` (${where})` : '');
          const page = pageNumber > 1 ? `, página ${pageNumber}` : '';
          const coverName = base === '/explorar' && !brand && !kind ? COVER_TITLES[first('cat')] : undefined;
          title = `${coverName ?? subject}: precios en Chile${page}`;
          description = kind && !brand && !category
            ? `Compara precios de ${active ? `productos con ${active}` : KIND_WORDS[kind] || kind} ${section === 'dermocosmetica' ? 'de dermocosmética en farmacias y tiendas' : 'de marcas coreanas, japonesas y chinas en tiendas'} de Chile y encuentra dónde está más barato, con el historial de precios de cada producto.`
            : `Compara precios de ${subject} en tiendas de Chile y encuentra dónde está más barato, con el historial de precios de cada producto.`;
        }
      }
    }
    return {
      title, description: clip(description), alternates: { canonical },
      openGraph: { ...OG, title, description: clip(description, 200), url: canonical },
      ...(clean ? {} : { robots: { index: false, follow: true } }),
    };
  };
}
