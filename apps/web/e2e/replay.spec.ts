import { expect, test } from '@playwright/test';
import { build } from 'vite';
import { fileURLToPath } from 'node:url';

// The trade's bank is simulated in Node; the browser replays a record's seed for the full story.
// This checks that the engine reproduces bank records exactly in each browser engine (plan §8).
let engine = '';

test.beforeAll(async () => {
  const out = await build({
    configFile: false,
    logLevel: 'silent',
    build: {
      write: false,
      minify: false,
      lib: {
        entry: fileURLToPath(new URL('../../../packages/engine/src/index.ts', import.meta.url)),
        name: 'MarblesEngine',
        formats: ['iife'],
        fileName: () => 'engine.js',
      },
    },
  });
  const result = Array.isArray(out) ? out[0]! : out;
  if (!('output' in result)) throw new Error('unexpected vite build result');
  engine = result.output[0].code;
});

test('bank records replay exactly in this browser', async ({ page }) => {
  await page.goto('/');
  await page.addScriptTag({ content: engine });
  const mismatches = await page.evaluate(async () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const E = (window as any).MarblesEngine;
    const data = E.httpDataSource('/data/fixture');
    const bad: string[] = [];
    for (const year of [1950, 1962, 1977, 1991, 2003, 2015, 2026]) {
      const bank = await data.trade(year);
      for (let k = 0; k < 40; k++) {
        const i = (k * 97 + year) % bank.n;
        const p = await E.drawPerson(data, { seed: E.bankSeed(year, i), birthYear: year });
        const got = JSON.stringify(E.tradeAxes(p));
        const want = JSON.stringify(E.bankRecord(bank, i));
        if (got !== want) bad.push(`${year}#${i}: ${got} != ${want}`);
      }
    }
    return bad;
  });
  expect(mismatches).toEqual([]);
});
