import Explorer from '../explorer';
import { Query } from '../../lib/api';
import { listingMeta } from '../../lib/seo';

// Sets y kits que sirven de regalo (Product.gift), con topes de presupuesto. Los topes son el filtro max de siempre.
export const generateMetadata = listingMeta('Regalos de belleza coreana: sets y kits por presupuesto', 'Sets y kits de skincare y maquillaje asiático para regalar, con topes de $10.000, $20.000 y $30.000. Compara precios entre tiendas de Chile.', '/regalos', 'regalos');
export default async function Page({ searchParams }: { searchParams: Promise<Query> }) {
  const { max: chosen } = await searchParams;
  return <Explorer searchParams={searchParams} base="/regalos" title="Regalos" forced={{ regalo: '1', seccion: 'asiatica', packs: '1' }}
    intro={<><p>Sets y kits con stock. El precio no incluye despacho: confirma con la tienda si llega a tiempo.</p>
      <nav className="chips cats" aria-label="Presupuesto">{[10000, 20000, 30000, 50000].map(max => <a className="chip" key={max} aria-current={chosen === String(max) ? 'page' : undefined} href={`/regalos?max=${max}`}>Hasta ${max.toLocaleString('es-CL')}</a>)}</nav></>} />;
}
