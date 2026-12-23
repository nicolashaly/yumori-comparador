import test from 'node:test';
import assert from 'node:assert/strict';
import { wrap } from '../lib/share-card.mjs';
const measure = text => text.length;
test('el nombre de la tarjeta se parte en líneas y solo se corta si no cabe', () => {
  assert.deepEqual(wrap('Low pH Good Morning', 12, 2, measure), ['Low pH Good', 'Morning']);
  assert.deepEqual(wrap('Low pH Good Morning Gel Cleanser', 12, 2, measure), ['Low pH Good', 'Morning Gel…']);
  assert.deepEqual(wrap('Superlarguísimo', 8, 2, measure), ['Superla…']);
  assert.deepEqual(wrap('', 8, 2, measure), ['']);
});
