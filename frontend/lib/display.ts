import type { Money, Product } from './api';
export function safeUrl(value: string | null) {
  if (!value || /[\x00-\x20]/.test(value)) return undefined;
  try { const u = new URL(value); return ['https:', 'http:'].includes(u.protocol) && !u.username && !u.password ? value : undefined; } catch { return undefined; }
}
export function money(value: Money | null) {
  if (!value) return 'Precio por confirmar';
  const amount = new Intl.NumberFormat('es-CL', { minimumFractionDigits: value.decimals, maximumFractionDigits: value.decimals }).format(value.amount / 10 ** value.decimals);
  return `${value.currency === 'USD' ? 'US$' : '$'}${amount}`;
}
// "2026-10-05" (día local que da la API) -> "5 oct 2026"; en UTC para que el día no se corra con la zona del servidor.
export const day = (value: string) => new Intl.DateTimeFormat('es-CL', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${value}T00:00:00Z`));
export const unitPrice = (value: NonNullable<Product['unit_price']>) => `${money(value.price)} por ${value.unit}`;
