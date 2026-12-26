import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { day } from '../../../lib/display';
import { REPORTS, type Report, reportPath } from '../../../lib/reports';
import { OG } from '../../../lib/seo';

// Informe congelado de un evento (report.py). Todo el texto sale de las cifras del JSON: nada se afirma a mano.
const n = (value: number) => new Intl.NumberFormat('es-CL').format(value);
const pct = (part: number, whole: number) => (whole ? Math.round(100 * part / whole) : 0);
const list = (items: string[]) => new Intl.ListFormat('es', { type: 'conjunction' }).format(items);  // "a, b y c"
const cap = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
const SECTIONS: Record<string, string> = { asiatica: 'Belleza asiática', dermocosmetica: 'Dermocosmética' };
const year = (r: Report) => r.event.start.slice(0, 4);
const title = (r: Report) => `${r.event.name} ${year(r)}: cuánto bajaron de verdad los precios de belleza en Chile`;

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const r = REPORTS.get((await params).slug);
  if (!r) return {};
  const description = `El ${r.totals.discounted_pct}% de ${n(r.totals.listings)} productos con stock en ${r.totals.stores} tiendas chilenas bajó al menos ${r.deal_pct}% en ${r.event.name}; la baja mediana fue de ${r.totals.median_drop}%. Medido contra el historial de precios de Yumori.`;
  return { title: title(r), description, alternates: { canonical: reportPath(r.slug) }, openGraph: { ...OG, type: 'article', title: title(r), description, url: reportPath(r.slug) } };
}

