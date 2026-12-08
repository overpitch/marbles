#!/usr/bin/env -S npx tsx
// Simulates the 100-marble trade's banks for a data build and adds them to its manifest.
// Usage: npx tsx tools/build-trade.ts <build dir> [--n 10000] [--years 1950-2026]
//   e.g. npx tsx tools/build-trade.ts pipeline/data/build/2026.0-m8
// Record i of birth year Y is the drawn person from seed bankSeed(Y, i); only its four axis
// values are stored (packages/engine/src/trade.ts).
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import {
  bankSeed,
  drawPerson,
  encodeBank,
  decodeCore,
  decodeCountry,
  memoryDataSource,
  SCHEMA_VERSION,
  tradeAxes,
  type CoreShard,
  type CountryShard,
  type Manifest,
} from '../packages/engine/src/index.ts';

const args = process.argv.slice(2);
const dir = args[0];
if (!dir) throw new Error('usage: build-trade.ts <build dir> [--n N] [--years A-B]');
const opt = (name: string) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
};
const n = Number(opt('--n') ?? 10_000);

const read = <T>(p: string): T => JSON.parse(readFileSync(join(dir, p), 'utf8')) as T;
const manifest = read<Manifest>('manifest.json');
const core = decodeCore(read<CoreShard>('core.json'));
const countries = readdirSync(join(dir, 'country')).map((f) =>
  decodeCountry(read<CountryShard>(`country/${f}`)),
);
const data = memoryDataSource(manifest, core, countries);
const [from, to] = (opt('--years') ?? `${manifest.minBirthYear}-${manifest.referenceYear}`)
  .split('-')
  .map(Number) as [number, number];

/** SHA256SUMS of every file of the build, as the pipeline writes it (build.write_checksums). */
function writeChecksums(root: string) {
  const files: string[] = [];
  const walk = (d: string) => {
    for (const f of readdirSync(d)) {
      const p = join(d, f);
      if (statSync(p).isDirectory()) walk(p);
      else if (f !== 'SHA256SUMS') files.push(relative(root, p).split('\\').join('/'));
    }
  };
  walk(root);
  files.sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
  const lines = files.map(
    (f) =>
      `${createHash('sha256')
        .update(readFileSync(join(root, f)))
        .digest('hex')}  ${f}`,
  );
  writeFileSync(join(root, 'SHA256SUMS'), lines.join('\n') + '\n');
}

mkdirSync(join(dir, 'trade'), { recursive: true });
const t0 = Date.now();
for (let year = from; year <= to; year++) {
  const axes = [];
  for (let i = 0; i < n; i++) {
    const p = await drawPerson(data, { seed: bankSeed(year, i), birthYear: year });
    axes.push(tradeAxes(p));
  }
  const body = JSON.stringify(encodeBank(manifest.build, year, axes, SCHEMA_VERSION));
  const path = `trade/${year}.json`;
  writeFileSync(join(dir, path), body);
  manifest.shards[path] = Buffer.byteLength(body);
  console.log(`${year}: ${n} drawn persons, ${((Date.now() - t0) / 1000).toFixed(0)} s`);
}
manifest.shards = Object.fromEntries(
  Object.entries(manifest.shards).sort(([a], [b]) => (a < b ? -1 : 1)),
);
writeFileSync(join(dir, 'manifest.json'), JSON.stringify(manifest));
writeChecksums(dir);
console.log(`build-trade: banks for ${from}-${to} → ${dir}/trade`);
