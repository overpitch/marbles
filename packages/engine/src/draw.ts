/**
 * Birth-year mode (MVP): draw a person born in the user's birth year and walk their life to the
 * reference year.
 *
 * Current scope: birth country (by births), sex (by sex ratio at birth) and a year-by-year
 * survival walk on the cohort diagonal of WPP life tables. No circumstance-adjusted mortality or
 * migration yet (M6, M7).
 */

import { dexp, shiftLogit } from './dmath.ts';
import { Stream } from './prng.ts';
import type {
  CoreShard,
  CountryShard,
  DataSource,
  DrawnPerson,
  LifeOutcome,
  Sex,
} from './types.ts';
import { World } from './world.ts';

export class UnsupportedBirthYearError extends Error {
  constructor(
    readonly birthYear: number,
    readonly minBirthYear: number,
    readonly referenceYear: number,
  ) {
    super(`Birth year ${birthYear} is outside ${minBirthYear}–${referenceYear}`);
    this.name = 'UnsupportedBirthYearError';
  }
}

export interface DrawOptions {
  seed: number;
  birthYear: number;
  /** Propagate parameter uncertainty (default true). Tests switch it off. */
  uncertainty?: boolean;
}

/** Samples an index proportionally to non-negative weights. */
function pickWeighted(weights: number[], stream: Stream): number {
  let total = 0;
  for (const w of weights) total += w;
  let u = stream.uniform() * total;
  for (let i = 0; i < weights.length; i++) {
    u -= weights[i]!;
    if (u < 0) return i;
  }
  return weights.length - 1;
}

/** Births per country in `birthYear`, with this world's uncertainty shocks applied. */
export function birthWeights(core: CoreShard, birthYear: number, world: World): number[] {
  const yi = birthYear - core.startYear;
  const sd = core.birthsLogSd[yi] ?? 0;
  return core.countries.map(
    (c) => (c.births[yi] ?? 0) * dexp(sd * world.shock(`births:${c.iso3}`)),
  );
}

export function sampleBirthCountry(
  core: CoreShard,
  birthYear: number,
  world: World,
  stream: Stream,
): number {
  return pickWeighted(birthWeights(core, birthYear, world), stream);
}

export function sampleSex(country: CountryShard, birthYear: number, stream: Stream): Sex {
  const srb = country.srb[birthYear - country.startYear];
  if (srb === undefined) throw new Error(`${country.iso3}: no sex ratio for ${birthYear}`);
  return stream.bernoulli(srb / (100 + srb)) ? 'male' : 'female';
}

/** Probability of dying between exact age `age` and `age + 1` during calendar year `year`. */
export function deathProbability(
  country: CountryShard,
  sex: Sex,
  year: number,
  age: number,
  world: World,
): number {
  const { q } = country;
  if (age >= q.maxAge) return 1;
  const yi = year - country.startYear;
  const row = q[sex][yi];
  const raw = row?.[age];
  if (raw === undefined) throw new Error(`${country.iso3}: no life table for ${year}, age ${age}`);
  const p = raw / q.scale;
  const sd = country.qLogitSd[yi] ?? 0;
  return shiftLogit(p, sd * world.shock(`q:${country.iso3}:${sex}`));
}

/** Walks survival year by year from birth to the reference year. */
export function walkLife(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  referenceYear: number,
  world: World,
  stream: Stream,
): LifeOutcome {
  for (let age = 0; birthYear + age < referenceYear; age++) {
    const year = birthYear + age;
    if (stream.bernoulli(deathProbability(country, sex, year, age, world))) {
      return { status: 'dead', deathYear: year, ageAtDeath: age };
    }
  }
  return { status: 'alive', ageToday: referenceYear - birthYear };
}

export async function drawPerson(data: DataSource, opts: DrawOptions): Promise<DrawnPerson> {
  const manifest = await data.manifest();
  const { seed, birthYear } = opts;
  if (
    !Number.isInteger(birthYear) ||
    birthYear < manifest.minBirthYear ||
    birthYear > manifest.referenceYear
  ) {
    throw new UnsupportedBirthYearError(birthYear, manifest.minBirthYear, manifest.referenceYear);
  }

  const world = World.forDraw(seed, manifest.replicates, opts.uncertainty ?? true);
  const core = await data.core();
  const ci = sampleBirthCountry(core, birthYear, world, new Stream(seed, 'birth.country'));
  const entry = core.countries[ci]!;
  const country = await data.country(entry.iso3);
  const sex = sampleSex(country, birthYear, new Stream(seed, 'birth.sex'));
  const life = walkLife(
    country,
    sex,
    birthYear,
    manifest.referenceYear,
    world,
    new Stream(seed, 'life.survival'),
  );

  return {
    seed,
    replicate: world.replicate,
    build: manifest.build,
    referenceYear: manifest.referenceYear,
    birthYear,
    birth: { iso3: entry.iso3, countryName: entry.name, countryNameIn: entry.nameIn, sex },
    life,
    sources: [...new Set([...entry.src, ...country.src.srb, ...country.src.q])],
  };
}
