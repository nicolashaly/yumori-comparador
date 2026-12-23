'use client';
import { useEffect, useRef, useState } from 'react';
import { safeUrl } from '../lib/display';
import { srcSet } from '../lib/image-sizes.mjs';
const CARD = '(max-width: 640px) 50vw, 290px';
export default function ProductImage({ src, alternatives = [], name, large = false, sizes = CARD }: { src: string | null; alternatives?: string[]; name: string; large?: boolean; sizes?: string }) {
  // Si falla la versión chica se prueba la original, y luego la foto de otra tienda.
  const tries = [...new Set([src, ...alternatives].filter((url): url is string => !!safeUrl(url)))].flatMap(url => { const set = srcSet(url); return set ? [{ url, set }, { url, set: undefined }] : [{ url, set: undefined }]; });
  const [index, setIndex] = useState(0);
  const image = useRef<HTMLImageElement>(null);
  const next = () => setIndex(value => value === index ? index + 1 : value);  // un mismo fallo avisado dos veces avanza una sola
  // Un fallo anterior a que React arranque no llega a onError: se revisa al montar.
  useEffect(() => { if (image.current?.complete && !image.current.naturalWidth) next(); }, []);
  const now = tries[index];
  return now ? <img ref={image} className="loaded" srcSet={now.set} sizes={now.set && sizes} src={now.url} alt={name} loading={large ? 'eager' : 'lazy'} fetchPriority={large ? 'high' : undefined} decoding="async" referrerPolicy="no-referrer" onError={next} /> : <span className="no-img">Sin imagen</span>;
}
