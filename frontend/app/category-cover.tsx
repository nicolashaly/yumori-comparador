import type { CoverResponse } from '../lib/api';
import { listingPath } from '../lib/listing-path.mjs';
import { Card } from './components';
import ProductImage from './product-image';

// Categorías con portada: lo que va antes del listado cuando se abren sin filtros (api.cover).
export const COVERS: Record<string, string> = { maquillaje: 'Todo el maquillaje', cabello: 'Todo para el cabello' };
const ROWS = {
  ofertas: { title: 'Bajaron de precio', href: (cat: string) => `/ofertas?cat=${cat}` },
  novedades: { title: 'Recién llegados', href: (cat: string) => `/novedades?cat=${cat}` },
  diferencia: { title: 'Mismo producto, distinto precio', href: (cat: string) => `/explorar?cat=${cat}&multi=1&orden=ahorro` },
};
const label = (kind: string) => { const name = kind === 'producto para el cabello' ? 'otros' : kind.replace(/^producto para /, ''); return name.charAt(0).toUpperCase() + name.slice(1); };

export default function CategoryCover({ data }: { data: CoverResponse }) {
  return <>
    <nav className="kind-tiles" aria-label="Tipos de producto">{data.kinds.map(({ name, count, product }) =>
      <a className="kind-tile" key={name} href={listingPath('/explorar', { tipo: name })}>
        <span className="kind-img">{product && <ProductImage src={product.image} alternatives={product.image_alternatives} name="" sizes="80px" />}</span>
        <span><b>{label(name)}</b><small className="muted">{count.toLocaleString('es-CL')} productos</small></span></a>)}</nav>
    <nav className="chips cats" aria-label="Marcas">{data.brands.map(brand => <a className="chip" key={brand.slug} href={`/explorar?cat=${data.category}&marca=${encodeURIComponent(brand.slug)}`}>{brand.name} <span className="n">{brand.count}</span></a>)}</nav>
    {data.rows.map(row => <section className="cover-row" key={row.key}>
      <div className="section-head"><h2>{ROWS[row.key].title}</h2><a className="link" href={ROWS[row.key].href(data.category)} aria-label={`Ver más: ${ROWS[row.key].title}`}>Ver {row.total}</a></div>
      <div className="deals-track">{row.items.map(product => <Card key={product.id} p={product} />)}</div>
    </section>)}
    <h2 className="cover-all">{COVERS[data.category]}</h2>
  </>;
}
