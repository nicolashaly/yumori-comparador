import Explorer from '../../explorer';
import { Query } from '../../../lib/api';
import { listingMeta } from '../../../lib/seo';

// Productos que volvieron a tener stock en Chile tras 3 días o más sin él (catalog.back_since).
export const generateMetadata = listingMeta('Volvió el stock: belleza coreana y asiática en Chile', 'Productos de belleza asiática que estaban agotados en las tiendas de Chile que seguimos y volvieron en los últimos 14 días.', '/novedades/stock', 'volvió el stock');
export default function Page({ searchParams }: { searchParams: Promise<Query> }) {
  return <Explorer searchParams={searchParams} base="/novedades/stock" title="Volvió el stock" forced={{ volvio: '1', seccion: 'asiatica', packs: 'todos' }}
    intro={<><p>Estuvieron 3 días o más agotados en todas las tiendas chilenas que seguimos y volvieron en los últimos 14 días.</p>
      <nav className="chips cats" aria-label="Novedades"><a className="chip" href="/novedades">Recién llegados</a><a className="chip" href="/novedades/stock" aria-current="page">Volvió el stock</a></nav></>} />;
}
