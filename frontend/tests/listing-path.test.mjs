import test from 'node:test';
import assert from 'node:assert/strict';
import { listingPath, slugify } from '../lib/listing-path.mjs';

test('una sola marca, tipo o categoría (con su página) tiene ruta limpia en cada sección', () => {
  assert.equal(listingPath('/explorar', { marca: 'cosrx' }), '/marcas/cosrx');
  assert.equal(listingPath('/explorar', { tipo: 'protector solar' }), '/tipos/protector-solar');
  assert.equal(listingPath('/explorar', { cat: 'facial', pagina: '2' }), '/categorias/facial?pagina=2');
  assert.equal(listingPath('/explorar', { marca: 'cosrx', pagina: '1' }), '/marcas/cosrx');
  assert.equal(listingPath('/explorar', { ing: 'árbol de té' }), '/ingredientes/arbol-de-te');
  assert.equal(listingPath('/explorar', { ing: 'retinal', tipo: 'sérum' }), '/explorar?ing=retinal&tipo=s%C3%A9rum');
  assert.equal(listingPath('/dermocosmetica', { marca: 'eucerin' }), '/dermocosmetica/marcas/eucerin');
  assert.equal(listingPath('/dermocosmetica', { tipo: 'sérum' }), '/dermocosmetica/tipos/serum');
});

test('lo fijado por la página y los campos vacíos del formulario no cuentan', () => {
  const forced = { seccion: 'asiatica', packs: '0' };
  // los enlaces de paginación arrastraban seccion y packs: esa página 2 quedaba con noindex
  assert.equal(listingPath('/explorar', { marca: 'cosrx', seccion: 'asiatica', packs: '0', pagina: '2' }, forced), '/marcas/cosrx?pagina=2');
  assert.equal(listingPath('/explorar', { marca: 'cosrx', q: '', min: '', max: ' ', tienda: [], pagina: undefined }), '/marcas/cosrx');
  assert.equal(listingPath('/explorar', { seccion: 'asiatica', packs: '0' }, forced), '/explorar');
});

test('búsquedas, filtros, combinaciones, varios valores y otras secciones siguen en base?query', () => {
  assert.equal(listingPath('/explorar', { marca: 'cosrx', cat: 'facial' }), '/explorar?marca=cosrx&cat=facial');
  assert.equal(listingPath('/explorar', { marca: 'cosrx', orden: 'precio_asc' }), '/explorar?marca=cosrx&orden=precio_asc');
  assert.equal(listingPath('/explorar', { tipo: ['sérum', 'tónico'] }), '/explorar?tipo=s%C3%A9rum&tipo=t%C3%B3nico');
  assert.equal(listingPath('/explorar', { marca: 'cosrx', pagina: ['2', '3'] }), '/explorar?marca=cosrx&pagina=2&pagina=3');
  assert.equal(listingPath('/packs', { marca: 'cosrx' }), '/packs?marca=cosrx');
  assert.equal(listingPath('/black-friday', { marca: 'cosrx', evento: 'black-friday' }, { evento: 'black-friday' }), '/black-friday?marca=cosrx');
});

test('slugify quita tildes y deja solo letras, números y guiones', () => {
  assert.equal(slugify('Delineador o máscara de pestañas'), 'delineador-o-mascara-de-pestanas');
  assert.equal(slugify(' Base o cushion '), 'base-o-cushion');
});
