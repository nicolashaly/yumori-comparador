import test from 'node:test';
import assert from 'node:assert/strict';
import { storeUrl } from '../lib/store-url.mjs';

test('agrega utm_source y utm_medium sin perder los parámetros ni el ancla', () => {
  assert.equal(storeUrl('https://a.cl/products/toner'), 'https://a.cl/products/toner?utm_source=yumori&utm_medium=referral');
  assert.equal(storeUrl('https://a.cl/p?variant=12#top'), 'https://a.cl/p?variant=12&utm_source=yumori&utm_medium=referral#top');
});

test('respeta un utm_source propio y no toca lo que no es http(s)', () => {
  assert.equal(storeUrl('https://a.cl/p?utm_source=tienda'), 'https://a.cl/p?utm_source=tienda');
  assert.equal(storeUrl('mailto:x@a.cl'), 'mailto:x@a.cl');
  assert.equal(storeUrl('no es url'), 'no es url');
});
