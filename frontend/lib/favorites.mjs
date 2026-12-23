export const KEY = 'yumori:fav';
const ID = /^[0-9a-f]{10}$/;

export function validateIds(value) {
  if (!Array.isArray(value) || value.length > 10000 || value.some(id => typeof id !== 'string' || !ID.test(id))) {
    throw new Error('La lista de favoritos no es válida. Se conserva el contenido guardado.');
  }
  return [...new Set(value)];
}
export function readFavorites(storage) {
  const raw = storage.getItem(KEY);
  return raw === null ? [] : validateIds(JSON.parse(raw));
}
export function importIds(text) {
  if (text.length > 1000000) throw new Error('El archivo de favoritos es demasiado grande.');
  const value = JSON.parse(text);
  if (Array.isArray(value)) return validateIds(value);
  if (!value || value.version !== 1 || value.key !== KEY) throw new Error('Formato de favoritos desconocido.');
  return validateIds(value.ids);
}
export function exportIds(ids) {
  return JSON.stringify({ version: 1, key: KEY, ids: validateIds(ids) }, null, 2);
}
export async function resolveFavorites(ids, request) {
  const input = validateIds(ids);
  const items = new Map();
  const missing = [];
  for (let index = 0; index < input.length; index += 100) {
    const batch = input.slice(index, index + 100);
    const result = await request(batch);
    if (result?.version !== 1 || !Array.isArray(result.items) || !result.resolutions || !Array.isArray(result.missing_ids)) {
      throw new Error('Respuesta incompleta de favoritos.');
    }
    const returned = new Map();
    for (const item of result.items) {
      if (!item || !ID.test(item.id) || returned.has(item.id) || typeof item.name !== 'string') throw new Error('Respuesta inválida de favoritos.');
      returned.set(item.id, item);
    }
    if (Object.keys(result.resolutions).length !== batch.length) throw new Error('Resoluciones incompletas.');
    const expected = new Set();
    const absent = [];
    for (const requested of batch) {
      if (!Object.hasOwn(result.resolutions, requested)) throw new Error('Resoluciones incompletas.');
      const canonical = result.resolutions[requested];
      if (canonical === null) { absent.push(requested); missing.push(requested); }
      else {
        if (typeof canonical !== 'string' || !ID.test(canonical) || !returned.has(canonical)) throw new Error('Producto resuelto ausente.');
        expected.add(canonical);
        if (!items.has(canonical)) items.set(canonical, returned.get(canonical));
      }
    }
    if (returned.size !== expected.size || JSON.stringify([...absent].sort()) !== JSON.stringify([...result.missing_ids].sort())) throw new Error('Respuesta de favoritos contradictoria.');
  }
  return { ids: [...items.keys()], items: [...items.values()], missing };
}
export function commitFavorites(storage, before, after) {
  if (JSON.stringify(readFavorites(storage)) !== JSON.stringify(before)) return false;
  storage.setItem(KEY, JSON.stringify(validateIds(after)));
  return true;
}

// Precio de cada favorito al guardarlo: { id: { price, ts } }. Va aparte de la lista: si se daña o se pierde, los favoritos siguen intactos.
// shortcut: si el matching cambia un id, ese producto vuelve a contar desde la visita siguiente; pasar las resoluciones aquí si molesta.
export const PRICE_KEY = 'yumori:fav:precio';
// Solo precios chilenos confirmados y con stock: una estimación también se mueve con el dólar.
export function trackable(p) {
  return p.display_price_confirmed && !p.display_is_estimate && p.display_price?.currency === 'CLP' ? p.display_price.amount : null;
}
function readPrices(storage) {
  try {
    const value = JSON.parse(storage.getItem(PRICE_KEY));
    return Object.fromEntries(Object.entries(value ?? {}).filter(([id, m]) => ID.test(id) && Number.isInteger(m?.price) && m.price > 0 && !Number.isNaN(Date.parse(m.ts))));
  } catch { return {}; }
}
function writePrices(storage, prices) {
  try { storage.setItem(PRICE_KEY, JSON.stringify(prices)); } catch { /* sin espacio: solo se pierde la comparación */ }
}
export function rememberPrice(storage, id, price, ts) {
  const { [id]: _, ...rest } = readPrices(storage);
  writePrices(storage, price ? { ...rest, [id]: { price, ts } } : rest);
}
// Al abrir Favoritos: conserva lo anotado, anota lo que falta y olvida lo que ya no está en la lista.
export function trackPrices(storage, items, ts) {
  const saved = readPrices(storage);
  const next = Object.fromEntries(items.flatMap(p => saved[p.id] ? [[p.id, saved[p.id]]] : trackable(p) ? [[p.id, { price: trackable(p), ts }]] : []));
  writePrices(storage, next);
  return next;
}
export function priceChange(mark, p) {
  const now = trackable(p);
  return mark && now && now !== mark.price ? { amount: now - mark.price, ts: mark.ts } : null;
}
