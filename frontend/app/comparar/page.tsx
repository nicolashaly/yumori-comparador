import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { ApiError, product, queryString, suggestions, type Detail, type Product, type ProductResponse, type Query } from '../../lib/api';
import { best, compareIds, MAX_COMPARE } from '../../lib/compare.mjs';
import { day, unitPrice } from '../../lib/display';
import { CatalogMetadata, Failure, Price, TIMING } from '../components';
import ProductImage from '../product-image';

// Fuera de buscadores: cada combinación repite lo que ya dicen las fichas.
export const metadata: Metadata = { title: 'Comparar productos', description: 'Compara hasta 3 productos lado a lado: precio, tamaño, valoraciones e ingredientes.', robots: { index: false, follow: true } };

const path = (ids: string[]) => `/comparar?${queryString({ producto: ids })}`;
const sub = (p: Product) => [p.brand, p.variant, p.size].filter(Boolean).join(' · ');

export default async function Page({ searchParams }: { searchParams: Promise<Query> }) {
  const { producto, q } = await searchParams, search = (Array.isArray(q) ? q[0] : q)?.trim().slice(0, 100) ?? '';
  const asked = compareIds(producto);
  let found: ProductResponse[], results;
  try {
    const loaded = await Promise.all(asked.map(id => product(id).catch(error => { if (error instanceof ApiError && error.status === 404) return null; throw error; })));
    found = loaded.filter(row => row !== null).filter((row, i, all) => all.findIndex(other => other.canonical_id === row.canonical_id) === i);
    results = search ? await suggestions(search) : null;
  } catch (error) { if (error instanceof ApiError) return <Failure message={error.message} />; throw error; }
  const items = found.map(row => row.product), ids = found.map(row => row.canonical_id);
  const options = (results ? results.items : items.flatMap(p => p.related)).filter((p, i, all) => !ids.includes(p.id) && all.findIndex(other => other.id === p.id) === i).slice(0, 6);

  const cheapest = best(items.map(p => p.display_price_confirmed ? p.display_price?.amount : null));
  const units = new Set(items.map(p => p.unit_price?.unit).filter(Boolean));
  const cheapestUnit = best(items.map(p => units.size === 1 ? p.unit_price?.price.amount : null));  // ml y g no se comparan entre sí
  const lowest = <span className="tag tag-best">El más bajo</span>;
  const rows: [string, (p: Detail, i: number) => ReactNode][] = [
    ['Precio', (p, i) => p.display_price && <><b className="compare-price">{p.display_is_estimate && '≈ '}<Price value={p.display_price} /></b>
      {cheapest[i] && lowest}{p.display_is_estimate ? <small>Estimado, sin envío</small> : !p.display_price_confirmed && <small>Precio por confirmar</small>}</>],
    ['Precio por ml o g', (p, i) => p.unit_price && <>{unitPrice(p.unit_price)}{cheapestUnit[i] && lowest}</>],
    ['Dónde está ese precio', p => p.best_store_ids.length > 0 && p.domestic_offers.filter(offer => p.best_store_ids.includes(offer.store)).map(offer => offer.store_name).join(', ')],
    ['Con stock en Chile', p => { const n = p.domestic_offers.filter(offer => offer.status === 'available').length; return n ? `${n} ${n === 1 ? 'tienda' : 'tiendas'}` : 'Sin stock confirmado'; }],
    ['¿Es buen momento?', p => p.timing && TIMING[p.timing.verdict][1]],
    ['Precio más bajo que vimos', p => p.history_low && <><Price value={p.history_low.price} /><small>{p.history_low.current ? 'vigente hoy' : day(p.history_low.since_day)}</small></>],
    ['Valoración', p => p.rating && <>★ {p.rating.value.toLocaleString('es-CL', { maximumFractionDigits: 1 })}<small>{p.rating.reviews.toLocaleString('es-CL')} reseñas en {p.rating.store}</small></>],
    ['Tipo', p => p.kind && p.kind[0].toUpperCase() + p.kind.slice(1)],
    ['Tamaño', p => p.size && `${p.size}${p.mini ? ' (mini)' : ''}`],
    ['Las tiendas lo indican para', p => p.skin.join(', ')],
    ['Mencionan', p => p.actives.join(', ')],
  ];
  return <div className="container">
    <div className="page-head"><h1>Comparar productos</h1><p className="muted">Hasta {MAX_COMPARE} productos lado a lado, con los datos que publican las tiendas.</p></div>
    {asked.length > ids.length && <p className="muted small" role="status">Algún producto ya no aparece en el catálogo o estaba repetido.</p>}
    {items.length > 0 && <table className="compare" data-count={items.length}>
      <thead><tr><td />{items.map((p, i) => <th scope="col" key={ids[i]} data-product-id={ids[i]}>
        <a href={`/p/${ids[i]}`}><span className="compare-img"><ProductImage src={p.image} alternatives={p.image_alternatives} name="" sizes="160px" /></span>{p.name}</a>
        <small className="muted">{[p.brand, p.variant].filter(Boolean).join(' · ')}</small>
        <a className="link small" href={path(ids.filter(id => id !== ids[i]))} aria-label={`Quitar ${p.name} de la comparación`}>Quitar</a></th>)}</tr></thead>
      <tbody>{rows.slice(0, items.length > 1 ? undefined : 1).map(([label, cell]) => [label, items.map(cell)] as const).filter(([, cells]) => cells.some(Boolean)).map(([label, cells]) => <tr key={label}>
        <th scope="row">{label}</th>{cells.map((cell, i) => <td key={ids[i]}>{cell || <span className="muted">Sin datos</span>}</td>)}</tr>)}</tbody>
    </table>}
    {items.length < MAX_COMPARE && <section className="compare-add" aria-labelledby="agregar">
      <h2 id="agregar">{items.length ? 'Agrega otro producto' : 'Elige el primer producto'}</h2>
      <form action="/comparar">{ids.map(id => <input type="hidden" name="producto" value={id} key={id} />)}
        <label className="sr-only" htmlFor="compare-q">Buscar un producto para comparar</label><input id="compare-q" className="field" type="search" name="q" defaultValue={search} placeholder="Busca por nombre o marca" maxLength={100} required />
        <button className="btn btn-soft" type="submit">Buscar</button></form>
      {options.length > 0 && <>{!search && <p className="muted small">Del mismo tipo:</p>}<ul>{options.map(p => <li key={p.id}><a href={path([...ids, p.id])}>
        <span className="compare-thumb"><ProductImage src={p.image} alternatives={p.image_alternatives} name="" sizes="160px" /></span><span><b>{p.name}</b><small className="muted">{sub(p)}</small></span><Price value={p.display_price} /></a></li>)}</ul></>}
      {search && !options.length && <p role="status">No encontramos otros productos con «{search}».</p>}
    </section>}
    {items.length > 1 && <p className="muted small compare-note">Los precios no incluyen despacho. «Sin datos» significa que las tiendas no lo publican o que nos falta historial, no que el producto no lo tenga.</p>}
    {found[0] && <CatalogMetadata data={found[0]} />}
  </div>;
}
