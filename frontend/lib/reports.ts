import blackFriday2026 from '../content/informes/black-friday-2026.json';

// Informes congelados que genera `python report.py <evento> <año> <día después>`: cifras agregadas, nunca precios por producto y tienda.
type Row = { listings: number; discounted: number; discounted_pct: number; median_drop: number | null };
export type Report = {
  slug: string; event: { name: string; start: string; end: string; opens: string };
  reference_days: number; deal_pct: number; kind_min: number; after_day: string; generated: string;
  totals: Row & { products: number; stores: number };
  bands: { min: number; max: number | null; count: number }[];
  after: { measured: number; 'igual-o-menos': number; subio: number; volvio: number; 'sin-stock': number };
  spread: { products: number; median_pct: number | null };
  sections: Record<string, Row>; kinds: Record<string, Row>;
  stores: (Row & { store: string; name: string; read_days: string[]; last_before: string | null; before_gap: boolean })[];
  missing_days: string[];
  excluded: string[];  // tiendas que solo se leen en parte (db.PARTIAL): no se sabe qué productos se vieron durante el evento
  corrected?: string;  // día en que se corrigieron las cifras ya publicadas
};
// Map y no objeto: un slug de la URL como "constructor" o "__proto__" no debe encontrar nada heredado.
export const REPORTS = new Map<string, Report>([[blackFriday2026.slug, { ...blackFriday2026, corrected: '2026-12-24' } as Report]]);
export const reportPath = (slug: string) => `/informes/${slug}`;
