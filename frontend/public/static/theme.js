// Tema claro u oscuro. Va en <head> y bloquea a propósito: fija el tema antes de pintar, sin destello.
// Sin elección guardada sigue al sistema; el botón [data-theme-toggle] guarda la elección en este navegador.
(() => {
  const KEY = 'yumori:theme', root = document.documentElement, dark = matchMedia('(prefers-color-scheme: dark)');
  const paint = () => {
    let saved = null;
    try { saved = localStorage.getItem(KEY); } catch { /* almacenamiento bloqueado: se sigue al sistema */ }
    root.dataset.theme = saved === 'dark' || saved === 'light' ? saved : dark.matches ? 'dark' : 'light';
  };
  paint();
  dark.addEventListener('change', paint);
  addEventListener('storage', paint);
  document.addEventListener('click', event => {
    if (!event.target.closest?.('[data-theme-toggle]')) return;
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem(KEY, root.dataset.theme); } catch { /* vale solo para esta página */ }
  });
})();

// La foto "viaja" entre la tarjeta y la ficha al cambiar de página. Va aquí porque pagereveal ocurre antes de pintar.
// Los navegadores sin transiciones entre páginas ignoran estos eventos y navegan como siempre.
(() => {
  let clicked = null;
  const id = url => url && new URL(url).pathname.match(/^\/p\/([0-9a-f]{10})$/)?.[1];
  const visible = el => { const box = el.getBoundingClientRect(); return box.bottom > 0 && box.top < innerHeight; };
  // Marca la tarjeta del producto; un nombre repetido anularía la transición, así que se lo quita a la foto de la ficha actual.
  const mark = (transition, product) => {
    if (!product) return;
    const photos = [...document.querySelectorAll(`.card-link[href="/p/${product}"] .card-img`)].filter(visible);
    const photo = photos.find(el => clicked?.contains(el)) || photos[0];
    if (!photo) return;
    const current = document.querySelector('.product-img');
    if (current) current.style.viewTransitionName = 'none';
    photo.style.viewTransitionName = 'product';
    const clear = () => { photo.style.viewTransitionName = ''; if (current) current.style.viewTransitionName = ''; };
    transition.finished.then(clear, clear);
  };
  addEventListener('click', event => { clicked = event.target.closest?.('.card') ?? null; }, true);
  addEventListener('pageswap', event => { if (event.viewTransition) mark(event.viewTransition, id(event.activation?.entry.url)); });
  addEventListener('pagereveal', event => { if (event.viewTransition && !id(location.href)) mark(event.viewTransition, id(window.navigation?.activation?.from?.url)); });
})();
