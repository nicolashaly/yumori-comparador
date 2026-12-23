import { ApiError, site } from '../../lib/api';
import { listingPath } from '../../lib/listing-path.mjs';
import { KIND_MIN } from '../../lib/seo';
import { CatalogMetadata, Failure } from '../components';
export const metadata = { title: 'Ingredientes', description: 'Niacinamida, centella, PDRN, retinal y más: compara precios en Chile de los productos que llevan cada ingrediente.', alternates: { canonical: '/ingredientes' } };

export default async function Page() {
  let data; try { data = await site(); } catch (error) { if (error instanceof ApiError) return <Failure message={error.message} />; throw error; }
  const groups = ([['Belleza asiática', '/explorar', data.actives.asiatica], ['Dermocosmética', '/dermocosmetica', data.actives.dermocosmetica]] as const)
    .map(([title, base, rows]) => ({ title, base, rows: rows.filter(row => row.count >= KIND_MIN) })).filter(group => group.rows.length);
  return <div className="container"><div className="page-head"><h1>Ingredientes</h1><p className="muted">Elige uno y compara los productos con stock que lo mencionan. Sale de las descripciones de las tiendas: confirma la lista completa en el envase.</p></div>
    {groups.map(({ title, base, rows }) => <section className="section" key={base}><div className="section-head"><h2>{title}</h2></div>
      <div className="chips" style={{ justifyContent: 'flex-start' }}>{rows.map(row => <a className="chip" key={row.name} href={listingPath(base, { ing: row.name })}>{row.name.charAt(0).toUpperCase() + row.name.slice(1)} <span className="n">{row.count}</span></a>)}</div></section>)}
    <CatalogMetadata data={data} />
  </div>;
}
