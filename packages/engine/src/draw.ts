/**
 * Birth-year mode (MVP): draw a person born in the user's birth year and walk their life to the
 * reference year.
 *
 * Current scope: birth country (by births), sex (by sex ratio at birth), the household's place on
 * the global wealth scale, and a year-by-year survival walk on the cohort diagonal of WPP life
 * tables, with death risk adjusted for the household (see mortality.ts), moves to other countries
 * (see migration.ts), the schooling completed by those who reached 25 (see schooling.ts), and
 * children ever born (see fertility.ts).
 *
 * Where a household survey covers the country and birth year, the birth hand (region, urban,
 * household wealth decile, parents' schooling) comes from it, and the within-country rank is
 * drawn inside the hand's wealth decile. Elsewhere the rank is uniform within the country, its
 * correct marginal distribution, and urban or rural and the parents' schooling follow it through
 * published tables (family.ts).
 */

import { ADULT_MIN_AGE, sampleAdultRank } from './adult-wealth.ts';
import { dexp } from './dmath.ts';
import { CHILDREN_MIN_AGE, fertilitySources, sampleChildren } from './fertility.ts';
import { birthTenths, positionAt, rankAt } from './births.ts';
import { familySources, sampleFamily } from './family.ts';
import { sampleHand } from './hand.ts';
import { destinationWeights, moveProbability } from './migration.ts';
import {
  baseDeathProbability,
  CohortCalibration,
  expectedAgeAtDeath,
  mortalityProfile,
  type MortalityProfile,
} from './mortality.ts';
import { Stream } from './prng.ts';
import { LEVEL_YEARS, SCHOOL_START_AGE } from './trade.ts';
import { pickWeighted } from './sample.ts';
import { SCHOOLING_MIN_AGE, schoolingPosition, schoolingSources } from './schooling.ts';
import type {
  BirthHand,
  BirthWealth,
  CoreShard,
  CountryShard,
  DataSource,
  DrawnPerson,
  LifeOutcome,
  Move,
  Place,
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

/** Births per country in `birthYear`, with this world's uncertainty shocks applied. */
/** Per core shard and world: each country's births shock, and the weights' total by year. */
const birthCache = new WeakMap<
  CoreShard,
  WeakMap<World, { z: number[]; totals: Map<number, number> }>
>();

function birthEntry(core: CoreShard, world: World) {
  let byWorld = birthCache.get(core);
  if (!byWorld) {
    byWorld = new WeakMap();
    birthCache.set(core, byWorld);
  }
  let e = byWorld.get(world);
  if (!e) {
    e = { z: core.countries.map((c) => world.shock(`births:${c.iso3}`)), totals: new Map() };
    byWorld.set(world, e);
  }
  return e;
}

export function birthWeights(core: CoreShard, birthYear: number, world: World): number[] {
  const yi = birthYear - core.startYear;
  const sd = core.birthsLogSd[yi] ?? 0;
  const { z } = birthEntry(core, world);
  return core.countries.map((c, i) => (c.births[yi] ?? 0) * dexp(sd * z[i]!));
}

/** Share of the world's births in `birthYear` that were in country index `i`. */
export function birthShareAt(core: CoreShard, i: number, birthYear: number, world: World): number {
  const e = birthEntry(core, world);
  let total = e.totals.get(birthYear);
  if (total === undefined) {
    total = 0;
    for (const w of birthWeights(core, birthYear, world)) total += w;
    e.totals.set(birthYear, total);
  }
  const yi = birthYear - core.startYear;
  const sd = core.birthsLogSd[yi] ?? 0;
  const w = (core.countries[i]?.births[yi] ?? 0) * dexp(sd * e.z[i]!);
  return total > 0 ? w / total : 0;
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

/**
 * Global percentile (0–100) of a household at within-country `rank` (0–1) in `year`: linear
 * between the stored ranks, shifted by this world's shock for the country.
 */
export function globalPercentile(
  country: CountryShard,
  year: number,
  rank: number,
  world: World,
): number {
  const { ranks, gp, gpSd } = country.wealth;
  const yi = year - country.startYear;
  const row = gp[yi];
  const sdRow = gpSd[yi];
  if (!row || !sdRow) throw new Error(`${country.iso3}: no wealth scale for ${year}`);
  const r = Math.min(1, Math.max(0, rank));
  let i = 0;
  while (i < ranks.length - 2 && r > ranks[i + 1]!) i++;
  const r0 = ranks[i]!;
  const r1 = ranks[i + 1]!;
  const f = r1 > r0 ? (r - r0) / (r1 - r0) : 0;
  const lerp = (a: number[]) => a[i]! + f * (a[i + 1]! - a[i]!);
  const value = lerp(row) + lerp(sdRow) * world.shock(`wealth:${country.iso3}`);
  return Math.min(100, Math.max(0, value));
}

/**
 * The household's place in the country and on the world scale. Within a hand's wealth decile
 * the rank is uniform; without a hand the birth's position among the year's births is uniform
 * and the rank follows from the births' mix of wealth fifths (births.ts).
 */
export function sampleBirthWealth(
  country: CountryShard,
  birthYear: number,
  world: World,
  stream: Stream,
  hand: BirthHand = { tier: 'none' },
): BirthWealth {
  const u = stream.uniform();
  const tenths = birthTenths(country, birthYear, hand, world);
  let rank: number;
  let position: number;
  if (hand.tier === 'survey') {
    rank = (hand.wealthDecile - 1 + u) / 10;
    position = positionAt(tenths, rank);
  } else {
    position = u;
    rank = rankAt(tenths, u);
  }
  const basis = country.wealth.basis[birthYear - country.startYear];
  if (basis === undefined) throw new Error(`${country.iso3}: no wealth basis for ${birthYear}`);
  return {
    rank,
    position,
    globalPercentile: globalPercentile(country, birthYear, rank, world),
    basis,
  };
}

/**
 * Life-table probability of dying between exact age `age` and `age + 1` during calendar year
 * `year`, for the whole population (no adjustment for the household).
 */
export function deathProbability(
  country: CountryShard,
  sex: Sex,
  year: number,
  age: number,
  world: World,
): number {
  return baseDeathProbability(country, sex, year, age, world);
}

/** Loads a country's shard (cached by the data source). */
export type CountryLoader = (iso3: string) => Promise<CountryShard>;

export interface Walk {
  life: LifeOutcome;
  moves: Move[];
  residence: CountryShard;
}

const placeOf = (c: CountryShard): Place => ({ iso3: c.iso3, name: c.name, nameIn: c.nameIn });

/**
 * Walks the drawn person's life year by year from birth to the reference year. Each year they
 * may die, with death risk adjusted for their stratum and calibrated to their birth cohort (see
 * mortality.ts) and applied to the life table where they live; then they may move abroad or
 * back home (see migration.ts). For someone alive at the reference year, the expected age at
 * death follows from the projected tables where they live.
 */
export async function walkLife(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  referenceYear: number,
  world: World,
  seed: number,
  profile: MortalityProfile,
  load: CountryLoader,
): Promise<Walk> {
  const survival = new Stream(seed, 'life.survival');
  const migration = new Stream(seed, 'life.migration');
  const destination = new Stream(seed, 'life.destination');
  const cohort = new CohortCalibration(profile);
  const moves: Move[] = [];
  let residence = country;
  let age = 0;
  for (; birthYear + age < referenceYear; age++) {
    const year = birthYear + age;
    const qBirth = baseDeathProbability(country, sex, year, age, world);
    const qHere =
      residence === country ? qBirth : baseDeathProbability(residence, sex, year, age, world);
    if (survival.bernoulli(cohort.next(qBirth, qHere))) {
      return { life: { status: 'dead', deathYear: year, ageAtDeath: age }, moves, residence };
    }
    const abroad = residence !== country;
    if (!migration.bernoulli(moveProbability(country, sex, age, year, abroad, world))) continue;
    if (abroad) {
      residence = country;
      moves.push({ year, age, kind: 'home', to: placeOf(country) });
    } else {
      const m = country.migration!;
      const d = pickWeighted(destinationWeights(m, year + 1), destination);
      residence = await load(m.dest.iso3[d]!);
      moves.push({ year, age, kind: 'abroad', to: placeOf(residence) });
    }
  }
  return {
    life: {
      status: 'alive',
      ageToday: age,
      expectedAgeAtDeath: expectedAgeAtDeath(
        country,
        sex,
        birthYear,
        age,
        profile,
        world,
        residence,
      ),
    },
    moves,
    residence,
  };
}

/** Where a draw is born: the country, from core.json alone. */
export interface Birthplace {
  iso3: string;
  name: string;
  nameIn: string;
  birthYear: number;
}

async function birthplaceOf(data: DataSource, opts: DrawOptions) {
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
  return { manifest, world, entry: core.countries[ci]! };
}

/**
 * The country drawPerson will place this draw in, before the country's shard is fetched: the
 * page shows it while the shard loads (on a slow network that is seconds).
 */
export async function drawBirthplace(data: DataSource, opts: DrawOptions): Promise<Birthplace> {
  const { entry } = await birthplaceOf(data, opts);
  return { iso3: entry.iso3, name: entry.name, nameIn: entry.nameIn, birthYear: opts.birthYear };
}

export async function drawPerson(data: DataSource, opts: DrawOptions): Promise<DrawnPerson> {
  const { seed, birthYear } = opts;
  const { manifest, world, entry } = await birthplaceOf(data, opts);
  const country = await data.country(entry.iso3);
  const sex = sampleSex(country, birthYear, new Stream(seed, 'birth.sex'));
  const surveyHand = sampleHand(country, birthYear, world, seed);
  const wealth = sampleBirthWealth(
    country,
    birthYear,
    world,
    new Stream(seed, 'birth.wealth'),
    surveyHand,
  );
  const hand =
    surveyHand.tier === 'none' && country.family
      ? sampleFamily(country, birthYear, wealth.position, world, seed)
      : surveyHand;
  const profile = mortalityProfile(country, birthYear, wealth.rank, hand, world);
  const { life, moves, residence } = await walkLife(
    country,
    sex,
    birthYear,
    manifest.referenceYear,
    world,
    seed,
    profile,
    (iso3) => data.country(iso3),
  );
  const reached = life.status === 'dead' ? life.ageAtDeath : life.ageToday;
  // Schooling is drawn for everyone old enough to have started school (years of schooling and
  // children depend on it), and shown from SCHOOLING_MIN_AGE.
  const position =
    reached >= SCHOOL_START_AGE
      ? schoolingPosition(country, sex, birthYear, hand, wealth.position, world, seed)
      : null;
  const level = position?.level ?? null;
  const schooling = level && reached >= SCHOOLING_MIN_AGE ? { level } : null;
  const born =
    level && reached > country.fertility.minAge
      ? sampleChildren(country, sex, birthYear, level, reached, world, seed)
      : 0;
  const children = reached >= CHILDREN_MIN_AGE || born > 0 ? { count: born } : null;
  let adultWealth: DrawnPerson['adultWealth'] = null;
  if (position && reached >= ADULT_MIN_AGE) {
    const rank = sampleAdultRank(
      country,
      sex,
      birthYear,
      hand,
      wealth.position,
      position.z,
      world,
      seed,
    );
    const year = life.status === 'dead' ? life.deathYear : manifest.referenceYear;
    adultWealth = {
      rank,
      year,
      iso3: residence.iso3,
      globalPercentile: globalPercentile(residence, year, rank, world),
    };
  }

  const endYear = life.status === 'dead' ? life.deathYear : manifest.referenceYear;
  const endWealth = adultWealth
    ? { year: adultWealth.year, globalPercentile: adultWealth.globalPercentile }
    : { year: endYear, globalPercentile: globalPercentile(residence, endYear, wealth.rank, world) };
  const schoolYears = level
    ? Math.min(LEVEL_YEARS[level], Math.max(0, reached - SCHOOL_START_AGE))
    : 0;

  return {
    seed,
    replicate: world.replicate,
    build: manifest.build,
    referenceYear: manifest.referenceYear,
    birthYear,
    birth: {
      iso3: entry.iso3,
      countryName: entry.name,
      countryNameIn: entry.nameIn,
      sex,
      wealth,
      hand,
    },
    life,
    moves,
    residence: placeOf(residence),
    schooling,
    children,
    adultWealth,
    endWealth,
    schoolYears,
    sources: [
      ...new Set([
        ...entry.src,
        ...country.src.srb,
        ...(hand.tier === 'survey' ? (country.hands?.src ?? []) : []),
        ...(hand.tier === 'tables' ? familySources(country) : []),
        ...country.wealth.src,
        ...country.src.q,
        ...country.mortality.src,
        ...(hand.tier === 'survey' ? (country.mortality.hand?.src ?? []) : []),
        ...(hand.tier === 'tables' ? (country.mortality.rural?.src ?? []) : []),
        ...(moves.length > 0 ? (country.migration?.src ?? []) : []),
        ...(schooling || children ? schoolingSources(country, birthYear, true) : []),
        ...(children ? fertilitySources(country) : []),
        ...(adultWealth
          ? [...country.adultWealth.src, ...country.family.src.rho, ...residence.wealth.src]
          : []),
      ]),
    ],
  };
}
