import assert from 'node:assert/strict';
import test from 'node:test';
import { best, compareIds } from '../lib/compare.mjs';

test('ids de la URL: válidos, sin repetir y hasta 3', () => {
  const [a, b, c, d] = ['a', 'b', 'c', 'd'].map(x => x.repeat(10));
  assert.deepEqual(compareIds(undefined), []);
  assert.deepEqual(compareIds(a), [a]);
  assert.deepEqual(compareIds([a, a, '../x', '', b, c, d]), [a, b, c]);
});
test('el más bajo: marca empates y calla si no hay con qué comparar', () => {
  assert.deepEqual(best([300, 200, null]), [false, true, false]);
  assert.deepEqual(best([200, 200, 300]), [true, true, false]);
  assert.deepEqual(best([200, 200]), [false, false]);
  assert.deepEqual(best([200, null, undefined]), [false, false, false]);
  assert.deepEqual(best([]), []);
});
