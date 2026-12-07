/** Loading shards over HTTP (browser) or from memory (tests, tools). */

import {
  SCHEMA_VERSION,
  type CoreShard,
  type CountryShard,
  type DataSource,
  type Manifest,
  type TradeBank,
} from './types.ts';

function checkSchema<T extends { schema: number }>(what: string, value: T): T {
  if (value.schema !== SCHEMA_VERSION) {
    throw new Error(`${what}: schema ${value.schema}, engine expects ${SCHEMA_VERSION}`);
  }
  return value;
}

/** Fetches shards from `<baseUrl>/` and caches each one for the session. */
export function httpDataSource(
  baseUrl: string,
  fetchFn: typeof fetch = globalThis.fetch.bind(globalThis),
): DataSource {
  const cache = new Map<string, Promise<unknown>>();
  const get = <T extends { schema: number }>(path: string): Promise<T> => {
    let p = cache.get(path) as Promise<T> | undefined;
    if (!p) {
      p = fetchFn(`${baseUrl.replace(/\/$/, '')}/${path}`).then(async (res) => {
        if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
        return checkSchema(path, (await res.json()) as T);
      });
      p.catch(() => cache.delete(path));
      cache.set(path, p);
    }
    return p;
  };
  return {
    manifest: () => get<Manifest>('manifest.json'),
    core: () => get<CoreShard>('core.json'),
    country: (iso3) => get<CountryShard>(`country/${iso3}.json`),
    trade: (birthYear) => get<TradeBank>(`trade/${birthYear}.json`),
  };
}

/** Serves shards already in memory. */
export function memoryDataSource(
  manifest: Manifest,
  core: CoreShard,
  countries: CountryShard[],
  trades: TradeBank[] = [],
): DataSource {
  const byIso = new Map(countries.map((c) => [c.iso3, c]));
  const byYear = new Map(trades.map((t) => [t.birthYear, t]));
  return {
    manifest: async () => checkSchema('manifest', manifest),
    core: async () => checkSchema('core', core),
    country: async (iso3) => {
      const c = byIso.get(iso3);
      if (!c) throw new Error(`no shard for ${iso3}`);
      return checkSchema(iso3, c);
    },
    trade: async (birthYear) => {
      const t = byYear.get(birthYear);
      if (!t) throw new Error(`no trade bank for ${birthYear}`);
      return checkSchema(`trade ${birthYear}`, t);
    },
  };
}