function Table({ caption, head, rows }: { caption: string; head: string[]; rows: (string | number)[][] }) {
  return <div className="table-wrap"><table><caption className="sr-only">{caption}</caption>
    <thead><tr>{head.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
    <tbody>{rows.map((row, i) => <tr key={i}>{row.map((cell, j) => j ? <td key={j}>{cell}</td> : <th key={j} scope="row">{cell}</th>)}</tr>)}</tbody>
  </table></div>;
}

const rowCells = (label: string, r: { listings: number; discounted_pct: number; median_drop: number | null }) =>
  [label, n(r.listings), `${r.discounted_pct}%`, r.median_drop === null ? '—' : `${r.median_drop}%`];

export default async function Page({ params }: { params: Promise<{ slug: string }> }) {
  const r = REPORTS.get((await params).slug);
  if (!r) notFound();
  const { totals: t, after: a } = r;
  const days = Math.round((Date.parse(r.event.end) - Date.parse(r.event.opens)) / 86_400_000) + 1;
  const gaps = new Map<string, string[]>();  // tiendas sin lecturas en las semanas previas, por el día de su último precio visto
  for (const s of r.stores) if (s.before_gap && s.last_before) gaps.set(s.last_before, [...(gaps.get(s.last_before) ?? []), s.name]);
  const head = ['Publicaciones', `Bajaron ${r.deal_pct}% o más`, 'Baja mediana'];
  return <article className="container legal report">
    <div className="page-head"><h1>{title(r)}</h1>
      <p className="muted">Belleza asiática y dermocosmética en {t.stores} tiendas chilenas · del {day(r.event.opens)} al {day(r.event.end)} · datos propios de Yumori</p></div>

    <h2>En cifras</h2>
    <ul className="report-stats">
      <li><b>{t.discounted_pct}%</b> de {n(t.listings)} publicaciones con stock bajó al menos {r.deal_pct}% durante el evento.</li>
      <li><b>{t.median_drop}%</b> fue la baja mediana de las que bajaron.</li>
      <li><b>{pct(a.volvio, a.measured)}%</b> de las rebajadas ya había vuelto a su precio de antes, o a uno mayor, el {day(r.after_day)}.</li>
      {r.spread.median_pct !== null && <li><b>{r.spread.median_pct}%</b> más costaba, en la mediana, el mismo producto en la tienda más cara que en la más barata durante el evento ({n(r.spread.products)} productos en dos o más tiendas).</li>}
    </ul>
    <p>Una publicación es un producto en una tienda: {n(t.listings)} publicaciones de {n(t.products)} productos distintos. Medimos contra nuestro propio historial de precios, no contra el precio tachado que muestra cada tienda.</p>

    <h2>Cuánto bajaron</h2>
    <Table caption="Publicaciones rebajadas según cuánto bajaron" head={['Baja', 'Publicaciones', 'De las rebajadas']}
      rows={r.bands.map(b => [b.max === null ? `${b.min}% o más` : `${b.min}% a ${b.max}%`, n(b.count), `${pct(b.count, t.discounted)}%`])} />

    <h2>Por tipo de producto</h2>
    <p className="muted small">Tipos con al menos {r.kind_min} publicaciones, de más a menos publicaciones.</p>
    <Table caption="Rebajas por tipo de producto" head={['Tipo', ...head]} rows={Object.entries(r.kinds).map(([k, v]) => rowCells(cap(k), v))} />

    <h2>Belleza asiática y dermocosmética</h2>
    <Table caption="Rebajas por sección" head={['Sección', ...head]} rows={Object.entries(r.sections).map(([k, v]) => rowCells(SECTIONS[k] ?? k, v))} />

    <h2>¿Duró la rebaja?</h2>
    <p>El precio el {day(r.after_day)} de las {n(a.measured)} publicaciones rebajadas:</p>
    <Table caption="Precio después del evento" head={['Después del evento', 'Publicaciones', 'De las rebajadas']} rows={[
      ['Igual o más barato que en el evento', n(a['igual-o-menos']), `${pct(a['igual-o-menos'], a.measured)}%`],
      ['Subió, pero sin llegar al precio de antes', n(a.subio), `${pct(a.subio, a.measured)}%`],
      ['Volvió al precio de antes, o a uno mayor', n(a.volvio), `${pct(a.volvio, a.measured)}%`],
      ['Sin stock', n(a['sin-stock']), `${pct(a['sin-stock'], a.measured)}%`]]} />

    <h2>Por tienda</h2>
    <p className="muted small">En orden alfabético. No es un ranking: cada tienda vende productos distintos y en cantidades distintas.</p>
    <Table caption="Rebajas por tienda" head={['Tienda', ...head, 'Días leídos en el evento', 'Precio de antes']}
      rows={r.stores.map(s => [...rowCells(s.name, s), `${s.read_days.length} de ${days}`, s.before_gap && s.last_before ? `El último que vimos (${day(s.last_before)})` : `Máximo de ${r.reference_days} días previos`])} />

    <h2>Cómo medimos</h2>
    <ul>
      <li>Leemos una vez al día el catálogo público de cada tienda (<a className="link" href="/bot">cómo leemos</a>). Solo cuenta lo que vimos los días en que leímos cada tienda.</li>
      <li>{r.event.name} fue del {day(r.event.start)} al {day(r.event.end)}. Contamos desde el {day(r.event.opens)} porque muchas tiendas adelantaron sus rebajas.</li>
      <li><b>Precio de antes:</b> el más alto que vimos en los {r.reference_days} días previos al {day(r.event.opens)}, la misma regla de las ofertas del sitio.</li>
      <li><b>Precio del evento:</b> el más bajo que vimos con stock durante el evento. Una publicación bajó si ese precio es al menos {r.deal_pct}% menor que el de antes.</li>
      <li>No cuentan los productos sin stock ni los precios que parecen errores de carga (bajas o alzas extremas de un día para otro).</li>
    </ul>

    <h2>Limitaciones</h2>
    <ul>
      {r.missing_days.length > 0 && <li>No hubo lecturas el {list(r.missing_days.map(day))}: una rebaja que duró solo esos días no aparece.</li>}
      {[...gaps].map(([last, names]) => <li key={last}>No leímos {list(names)} en las dos semanas previas: su precio de antes es el último que vimos, del {day(last)}. Una rebaja que empezó entre esa fecha y el evento puede contarse como del evento.</li>)}
      {r.excluded.length > 0 && <li>No incluye {list(r.excluded)}: solo podemos leer una parte de su catálogo cada día, así que no sabemos qué precios seguían vigentes.{r.corrected && ` La primera versión sí las contaba; lo corregimos el ${day(r.corrected)}.`}</li>}
      <li>Leemos una vez al día: una oferta de pocas horas puede no aparecer.</li>
      <li>El mismo producto se reconoce entre tiendas por su nombre y tamaño, y puede haber errores.</li>
      <li>Yumori no participa oficialmente en {r.event.name} y las tiendas no pagan por aparecer.</li>
    </ul>

    <h2>Cómo citar</h2>
    <p>Fuente: Yumori (yumori.cl), con datos propios de precios de {t.stores} tiendas chilenas, {day(r.event.opens)} al {day(r.after_day)}.</p>
  </article>;
}
