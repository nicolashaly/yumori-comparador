import assert from 'node:assert/strict';
import test from 'node:test';
import { srcSet } from '../lib/image-sizes.mjs';

const first = url => srcSet(url)?.split(', ')[0];
test('pide tamaños menores solo donde el servidor los ofrece', () => {
  assert.equal(first('https://cdn.shopify.com/s/files/1/2/files/a.png?v=17'), 'https://cdn.shopify.com/s/files/1/2/files/a.png?v=17&width=160 160w');
  assert.equal(first('https://cdnx.jumpseller.com/tienda/image/99/a.jpg?17'), 'https://cdnx.jumpseller.com/tienda/image/99/resize/160/160/a.jpg?17 160w');
  assert.equal(first('https://cl-dam-resizer.ecomm.cencosud.com/unsafe/adaptive-fit-in/792x1068/paris/a.jpg'), 'https://cl-dam-resizer.ecomm.cencosud.com/unsafe/adaptive-fit-in/160x216/paris/a.jpg 160w');
  for (const url of ['https://dbs.cl/a.jpg?bg-color=255,255,255', 'https://cdnx.jumpseller.com/t/image/9/resize/80/80/a.jpg', 'https://cdn.shopify.com/s/files/1/a,b.png', 'https://cdn.shopify.com.evil.cl/s/files/a.png']) assert.equal(srcSet(url), undefined, url);
});
