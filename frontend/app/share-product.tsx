'use client';
import { useEffect, useRef, useState } from 'react';
import { HEIGHT, WIDTH, drawCard } from '../lib/share-card.mjs';
import Icon from './ui-icon';

export type ShareCard = { brand: string; name: string; detail: string; price: string; where: string; badge: string; seen: string; images: string[] };

export default function ShareProduct({ path, text, card }: { path: string; text: string; card: ShareCard }) {
  const dialog = useRef<HTMLDialogElement>(null), canvas = useRef<HTMLCanvasElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [link, setLink] = useState('');
  const [note, setNote] = useState('');
  const [native, setNative] = useState(false);
  useEffect(() => setLink(new URL(path, location.origin).href), [path]);

  async function open() {
    dialog.current!.showModal();
    setNote('');
    if (file) return;
    try {
      await drawCard(canvas.current!, card);
      const blob = await new Promise<Blob | null>(done => canvas.current!.toBlob(done, 'image/png'));
      if (!blob) throw new Error('blob');
      const image = new File([blob], `yumori-${path.split('/').pop()}.png`, { type: 'image/png' });
      setNative(!!navigator.canShare?.({ files: [image] }));
      setFile(image);
    } catch { setNote('No se pudo crear la imagen. Puedes compartir el enlace.'); }
  }
  async function share() {
    try { await navigator.share({ files: [file!], text: `${text} ${link}` }); }
    catch (error) { if ((error as Error).name !== 'AbortError') setNote('No se pudo compartir. Descarga la imagen o copia el enlace.'); }
  }
  function download() {
    const url = URL.createObjectURL(file!), a = document.createElement('a');
    a.href = url; a.download = file!.name; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    setNote('Imagen descargada.');
  }
  async function copy() {
    try { await navigator.clipboard.writeText(link); setNote('Enlace copiado.'); } catch { setNote(`Copia este enlace: ${link}`); }
  }
  return <>
    <button type="button" className="btn btn-soft btn-lg" aria-haspopup="dialog" onClick={open}><Icon name="share" />Compartir</button>
    <dialog className="share" ref={dialog} aria-labelledby="share-title" onClick={event => { if (event.target === dialog.current) dialog.current.close(); }}>
      <div className="share-body">
        <div className="share-head"><h2 id="share-title">Comparte este precio</h2><button type="button" className="btn btn-ghost btn-icon" aria-label="Cerrar" onClick={() => dialog.current!.close()}><Icon name="close" /></button></div>
        <canvas ref={canvas} width={WIDTH} height={HEIGHT} role="img" aria-label={`Tarjeta: ${text}`} />
        <div className="share-actions">
          {native && <button type="button" className="btn btn-primary" onClick={share}>Compartir imagen</button>}
          <button type="button" className={`btn ${native ? 'btn-soft' : 'btn-primary'}`} disabled={!file} onClick={download}>Descargar imagen</button>
          <a className="btn btn-soft" href={`https://wa.me/?text=${encodeURIComponent(`${text} ${link}`)}`} target="_blank" rel="noopener noreferrer">Enviar enlace por WhatsApp</a>
          <button type="button" className="btn btn-soft" onClick={copy}>Copiar enlace</button>
        </div>
        <p className="muted small" role="status">{note}</p>
      </div>
    </dialog>
  </>;
}
