// Tarjeta para compartir un producto (1080x1350, la proporción vertical de Instagram). Se dibuja en el navegador de quien comparte.
export const WIDTH = 1080, HEIGHT = 1350;

// Parte un texto en líneas que quepan en `max`; si sobra, la última termina en "…".
export function wrap(text, max, lines, measure) {
  const out = [''];
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const next = out.at(-1) ? `${out.at(-1)} ${word}` : word;
    if (measure(next) <= max || !out.at(-1)) out[out.length - 1] = next;
    else out.push(word);
  }
  const cut = out.slice(0, lines);
  let last = cut.at(-1);
  if (out.length <= lines && measure(last) <= max) return cut;
  while (last && measure(`${last}…`) > max) last = last.slice(0, -1).trimEnd();
  cut[cut.length - 1] = `${last}…`;
  return cut;
}

const load = (src, cors) => new Promise((resolve, reject) => {
  const image = new Image(), timer = setTimeout(() => reject(new Error('timeout')), 8000);
  if (cors) { image.crossOrigin = 'anonymous'; image.referrerPolicy = 'no-referrer'; }
  image.onload = () => { clearTimeout(timer); resolve(image); };
  image.onerror = () => { clearTimeout(timer); reject(new Error('image')); };
  image.src = src;
});

// Solo sirve la foto que la tienda permite reutilizar (CORS): con otra, el navegador no deja guardar el dibujo. Se prueban todas a la
// vez y gana la primera de la lista que cargue.
async function photo(urls) {
  const tries = urls.map(url => load(url, true).catch(() => null));
  for (const attempt of tries) { const image = await attempt; if (image) return image; }
  return null;
}

export async function drawCard(canvas, card) {
  const [picture, flower, branch] = await Promise.all([photo(card.images), load('/icon.svg').catch(() => null), load('/static/sakura-branch-top.svg').catch(() => null),
    document.fonts.load('600 60px Fraunces').catch(() => null)]);
  canvas.width = WIDTH; canvas.height = HEIGHT;
  const g = canvas.getContext('2d'), sans = getComputedStyle(document.body).fontFamily, serif = 'Fraunces, Georgia, serif';
  const text = (value, x, y, font, color, align = 'left') => { g.font = font; g.fillStyle = color; g.textAlign = align; g.fillText(value, x, y); };
  const box = (x, y, w, h, r, color) => { g.fillStyle = color; g.beginPath(); g.roundRect(x, y, w, h, r); g.fill(); };
  // Siempre con los colores claros de la marca, aunque el sitio esté en oscuro.
  g.fillStyle = '#FADDE3'; g.fillRect(0, 0, WIDTH, HEIGHT);
  box(72, 72, 936, 660, 48, '#FFFFFF');
  if (picture) {
    const scale = Math.min(840 / picture.naturalWidth, 580 / picture.naturalHeight), w = picture.naturalWidth * scale, h = picture.naturalHeight * scale;
    g.drawImage(picture, 540 - w / 2, 402 - h / 2, w, h);
  } else if (flower) g.drawImage(flower, 390, 252, 300, 300);
  if (branch) { g.globalAlpha = 0.85; g.drawImage(branch, 0, 0, 440, 299); g.globalAlpha = 1; }
  if (card.badge) {
    g.font = `700 34px ${sans}`;
    const w = g.measureText(card.badge).width + 56;
    box(1008 - 32 - w, 104, w, 68, 34, '#B0456A');
    text(card.badge, 1008 - 32 - w / 2, 150, `700 34px ${sans}`, '#FFFFFF', 'center');
  }
  text(card.brand, 72, 806, `600 34px ${sans}`, '#A63E62');
  g.font = `600 58px ${serif}`;
  const name = wrap(card.name, 936, 2, value => g.measureText(value).width);
  name.forEach((line, i) => text(line, 72, 874 + i * 66, `600 58px ${serif}`, '#2B2730'));
  let y = 874 + name.length * 66 - 14;
  if (card.detail) text(card.detail, 72, y, `400 32px ${sans}`, '#5C5562');
  text(card.price, 72, y + 126, `800 ${card.price.length > 12 ? 60 : 104}px ${sans}`, '#2B2730');
  g.font = `600 36px ${sans}`;
  text(wrap(card.where, 936, 1, value => g.measureText(value).width)[0], 72, y + 184, `600 36px ${sans}`, '#5C2436');
  if (flower) g.drawImage(flower, 72, 1226, 64, 64);
  text('Yumori', 150, 1274, `600 48px ${serif}`, '#A63E62');
  text(card.seen, 1008, 1250, `400 26px ${sans}`, '#5C5562', 'right');
  text('Confirma el precio en la tienda', 1008, 1286, `400 26px ${sans}`, '#5C5562', 'right');
  return !!picture;
}
