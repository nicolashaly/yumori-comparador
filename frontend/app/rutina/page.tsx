import type { Metadata } from 'next';
import { ApiError, queryString, routine, type Query, type RoutineProduct } from '../../lib/api';
import { listingPath } from '../../lib/listing-path.mjs';
import { OG } from '../../lib/seo';
import { CatalogMetadata, Failure, Price } from '../components';
import { SaveAll } from '../favorite-controls';
import ProductImage from '../product-image';

type Props = { searchParams: Promise<Query> };
const title = 'Arma tu rutina de skincare coreano', description = 'Una guía para armar tu rutina según tu tipo de piel y tu presupuesto: limpiador, tónico, sérum, crema y protector solar con los precios de las tiendas de Chile.';
export async function generateMetadata({ searchParams }: Props): Promise<Metadata> {
  const plain = !Object.keys(await searchParams).length;  // cada combinación es la misma página: solo se indexa la portada
  return { title, description, alternates: { canonical: '/rutina' }, openGraph: { ...OG, title, description, url: '/rutina' }, ...(plain ? {} : { robots: { index: false, follow: true } }) };
}

// Cómo se nota cada piel y qué hace cada paso: orientación general, nunca un diagnóstico ni una promesa.
const FEELS: Record<string, string> = { grasa: 'Brilla en toda la cara', seca: 'Se siente tirante', mixta: 'Brilla en frente y nariz', sensible: 'Se irrita con facilidad', normal: 'Ni grasa ni tirante', acneica: 'Le salen granitos seguido' };
const STEPS = [['limpiador', 'Limpiador', 'Saca el protector, la grasa y la suciedad. Mañana y noche.'], ['tonico', 'Tónico', 'Hidrata y prepara la piel después de limpiar.'], ['serum', 'Sérum', 'Más concentrado. Va antes de la crema.'],
  ['crema', 'Crema', 'Ayuda a retener la hidratación. Mañana y noche.'], ['solar', 'Protector solar', 'El último paso, solo de día.']];
const HOW = Object.fromEntries(STEPS.map(([slug, , text]) => [slug, text]));
const why = ({ product, skin_named, stores_in_stock }: RoutineProduct, skin: string) => [
  skin_named ? `Las tiendas lo indican para ${skin}` : 'Las tiendas dicen que es para todo tipo de piel',
  stores_in_stock > 1 ? `en ${stores_in_stock} tiendas` : 'en 1 tienda',
  product.rating && `★ ${product.rating.value.toLocaleString('es-CL', { maximumFractionDigits: 1 })} (${product.rating.reviews.toLocaleString('es-CL')})`].filter(Boolean).join(' · ');

