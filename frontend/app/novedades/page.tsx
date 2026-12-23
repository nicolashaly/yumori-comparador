import Explorer from '../explorer';
import { Query } from '../../lib/api';
import { listingMeta } from '../../lib/seo';

// Productos que aparecieron hace 14 días o menos en una tienda que ya seguíamos (catalog.new_since).
export const generateMetadata = listingMeta('Novedades de belleza coreana y asiática en Chile', 'Los productos de belleza asiática que aparecieron en los últimos 14 días en las tiendas de Chile que seguimos, con su precio en cada una.', '/novedades', 'recién llegados');
export default function Page({ searchParams }: { searchParams: Promise<Query> }) {
  return <Explorer searchParams={searchParams} base="/novedades" title="Recién llegados" forced={{ nuevo: '1', seccion: 'asiatica', packs: 'todos' }}
    intro={<><p>Productos que vimos por primera vez en los últimos 14 días. Pueden ser nuevos solo para la tienda, no para la marca.</p>
      <nav className="chips cats" aria-label="Novedades"><a className="chip" href="/novedades" aria-current="page">Recién llegados</a><a className="chip" href="/novedades/stock">Volvió el stock</a></nav></>} />;
}
