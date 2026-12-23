import type { Metadata } from 'next';
import { headers } from 'next/headers';
import './original.css';
import './style.css';
import SiteHeader from './site-header';
import { site } from '../lib/api';
import { LEGAL_VISIBLE } from './legal-page';
export const dynamic = 'force-dynamic';
import { INDEXABLE, KIND_MIN, OG, SITE_DESC, SITE_URL } from '../lib/seo';
import { listingPath } from '../lib/listing-path.mjs';
import Analytics from './analytics';
import { REPORTS, reportPath } from '../lib/reports';
const verification = process.env.GOOGLE_SITE_VERIFICATION;
const gaId = process.env.GA_MEASUREMENT_ID;  // vacío = sin analítica (piloto y desarrollo)
export const metadata: Metadata = {
  ...(INDEXABLE && { metadataBase: new URL(SITE_URL) }),
  title: { default: INDEXABLE ? 'Yumori · Compara precios de skincare y belleza en Chile' : 'Yumori · Piloto', template: '%s · Yumori' },
  description: SITE_DESC,
  robots: INDEXABLE ? { index: true, follow: true } : { index: false, follow: false },
  openGraph: OG,
  twitter: { card: 'summary_large_image' },
  ...(verification && { verification: { google: verification } }),
};
// Enlaces del pie: llevan a los listados indexables desde cualquier página (antes el pie no tenía ninguno).
// Marcas y tipos por cantidad de productos, como en el menú; las tiendas no se listan para no mostrar preferencia.
function FooterLinks({ data }: { data: NonNullable<Awaited<ReturnType<typeof site>>> }) {
  const kinds = [...data.kinds.asiatica].filter(k => k.count >= KIND_MIN).sort((a, b) => b.count - a.count).slice(0, 8);
  const cap = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
  const column = (title: string, links: [string, string][]) => links.length > 0 && <div><h2>{title}</h2><ul>{links.map(([href, label]) => <li key={href}><a href={href}>{label}</a></li>)}</ul></div>;
  return <nav className="footer-links" aria-label="Explorar Yumori">
    {column('Categorías', data.categories.filter(c => c.count).map(c => [listingPath('/explorar', { cat: c.slug }), c.name]))}
    {column('Tipos de producto', kinds.map(k => [listingPath('/explorar', { tipo: k.name }), cap(k.name)]))}
    {column('Marcas', [...data.home.top_brands.slice(0, 8).map(b => [listingPath('/explorar', { marca: b.slug }), b.name] as [string, string]), ['/marcas', 'Todas las marcas']])}
    {column('Yumori', [['/explorar', 'Explorar'], ['/ofertas', 'Ofertas'], ['/novedades', 'Novedades'], ['/packs', 'Packs'], ['/minis', 'Minis'], ['/regalos', 'Regalos'], ['/rutina', 'Arma tu rutina'], ['/comparar', 'Comparar productos'], ...(data.home.section_counts.dermocosmetica > 0 ? [['/dermocosmetica', 'Dermocosmética'] as [string, string]] : []), ['/tiendas', 'Tiendas'], ...[...REPORTS.values()].map(r => [reportPath(r.slug), `Informe ${r.event.name} ${r.event.start.slice(0, 4)}`] as [string, string]), ['/bot', 'YumoriBot']])}
  </nav>;
}
export default async function Layout({ children }: { children: React.ReactNode }) {
  const data = await site().catch(() => null);
  const stamp = data?.catalog_last_update;
  const nonce = (await headers()).get('Content-Security-Policy')?.match(/'nonce-([^']+)'/)?.[1];
  return <html lang="es-CL" suppressHydrationWarning>{/* theme.js pone data-theme antes de que React arranque */}<head><script src="/static/theme.js" nonce={nonce} suppressHydrationWarning /></head><body><div className="sakura" aria-hidden="true" /><a className="skip" href="#main">Saltar al contenido</a><SiteHeader data={data} /><main id="main" tabIndex={-1}>{children}</main><footer><div className="container">{data && <FooterLinks data={data} />}<p>Yumori compara precios de tiendas chilenas y del extranjero; no vende productos. {stamp && <>Precios revisados por última vez el <time dateTime={stamp}>{new Intl.DateTimeFormat('es-CL', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Santiago' }).format(new Date(stamp))}</time>. </>}Confirma siempre el precio y el stock en la tienda antes de comprar.</p>{LEGAL_VISIBLE && <nav className="legal-links" aria-label="Información legal"><a href="/privacidad">Privacidad</a><a href="/terminos">Términos</a><a href="/cookies">Cookies</a></nav>}{gaId && <Analytics id={gaId} legal={LEGAL_VISIBLE} />}</div></footer></body></html>;
}
