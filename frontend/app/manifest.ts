import type { MetadataRoute } from 'next';

// Permite instalar el sitio en el celular. Sin service worker: el sitio no funciona sin conexión ni manda avisos.
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'Yumori · Compara precios de skincare y belleza en Chile',
    short_name: 'Yumori',
    lang: 'es-CL',
    start_url: '/',
    display: 'standalone',
    background_color: '#FCFAF7',
    theme_color: '#FCFAF7',
    icons: [{ src: '/icon.svg', sizes: 'any', type: 'image/svg+xml' }, { src: '/icon.png', sizes: '192x192', type: 'image/png' }],
  };
}
