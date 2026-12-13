import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { calculate } from './quote.mjs';

const { cases } = JSON.parse(readFileSync(new URL('../cases.json', import.meta.url), 'utf8'));

for (const item of cases) {
  test(`[${item.id}] ${item.scenario}`, () => {
    const result = calculate(item.input.quantity, item.input.unit_price);
    assert.deepEqual(result, item.expected);
  });
}
