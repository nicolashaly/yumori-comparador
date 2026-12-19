import Explorer from '../explorer';
import { Query } from '../../lib/api';
import { listingMeta } from '../../lib/seo';

// Productos con una baja real en nuestro historial (ADR-006), con su propia dirección indexable. Igual que "Ver las N ofertas" del
// inicio: belleza asiática, sin packs y por mayor descuento (api.filters lo pone por defecto con oferta=1).
export const generateMetadata = listingMeta('Ofertas de skincare y belleza asiática en Chile', 'Productos de belleza coreana, japonesa y china que bajaron de precio en tiendas de Chile, medido contra el historial de precios de Yumori y no contra el precio tachado de cada tienda.', '/ofertas', 'ofertas');
export default function Page({ searchParams }: { searchParams: Promise<Query> }) {
  return <Explorer searchParams={searchParams} base="/ofertas" title="Ofertas" forced={{ oferta: '1', seccion: 'asiatica', packs: '0' }}
    intro={<p>Bajas reales frente al precio más alto que vimos en cada tienda en los últimos días, según nuestro historial. No usamos el precio tachado de la tienda.</p>} />;
}
