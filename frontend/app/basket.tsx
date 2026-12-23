'use client';
import { useEffect, useRef, useState, type CSSProperties } from 'react';
import type { BasketItem, BasketPlan, BasketResponse, Product } from '../lib/api';
import { day, money, safeUrl } from '../lib/display';
import { storeUrl } from '../lib/store-url.mjs';
import ProductImage from './product-image';

const MAX = 30;  // basket.MAX_ITEMS en la API
const ZONES = [['rm', 'Región Metropolitana'], ['regiones', 'Otra región']];
const clp = (amount: number) => money({ amount, currency: 'CLP', decimals: 0 });
const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
type Store = BasketPlan['stores'][number];
type Photos = Map<string, Product>;

// "Menor total" solo si las demás opciones cubren lo mismo y se conocen todos sus despachos.
function badge(best: BasketPlan, plans: BasketPlan[]) {
  if (plans.some(p => p.missing.length > best.missing.length)) return 'La más completa';
  return best.unknown_shipping.length ? 'Falta confirmar despacho' : 'Menor total estimado';
}

function Thumb({ id, photos }: { id: string; photos: Photos }) {
  const p = photos.get(id);  // el nombre va al lado: la foto es decorativa
  return <span className="line-img"><ProductImage src={p?.image ?? null} alternatives={p?.image_alternatives} name="" sizes="80px" /></span>;
}
function Name({ item }: { item: BasketItem }) {
  const detail = [item.variant, item.size].filter(Boolean).join(', ');
  return <span className="line-name">{item.name}<small>{item.brand}{detail && `, ${detail}`}</small></span>;
}

function Receipt({ store, index, photos }: { store: Store; index: number; photos: Photos }) {
  const free = store.shipping?.gratis, left = store.to_free_shipping;
  return <article className="receipt" style={{ '--n': index } as CSSProperties}><div className="receipt-paper">
    <h3>{store.store_name}</h3>
    <ul>{store.items.map(item => {
      const url = safeUrl(item.url), body = <><Thumb id={item.id} photos={photos} /><Name item={item} /><span className="line-price">{money(item.price)}</span></>;
      return <li key={item.id}>{url ? <a className="line" href={storeUrl(url)} data-store={store.store} target="_blank" rel="noopener noreferrer nofollow sponsored">{body}<span className="sr-only">Ver en {store.store_name} (se abre en otra pestaña)</span></a> : <span className="line">{body}</span>}</li>;
    })}</ul>
    <dl className="receipt-sum">
      <dt className="strong">Productos</dt><dd className="strong">{money(store.subtotal)}</dd>
      <dt>Despacho</dt><dd className={store.shipping_status === 'gratis' ? 'free' : undefined}>{store.shipping_status === 'gratis' ? 'Gratis' : store.shipping_cost ? `desde ${money(store.shipping_cost)}` : 'No informado'}</dd>
    </dl>
    {free && left ? <div className="to-free">Te faltan <strong>{money(left)}</strong> para el despacho gratis<progress value={store.subtotal.amount} max={free} aria-hidden="true" /></div>
      : free && store.shipping_status !== 'gratis' ? <p className="rule">Ofrece despacho gratis sobre {clp(free)}{store.shipping?.donde ? ` en ${store.shipping.donde}` : ', pero no aclara dónde'}.</p> : null}
  </div></article>;
}

function Result({ data, photos }: { data: BasketResponse; photos: Photos }) {
  const best = data.plans[data.plans.length - 1];
  const [size, setSize] = useState(best.stores.length);
  const plan = data.plans.find(p => p.stores.length === size) ?? best;
  const count = (p: BasketPlan) => p.stores.reduce((n, s) => n + s.items.length, 0);
  const all = count(best) + best.missing.length + data.unavailable.length;
  const shipping = plan.total.amount - plan.products_total.amount, unknown = plan.unknown_shipping;
  const out = [...plan.missing.map(item => ({ item, why: 'No está en esta combinación' })), ...data.unavailable.map(item => ({ item, why: 'Sin stock confirmado en Chile' }))];
  return <>
    <fieldset><legend>¿En cuántas tiendas quieres comprar?</legend>
      <div className="ways">{data.plans.map(p => <label key={p.stores.length}><input className="sr-only" type="radio" name="tiendas" checked={p === plan} onChange={() => setSize(p.stores.length)} />
        <span className="way"><span>{plural(p.stores.length, 'tienda', 'tiendas')}</span><span className="way-total">{money(p.total)}</span><span className="muted">{count(p)} de {plural(all, 'producto', 'productos')}</span>{p === best && <span className="tag tag-best">{badge(best, data.plans)}</span>}</span>
      </label>)}</div>
    </fieldset>
    <p className="basket-note">{shipping ? `Incluye ${clp(shipping)} de despacho estimado.` : unknown.length ? '' : 'El despacho sale gratis.'}{unknown.length > 0 && <strong> Falta sumar el despacho de {new Intl.ListFormat('es').format(unknown)}: {unknown.length > 1 ? 'no informan' : 'no informa'} su costo.</strong>}</p>
    <div className="printer"><div className="receipts" key={size}>{plan.stores.map((store, i) => <Receipt key={store.store} store={store} index={i} photos={photos} />)}</div></div>
    {out.length > 0 && <div className="left-out"><h3>{out.length === 1 ? 'Queda 1 producto fuera' : `Quedan ${out.length} productos fuera`}</h3><ul>{out.map(({ item, why }) => <li className="line" key={item.id}><Thumb id={item.id} photos={photos} /><span className="line-name">{item.name}<small>{why}</small></span></li>)}</ul></div>}
    <p className="basket-terms">Es una estimación con una unidad de cada producto. El despacho depende de tu comuna y lo revisamos a mano el {day(data.shipping_reviewed)}. Si una tienda no informa su costo, para ordenar las opciones le suponemos el más caro que conocemos. Confirma precio, tamaño y despacho en la tienda antes de pagar.</p>
  </>;
}

