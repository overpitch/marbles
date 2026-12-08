import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { decodeCore, decodeCountry, memoryDataSource } from '../src/data-source.ts';
import type { CoreShard, CountryShard, Manifest, TradeBank } from '../src/types.ts';

const dir = fileURLToPath(new URL('../../../fixtures/data/fixture/', import.meta.url));
const read = <T>(p: string): T => JSON.parse(readFileSync(dir + p, 'utf8')) as T;

export const manifest = read<Manifest>('manifest.json');
export const core = decodeCore(read<CoreShard>('core.json'));
export const countries = core.countries.map((c) =>
  decodeCountry(read<CountryShard>(`country/${c.iso3}.json`)),
);
export const trades = Object.keys(manifest.shards)
  .filter((p) => p.startsWith('trade/'))
  .map((p) => read<TradeBank>(p));
export const fixtureData = () => memoryDataSource(manifest, core, countries, trades);
