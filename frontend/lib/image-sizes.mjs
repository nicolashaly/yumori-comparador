// Tamaños menores de una foto, solo en los servidores que los ofrecen en su propia dirección. El navegador elige según `sizes`.
// Jumpseller rellena con blanco hasta el cuadrado pedido; Shopify y Paris conservan la proporción.
const WIDTHS = [160, 320, 480, 800];
const RULES = [
  [/^https:\/\/cdn\.shopify\.com\/s\/files\//, (url, w) => { const u = new URL(url); u.searchParams.set('width', w); return u.href; }],
  [/^https:\/\/cdnx\.jumpseller\.com\/[^/]+\/image\/\d+\/(?!resize\/)/, (url, w) => url.replace(/\/image\/(\d+)\//, `/image/$1/resize/${w}/${w}/`)],
  [/^https:\/\/cl-[a-z-]+-resizer\.ecomm\.cencosud\.com\/unsafe\/adaptive-fit-in\/\d+x\d+\//, (url, w) => url.replace(/\/\d+x\d+\//, `/${w}x${Math.round(w * 1.35)}/`)],
];
export function srcSet(url) {
  const rule = RULES.find(([host]) => host.test(url));
  // Una coma o un espacio en la dirección cortaría el srcset: se usa la foto original.
  return rule && !/[\s,]/.test(url) ? WIDTHS.map(w => `${rule[1](url, w)} ${w}w`).join(', ') : undefined;
}
