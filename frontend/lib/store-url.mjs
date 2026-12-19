// Enlace a la tienda con utm_source=yumori: los enlaces van con noreferrer, así que sin esto la tienda no ve de dónde llegó la visita.
// No toca enlaces que ya traen su propio utm_source, ni los que no son http(s).
export function storeUrl(value) {
  let url;
  try { url = new URL(value); } catch { return value; }
  if (!['https:', 'http:'].includes(url.protocol) || url.searchParams.has('utm_source')) return value;
  url.searchParams.set('utm_source', 'yumori');
  url.searchParams.set('utm_medium', 'referral');
  return url.toString();
}
