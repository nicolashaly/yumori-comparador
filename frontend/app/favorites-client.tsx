'use client';
import { useEffect, useRef, useState } from 'react';
import type { FavoritesResponse, Product } from '../lib/api';
import Basket from './basket';
import Card from './product-card';
import { CHANGED, changed } from './favorite-controls';
export { FavoriteButton, FavoriteCount } from './favorite-controls';
import { MAX_COMPARE } from '../lib/compare.mjs';
import { money } from '../lib/display';
import { KEY, commitFavorites, priceChange, readFavorites, resolveFavorites, trackPrices, type PriceMark } from '../lib/favorites.mjs';
import { seenDay } from '../lib/seen-day.mjs';


async function batch(ids: string[]): Promise<FavoritesResponse> {
  const response = await fetch(`/api/favorites?ids=${encodeURIComponent(ids.join(','))}`, { cache: 'no-store' });
  if (!response.ok) throw new Error('Sin conexión: no se pudieron cargar los favoritos.');
  return response.json();
}
function changeNote(p: Product, mark?: PriceMark) {
  const change = priceChange(mark, p);
  return change ? `${change.amount < 0 ? 'Bajó' : 'Subió'} ${money({ amount: Math.abs(change.amount), currency: 'CLP', decimals: 0 })} desde el ${seenDay(change.ts)}` : undefined;
}
function CompareForm({ items }: { items: Product[] }) {
  const [picked, setPicked] = useState<string[]>([]);
  const chosen = picked.filter(id => items.some(p => p.id === id));
  return <details className="compare-form"><summary>Comparar productos lado a lado</summary><form action="/comparar">
    <fieldset className="choices"><legend>Elige 2 o {MAX_COMPARE}</legend>{items.map(p => <label key={p.id}><input type="checkbox" name="producto" value={p.id} checked={chosen.includes(p.id)} disabled={chosen.length >= MAX_COMPARE && !chosen.includes(p.id)}
      onChange={() => setPicked(chosen.includes(p.id) ? chosen.filter(id => id !== p.id) : [...chosen, p.id])} /><span className="chip">{p.name}</span></label>)}</fieldset>
    <button className="btn btn-primary" type="submit" disabled={chosen.length < 2}>Comparar</button></form></details>;
}
export default function Favorites() {
  const [items, setItems] = useState<Product[]>([]);
  const [marks, setMarks] = useState<Record<string, PriceMark>>({});
  const [message, setMessage] = useState('Cargando favoritos…');
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(false);
  const active = useRef(false);
  const pending = useRef(false);
  const mounted = useRef(false);
  const loadRef = useRef<() => Promise<void>>(async () => {});
  loadRef.current = async () => {
    if (active.current) { pending.current = true; return; }
    active.current = true; setBusy(true); setRetry(false);
    try {
      const before = readFavorites(localStorage);
      const result = await resolveFavorites(before, batch);
      if (!mounted.current) return;
      if (!commitFavorites(localStorage, before, result.ids)) { pending.current = true; return; }
      setMarks(trackPrices(localStorage, result.items, new Date().toISOString()));
      setItems(result.items);
      setMessage(result.ids.length ? (result.missing.length ? `${result.missing.length} productos ya no aparecen en el catálogo.` : '') : 'Todavía no guardas ningún producto.');
      // La página pinta primero y los botones reciben la nueva lista.
      changed(); pending.current = false;
    } catch {
      if (mounted.current) { setMessage('Sin conexión o almacenamiento no disponible: no se pudieron cargar tus favoritos. La lista guardada se conserva. Puedes reintentar.'); setRetry(true); }
    } finally {
      active.current = false;
      if (mounted.current) { setBusy(false); if (pending.current) { pending.current = false; void loadRef.current(); } }
    }
  };
  useEffect(() => {
    mounted.current = true;
    const update = () => { void loadRef.current(); };
    const storage = (event: StorageEvent) => { if (event.key === KEY || event.key === null) update(); };
    update(); window.addEventListener(CHANGED, update); window.addEventListener('storage', storage);
    return () => { mounted.current = false; window.removeEventListener(CHANGED, update); window.removeEventListener('storage', storage); };
  }, []);
  return <div className="container"><div className="page-head"><h1>Favoritos</h1><p>Guardados en este navegador y en esta dirección del sitio.</p></div>{items.length > 0 && <Basket items={items} />}{items.length > 1 && <CompareForm items={items} />}<div className="grid" aria-busy={busy}>{items.map(p => <Card p={p} key={p.id} note={changeNote(p, marks[p.id])} />)}</div><p role="status" aria-live="polite">{message}</p>{retry && <button className="btn btn-soft" type="button" disabled={busy} onClick={() => void loadRef.current()}>Reintentar</button>}</div>;
}

