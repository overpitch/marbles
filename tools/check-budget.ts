#!/usr/bin/env -S npx tsx
// Performance budget (plan §7.3), the parts that can be measured without a device:
// - JS (gzipped) the home page loads before the first interaction: the scripts inside the page
//   (SvelteKit's inline bundle strategy, apps/web/vite.config.ts) and any module preloads;
// - core.json and world.json (gzipped) of a data build;
// - draw compute in Node: drawing, context numbers and the story, median over many draws.
//   Node on a laptop is several times faster than a low-end phone, so the bar here is a
//   fifth of the 50 ms budget.
// Usage: npx tsx tools/check-budget.ts [site dir = apps/web/build] [--data <build dir>]
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { gzipSync } from 'node:zlib';
import {
  contextFor,
  drawPerson,
  hash32,
  decodeCore,
  decodeCountry,
  memoryDataSource,
  type CoreShard,
  type CountryShard,
  type Manifest,
} from '../packages/engine/src/index.ts';
import { createTranslator, messages, renderStory } from '../packages/content/src/index.ts';

const args = process.argv.slice(2);
const site = args[0] && !args[0].startsWith('--') ? args[0] : 'apps/web/build';
const i = args.indexOf('--data');
const dataDir = i >= 0 ? args[i + 1]! : 'fixtures/data/fixture';

const JS_BUDGET = 90 * 1024;
const CORE_BUDGET = 120 * 1024;
const DRAW_BUDGET_NODE_MS = 10;
const DRAWS = 2000;

const gz = (path: string) => gzipSync(readFileSync(path), { level: 9 }).length;
const kb = (n: number) => `${(n / 1024).toFixed(1)} KB`;
const problems: string[] = [];

// JS for the home page.
const html = readFileSync(join(site, 'index.html'), 'utf8');
const scripts = new Set(
  [...html.matchAll(/<link href="\.\/([^"]+\.js)" rel="modulepreload">/g)].map((m) => m[1]!),
);
const inline = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)]
  .map((m) => m[1]!)
  .join('\n');
let js = gzipSync(inline, { level: 9 }).length;
for (const s of scripts) js += gz(join(site, s));
console.log(
  `JS, home page (inside the page and ${scripts.size} modules, gzipped): ${kb(js)} ` +
    `(budget ${kb(JS_BUDGET)}); the whole page ${kb(gz(join(site, 'index.html')))}`,
);
if (js > JS_BUDGET) problems.push('JS over budget');

// core.json and the globe's outlines, loaded on the first draw.
const core = gz(join(dataDir, 'core.json'));
const world = existsSync(join(dataDir, 'world.json')) ? gz(join(dataDir, 'world.json')) : 0;
console.log(
  `core.json + world.json of ${dataDir} (gzipped): ${kb(core)} + ${kb(world)} ` +
    `(budget ${kb(CORE_BUDGET)})`,
);
if (core + world > CORE_BUDGET) problems.push('core.json + world.json over budget');

// Draw compute.
const read = <T>(p: string): T => JSON.parse(readFileSync(join(dataDir, p), 'utf8')) as T;
const manifest = read<Manifest>('manifest.json');
const shards = readdirSync(join(dataDir, 'country')).map((f) =>
  decodeCountry(read<CountryShard>(`country/${f}`)),
);
const data = memoryDataSource(manifest, decodeCore(read<CoreShard>('core.json')), shards);
const t = createTranslator('en', messages.en!);
const times: number[] = [];
const span = manifest.referenceYear - manifest.minBirthYear + 1;
for (let k = 0; k < DRAWS; k++) {
  const seed = hash32(0xb0d6e7, k);
  const t0 = performance.now();
  const p = await drawPerson(data, { seed, birthYear: manifest.minBirthYear + (seed % span) });
  renderStory(p, await contextFor(data, p), manifest, t);
  times.push(performance.now() - t0);
}
times.sort((a, b) => a - b);
const median = times[DRAWS >> 1]!;
const p95 = times[Math.floor(DRAWS * 0.95)]!;
console.log(
  `draw + context + story in Node: median ${median.toFixed(2)} ms, 95th percentile ` +
    `${p95.toFixed(2)} ms (bar ${DRAW_BUDGET_NODE_MS} ms)`,
);
if (median > DRAW_BUDGET_NODE_MS) problems.push('draw compute over the Node bar');

if (problems.length) {
  console.error(`check-budget: ${problems.join('; ')}`);
  process.exitCode = 1;
}
