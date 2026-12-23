import Explorer from '../explorer';
import { Query } from '../../lib/api';
import { listingMeta } from '../../lib/seo';

// Miniaturas y formatos de viaje (Product.mini), sueltos y en kits.
export const generateMetadata = listingMeta('Minis y formatos de viaje de belleza coreana en Chile', 'Miniaturas, travel kits y formatos de viaje de belleza asiática: prueba antes de comprar el grande y compara precios entre tiendas de Chile.', '/minis', 'minis y formatos de viaje');
export default function Page({ searchParams }: { searchParams: Promise<Query> }) {
  return <Explorer searchParams={searchParams} base="/minis" title="Minis y formatos de viaje" forced={{ mini: '1', seccion: 'asiatica', packs: 'todos' }}
    intro={<p>Para probar antes de comprar el grande, o para llevar de viaje. Por ml suelen salir más caros: en cada producto puedes comparar los tamaños.</p>} />;
}