// "¿Dónde me conviene comprar mi lista?": la combinación de tiendas la calcula la API (basket.py); aquí solo se elige qué comprar y la zona.
export default function Basket({ items }: { items: Product[] }) {
  const [off, setOff] = useState<string[]>([]);
  const [zone, setZone] = useState('rm');
  const [data, setData] = useState<BasketResponse | null>(null);
  const [message, setMessage] = useState('');
  const [started, setStarted] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const run = useRef(0);
  const ids = items.map(p => p.id).filter(id => !off.includes(id));
  const query = ids.length && ids.length <= MAX ? `ids=${ids.join(',')}&zona=${zone}` : '';
  // Después del primer cálculo, cambiar un producto o la zona recalcula solo. Lo anterior sigue a la vista, atenuado, hasta que llega lo nuevo.
  useEffect(() => {
    const mine = ++run.current;
    if (!started) return;
    if (!query) { setData(null); setMessage(''); return; }
    setMessage('Calculando…');
    const timer = setTimeout(async () => {
      try {
        const response = await fetch(`/api/basket?${query}`, { cache: 'no-store' });
        if (!response.ok) throw new Error();
        const result: BasketResponse = await response.json();
        if (mine !== run.current) return;
        setData(result); setMessage(result.plans.length ? '' : 'Ninguno de estos productos tiene hoy stock confirmado en una tienda chilena. Prueba con otros.');
      } catch { if (mine === run.current) { setData(null); setStarted(false); setMessage('No pudimos calcular porque falló la conexión. Vuelve a intentarlo.'); } }
    }, 250);
    return () => clearTimeout(timer);
  }, [query, started, attempt]);
  const busy = message === 'Calculando…';
  return <section className="basket" aria-labelledby="basket-title">
    <h2 id="basket-title" className="basket-title">¿Dónde me conviene comprar mi lista?</h2>
    <p className="basket-lead">Repartimos tus productos entre tiendas chilenas para que pagues lo menos posible, con el despacho incluido en la cuenta.</p>
    <fieldset><legend>¿Qué quieres comprar?</legend>
      <div className="picks">{items.map(p => <label className="pick" key={p.id}><input className="sr-only" type="checkbox" checked={!off.includes(p.id)} onChange={() => setOff(off.includes(p.id) ? off.filter(id => id !== p.id) : [...off, p.id])} />
        <span className="pick-img"><ProductImage src={p.image} alternatives={p.image_alternatives} name="" sizes="80px" /></span>
        <span className="pick-check" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg></span>
        <span className="pick-name">{p.name}</span></label>)}</div>
    </fieldset>
    {ids.length > MAX && <p className="basket-note">Podemos calcular hasta {MAX} productos a la vez: quita {ids.length - MAX}.</p>}
    {!ids.length && <p className="basket-note">Marca al menos un producto para calcular.</p>}
    <fieldset><legend>¿Dónde recibes?</legend>
      <div className="zones">{ZONES.map(([value, text]) => <label key={value}><input className="sr-only" type="radio" name="zona" value={value} checked={zone === value} onChange={() => setZone(value)} /><span>{text}</span></label>)}</div>
    </fieldset>
    {!started && <button type="button" className="btn btn-primary btn-lg basket-go" disabled={!query} onClick={() => { setStarted(true); setAttempt(attempt + 1); }}>Calcular mi compra</button>}
    <p role="status" aria-live="polite" className={busy && data ? 'sr-only' : message ? 'basket-note' : undefined}>{message}</p>
    {data && data.plans.length > 0 && <div className="basket-result" aria-busy={busy}><Result key={`${data.zone}${data.plans.map(p => p.stores.map(s => s.store + s.items.length)).join()}`} data={data} photos={new Map(items.map(p => [p.id, p]))} /></div>}
  </section>;
}
