import { notFound, permanentRedirect } from 'next/navigation';
import Explorer from './explorer';
import { Query, site } from '../lib/api';
import { listingPath, slugify } from '../lib/listing-path.mjs';
import { listingMeta } from '../lib/seo';

// Las dos secciones con rutas limpias (ver lib/listing-path.mjs): lo que /explorar y /dermocosmetica fijan y su metadata.
const SECTIONS = {
  '/explorar': { section: 'asiatica', title: 'Explorar', forced: { seccion: 'asiatica', packs: '0' },
    meta: listingMeta('Explorar productos de belleza asiática', 'Explora productos de belleza coreana, japonesa y china y compara sus precios en tiendas de Chile.', '/explorar') },
  '/dermocosmetica': { section: 'dermocosmetica', title: 'Dermocosmética', forced: { seccion: 'dermocosmetica', packs: '0' },
    meta: listingMeta('Dermocosmética en Chile: precios', 'Dermocosmética en farmacias y tiendas de Chile: compara precios de marcas como Eucerin, La Roche-Posay o CeraVe.', '/dermocosmetica', 'dermocosmética') },
} as const;
type Base = keyof typeof SECTIONS;
type Props = { searchParams: Promise<Query> };

// /explorar y /dermocosmetica: la forma vieja de una marca, tipo, categoría o ingrediente solo (?marca=cosrx) redirige con 308 a su ruta limpia.
export function sectionListing(base: Base) {
  const { title, forced, meta } = SECTIONS[base];
  return {
    generateMetadata: meta,
    Page: async ({ searchParams }: Props) => {
      const path = listingPath(base, await searchParams, forced);
      if (path !== base && !path.startsWith(`${base}?`)) permanentRedirect(path);
      return <Explorer searchParams={searchParams} base={base} title={title} forced={forced} />;
    },
  };
}

// /marcas/cosrx, /tipos/protector-solar, /dermocosmetica/categorias/facial…: el listado de la sección con ese parámetro puesto.
// Una marca, tipo o categoría que no existe es un 404. Sin catálogo (API caída) se usa el slug tal cual: Explorer muestra el error
// y listingMeta pone noindex, así una caída no se ve como 404 para los buscadores.
export function cleanListing(base: Base, key: 'marca' | 'tipo' | 'cat' | 'ing') {
  const { section, title, forced, meta } = SECTIONS[base];
  type Clean = Props & { params: Promise<{ slug: string }> };
  const withValue = async ({ params, searchParams }: Clean): Promise<Query> => {
    const { slug } = await params, data = await site().catch(() => null);
    const value = !data ? slug
      : key === 'marca' ? data.brands[section].some(b => b.slug === slug) && slug
      : key === 'cat' ? data.categories.some(c => c.slug === slug) && slug
      : (key === 'ing' ? data.actives : data.kinds)[section].find(k => slugify(k.name) === slug)?.name;
    if (!value) notFound();
    return { ...await searchParams, [key]: value };
  };
  return {
    generateMetadata: (props: Clean) => meta({ searchParams: withValue(props) }),
    Page: (props: Clean) => <Explorer searchParams={withValue(props)} base={base} title={title} forced={forced} />,
  };
}
