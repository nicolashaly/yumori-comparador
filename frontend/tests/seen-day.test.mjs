import test from 'node:test';
import assert from 'node:assert/strict';
import { seenDay } from '../lib/seen-day.mjs';

test('muestra el día en Chile, no en UTC, y deja tal cual lo que no es fecha', () => {
  assert.equal(seenDay('2026-10-23T23:41:27+00:00'), '23 oct 2026');
  assert.equal(seenDay('2026-10-30T00:41:00+00:00'), '29 oct 2026'); // 21:41 del 29 en Santiago
  assert.equal(seenDay('sin fecha'), 'sin fecha');
});
