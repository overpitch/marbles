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

/** Running sums: undoes the differences a table travels as. */
function sums(xs: readonly number[]): number[] {
  const out: number[] = [];
  let t = 0;
  for (const x of xs) out.push((t += x));
  return out;
}

/** A year × age table sent as differences from the year before, then from the age below. */
function decodeTable(m: readonly (readonly number[])[]): number[][] {
  const out: number[][] = [];
  for (const r of m) {
    const row = sums(r);
    const prev = out[out.length - 1];
    out.push(prev ? row.map((v, i) => v + prev[i]!) : row);
  }
  return out;
}

/**
 * core.json as built: each country's births by year travel as differences from the year before
 * (pipeline/marbles_pipeline/build.py), which gzip packs smaller.
 */
export function decodeCore(wire: CoreShard): CoreShard {
  return { ...wire, countries: wire.countries.map((c) => ({ ...c, births: sums(c.births) })) };
}

/** A country shard as built: its life tables travel as differences (see decodeCore). */
export function decodeCountry(wire: CountryShard): CountryShard {
  const { q, qProj } = wire;
  return {
    ...wire,
    q: { ...q, female: decodeTable(q.female), male: decodeTable(q.male) },
    qProj: { ...qProj, female: decodeTable(qProj.female), male: decodeTable(qProj.male) },
  };
}

/** Fetches shards from `<baseUrl>/` and caches each one for the session. */
export function httpDataSource(
  baseUrl: string,
  fetchFn: typeof fetch = globalThis.fetch.bind(globalThis),
): DataSource {
  const cache = new Map<string, Promise<unknown>>();
  const get = <T extends { schema: number }>(path: string, decode = (v: T) => v): Promise<T> => {
    let p = cache.get(path) as Promise<T> | undefined;
    if (!p) {
      p = fetchFn(`${baseUrl.replace(/\/$/, '')}/${path}`).then(async (res) => {
        if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
        return decode(checkSchema(path, (await res.json()) as T));
      });
      p.catch(() => cache.delete(path));
      cache.set(path, p);
    }
    return p;
  };
  return {
    manifest: () => get<Manifest>('manifest.json'),
    core: () => get<CoreShard>('core.json', decodeCore),
    country: (iso3) => get<CountryShard>(`country/${iso3}.json`, decodeCountry),
    trade: (birthYear) => get<TradeBank>(`trade/${birthYear}.json`),
  };
}

/** Serves shards already in memory, decoded (decodeCore, decodeCountry). */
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
