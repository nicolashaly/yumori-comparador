import AppIcon from './app-icon';

const PETAL = 'M0 0C-6-3-9-11-6-17C-4.5-20-2-21 0-18.5C2-21 4.5-20 6-17C9-11 6-3 0 0Z';

/** Celular dibujado con un video de Yumori. Sin productos ni precios reales, para que no quede desactualizado. */
function Phone() {
  return <svg className="tiktok-phone" viewBox="0 0 200 330" aria-hidden="true">
    <rect x="4" y="4" width="192" height="322" rx="30" fill="#0E0B10" stroke="#fff" strokeOpacity=".35" strokeWidth="3" />
    <rect x="14" y="14" width="172" height="302" rx="21" fill="#FADDE3" />
    <circle cx="100" cy="128" r="66" fill="#fff" opacity=".7" />
    <g transform="translate(100 126) scale(2.5)">
      {[0, 72, 144, 216, 288].map(turn => <path key={turn} d={PETAL} transform={`rotate(${turn}) translate(0 -2)`} fill={turn ? '#EFA9BE' : '#B0456A'} />)}
      <circle r="2.6" fill="#B0456A" />
    </g>
    <g transform="rotate(-5 100 232)">
      <rect x="34" y="206" width="132" height="50" rx="14" fill="#B0456A" />
      <text x="100" y="240" textAnchor="middle" fontSize="27" fontWeight="700" fill="#fff">¡Bajó!</text>
    </g>
    <g className="tiktok-play"><circle cx="100" cy="128" r="27" fill="#0E0B10" opacity=".82" /><path d="M92 114v28l23-14z" fill="#fff" /></g>
    <rect x="34" y="282" width="132" height="6" rx="3" fill="#fff" /><rect x="34" y="282" width="58" height="6" rx="3" fill="#FE2C55" />
  </svg>;
}

/** Aviso del inicio. Es solo un enlace: no carga nada de TikTok. Sin target: así el celular abre la app si está instalada. */
export default function TikTokCallout() {
  return <a className="tiktok-callout" href="https://www.tiktok.com/@yumori_chile" rel="noopener">
    <span className="tiktok-text">
      <span className="tiktok-handle"><AppIcon name="TikTok" /> @yumori_chile</span>
      <b>¡Estamos en TikTok!</b>
      <span>Mira en video los productos que bajaron de precio, siempre con la fecha en que los vimos.</span>
      <span className="tiktok-cta">Ver los videos</span>
    </span>
    <Phone />
  </a>;
}