export default async function Page({ searchParams }: Props) {
  const { piel, presupuesto, producto } = await searchParams;
  let data; try { data = await routine({ piel, presupuesto, producto }); } catch (error) { if (error instanceof ApiError) return <Failure message={error.message} />; throw error; }
  const skin = data.skins.find(row => row.slug === data.skin)?.name.toLowerCase() ?? '';
  const chosen = data.steps.filter(step => step.choice).map(step => ({ slug: step.slug, id: step.choice!.product.id, product: step.choice!.product }));
  const swap = (slug: string, id: string) => `/rutina?${queryString({ piel: data.skin!, presupuesto: String(data.budget.amount), producto: [...chosen.filter(row => row.slug !== slug).map(row => row.id), id] })}#pasos`;
  const over = data.total.amount - data.budget.amount;
  const money = (amount: number) => <Price value={{ ...data.total, amount }} />;
  const photo = (product: RoutineProduct['product'], sizes: string) => <ProductImage src={product.image} alternatives={product.image_alternatives} name="" sizes={sizes} />;
  return <div className="container">
    <div className="page-head"><h1>Arma tu rutina</h1><p className="muted">Cuéntanos cómo es tu piel y cuánto quieres gastar. Te sugerimos un producto con stock para cada paso, como punto de partida.</p></div>
    <div className="routine">
    <div className="routine-side"><form action="/rutina#pasos" className="routine-form">
      <fieldset className="choices skins"><legend>¿Cómo es tu piel?</legend>{data.skins.map(row => <label key={row.slug}><input type="radio" name="piel" value={row.slug} required defaultChecked={row.slug === data.skin} /><span className="skin"><b>{row.name.replace(/^Piel (con )?/, '').replace(/^./, c => c.toUpperCase())}</b><small>{FEELS[row.slug]}</small></span></label>)}</fieldset>
      <fieldset className="choices budgets"><legend>¿Cuánto quieres gastar en total?</legend>{data.budgets.map(row => <label key={row.amount}><input type="radio" name="presupuesto" value={row.amount} defaultChecked={row.amount === data.budget.amount} /><span className="chip"><Price value={row} /></span></label>)}</fieldset>
      <button className="btn btn-primary btn-lg" type="submit">{data.skin ? 'Actualizar mi rutina' : 'Armar mi rutina'}</button>
    </form>
    {/* Siempre visible, con o sin rutina, y antes de los productos: es una guía (docs/site/features.md) */}
    <p className="guide-note" role="note"><b>Esto es una guía, no una receta.</b> No todas las pieles reaccionan igual: lo que le sirve a una persona puede irritar a otra. Prueba cada producto en una zona pequeña y agrégalos de a uno. Si tienes acné, rosácea u otra condición, consulta a dermatología.</p></div>
    {data.skin ? <section id="pasos" aria-labelledby="rutina-titulo">
      <div className="shelf"><h2 id="rutina-titulo">Tu rutina para {skin}</h2>
        {chosen.length > 0 && <><div className="shelf-row" aria-hidden="true">{chosen.map(row => <a key={row.slug} href={`/p/${row.id}`} tabIndex={-1} data-step={row.slug}>{photo(row.product, '160px')}</a>)}</div>
        <div className="routine-total"><div><p><b>{money(data.total.amount)}</b> <span className="muted small">{over > 0 ? <>te pasas en {money(over)}</> : <>de {money(data.budget.amount)}</>}, sin despacho</span></p>
          <progress max={data.budget.amount} value={Math.min(data.total.amount, data.budget.amount)} aria-label="Parte de tu presupuesto que usa la rutina" /></div><SaveAll key={chosen.map(row => row.id).join()} ids={chosen.map(row => row.id)} /></div></>}</div>
      <ol className="steps">{data.steps.map(step => <li className="step" key={step.slug} data-step={step.slug}>
        {step.choice && <a className="step-img" href={`/p/${step.choice.product.id}`} tabIndex={-1} aria-hidden="true">{photo(step.choice.product, '160px')}</a>}
        <div className="step-body"><h3>{step.name}</h3><p className="step-how">{HOW[step.slug]}</p>
          {step.choice ? <><p className="step-name"><a href={`/p/${step.choice.product.id}`}>{step.choice.product.name}</a></p>
            <p className="muted small">{[step.choice.product.brand, step.choice.product.size].filter(Boolean).join(' · ')}</p><p className="muted small">{why(step.choice, skin)}</p></>
            : <p className="muted small">{step.alternatives.length ? 'No cabe en tu presupuesto. Puedes agregarlo igual.' : `No encontramos uno con stock para ${skin}.`}</p>}</div>
        {step.choice && <p className="step-price"><Price value={step.choice.product.display_price} /></p>}
        {step.alternatives.length > 0 && <details className="step-swap"><summary>{step.choice ? 'Cambiar' : 'Ver opciones'}</summary><ul>{step.alternatives.map(row => <li key={row.product.id}>
          <a href={swap(step.slug, row.product.id)}><span className="swap-img">{photo(row.product, '80px')}</span><span><b>{row.product.name}</b><span className="muted small">{[row.product.brand, row.product.size].filter(Boolean).join(' · ')}</span></span><Price value={row.product.display_price} /></a></li>)}</ul></details>}
      </li>)}</ol>
      <div className="muted small routine-notes"><p><b>Cómo elegimos.</b> Solo entran productos con stock en Chile cuyas tiendas mencionan tu tipo de piel. Preferimos los que lo nombran, están en más tiendas y tienen mejores reseñas. Nadie paga por aparecer.</p>
        <p><b>Qué dejamos fuera.</b> Retinol, ácidos exfoliantes y microagujas: conviene incorporarlos de a poco y no combinarlos sin saber. Si los buscas, míralos en <a className="link" href={listingPath('/explorar', { ing: 'retinol' })}>retinol</a> o <a className="link" href="/ingredientes">por ingrediente</a>.</p></div>
    </section> : <section className="routine-intro" aria-labelledby="pasos-titulo"><h2 id="pasos-titulo">Cinco pasos, en este orden</h2>
      <ol>{STEPS.map(([slug, name, text]) => <li key={slug} data-step={slug}><div><h3>{name}</h3><p>{text}</p></div></li>)}</ol></section>}
    </div>
    <CatalogMetadata data={data} />
  </div>;
}
