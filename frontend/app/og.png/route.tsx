import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { ImageResponse } from 'next/og';

// Imagen para compartir (WhatsApp, redes, buscadores) donde no hay foto de producto. Se genera una vez en el build, con la
// flor de app/icon.svg y los colores de original.css. Sin cifras que envejezcan (tiendas, productos): la imagen se cachea.
export const dynamic = 'force-static';

const icon = `data:image/svg+xml;base64,${readFileSync(join(process.cwd(), 'app', 'icon.svg')).toString('base64')}`;

export function GET() {
  return new ImageResponse(
    <div style={{ width: '100%', height: '100%', display: 'flex', alignItems: 'center', background: '#FCFAF7', padding: '0 96px', gap: 64 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: 300, height: 300, borderRadius: 150, background: '#FADDE3', flexShrink: 0 }}>
        {/* eslint-disable-next-line @next/next/no-img-element -- ImageResponse solo admite <img> */}
        <img src={icon} width={220} height={220} alt="" />
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 20, width: 640 }}>
        <div style={{ fontSize: 104, fontWeight: 700, color: '#B0456A', lineHeight: 1 }}>Yumori</div>
        <div style={{ fontSize: 46, color: '#2B2730', lineHeight: 1.2 }}>Compara precios de belleza asiática y dermocosmética en Chile</div>
        <div style={{ fontSize: 30, color: '#6A6470', lineHeight: 1.3 }}>Tiendas chilenas, historial de precios y ofertas medidas de verdad</div>
      </div>
    </div>,
    { width: 1200, height: 630 },
  );
}
