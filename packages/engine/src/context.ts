/**
 * Context numbers: how common a drawn person's facts were for people born then and there.
 *
 * Every context number is computed from the same tables the draw used (requirements §9,
 * plan §5.7):
 * - the **estimate** uses the central world (tables exactly as published);
 * - the **range** is the 5th–95th percentile of the same statistic across all R replicates
 *   ("plausible versions of the data").
 */

import { birthShareAt, deathProbability, globalPercentile } from './draw.ts';
import { parentsShares, urbanShare } from './family.ts';
import { cohortFertility } from './fertility.ts';
import { shareAbroad } from './migration.ts';
import { expectedAgeAtDeath, mortalityProfile, quintileOf } from './mortality.ts';
import { atLeast, schoolingSources, shareAtLeast, WIC_BASE_YEAR } from './schooling.ts';
import type {
  CoreShard,
  CountryShard,
  DataSource,
  DrawnPerson,
  SchoolLevel,
  Sex,
  UncertaintyBasis,
  WealthBasis,
} from './types.ts';
import { World } from './world.ts';

/**
 * A statistic's value: a share (0–1), for "expectedAge" an age in years, for "children" a
 * number of children per woman.
 */
export interface Estimate {
  /** Central estimate (no uncertainty shocks). */
  p: number;
  /** 5th percentile across replicates. */
  lo: number;
  /** 95th percentile across replicates. */
  hi: number;
}

interface ContextBase {
  estimate: Estimate;
  /** Share of replicates the range covers (0.9). */
  interval: number;
  replicates: number;
  place: { iso3: string; name: string; nameIn: string };
  birthYear: number;
  /** Calendar years of data the statistic uses. */
  dataYears: [number, number];
  sources: string[];
  uncertainty: UncertaintyBasis;
}

export type ContextStat =
  /** Share of the world's births in `birthYear` that were in `place`. */
  | (ContextBase & { kind: 'birthShare' })
  /**
   * Share of people in `place` in `birthYear` living in towns and cities (`urban`) or in rural
   * areas, the drawn person's family's area (shown for families drawn from the tables).
   */
  | (ContextBase & { kind: 'urban'; urban: boolean; basis: 'country' | 'region' })
  /**
   * Share of babies born in `place` in `birthYear` whose mother (father) completed `level` or
   * more (for "none": never went to school), the drawn person's parent's level (shown for
   * families drawn from the tables).
   */
  | (ContextBase & {
      kind: 'parentSchooling';
      parent: 'mother' | 'father';
      level: SchoolLevel;
      basis: 'country' | 'region';
    })
  /** Share of babies of `sex` born in `place` in `birthYear` who died before birthday `birthday`. */
  | (ContextBase & { kind: 'diedBefore'; sex: Sex; birthday: number })
  /** Share of babies of `sex` born in `place` in `birthYear` still alive in `referenceYear`. */
  | (ContextBase & { kind: 'aliveIn'; sex: Sex; referenceYear: number; age: number })
  /**
   * Expected age at death of the drawn person, alive at `age` in the reference year, given
   * their sex, country, birth year and the household they were born into (its wealth `fifth`,
   * 1 = poorest, and under 5 the birth hand where there is one).
   */
  | (ContextBase & {
      kind: 'expectedAge';
      sex: Sex;
      age: number;
      fifth: number;
      /** Where the drawn person lives (`place` is the birth country). */
      residence: { iso3: string; name: string; nameIn: string };
    })
  /**
   * Share of people of `sex` born in `place` in `birthYear`, alive in `year`, who lived abroad
   * that year (shown for drawn persons who moved).
   */
  | (ContextBase & { kind: 'livedAbroad'; sex: Sex; year: number })
  /**
   * Share of people of `sex` born in `place` in `birthYear` who completed `level` or more (for
   * "none": who never went to school), as residents aged 30–34 in the data year.
   */
  | (ContextBase & {
      kind: 'schooling';
      sex: Sex;
      level: SchoolLevel;
      projected: boolean;
      /** Where the cohort shares come from (see SchoolingTables.basis). */
      basis: 'country' | 'region' | 'base-year';
      /** True where the shares were read from 2020 at older ages (no reconstruction). */
      readAtBase: boolean;
    })
  /**
   * Completed fertility of the women born in `place` in `birthYear` (shown with the drawn
   * person's children; `sex` is the drawn person's). `projected`: at least PROJECTED_SHARE of
   * the cohort's births fall in WPP's projected years.
   */
  | (ContextBase & { kind: 'children'; sex: Sex; projected: boolean })
  /**
   * Share of everyone alive in the world in `year` (the reference year, or the year of death)
   * living on less than the drawn person's household as an adult, at its `rank` among the
   * households of `residence`.
   */
  | (ContextBase & {
      kind: 'adultLivedOnLess';
      rank: number;
      year: number;
      dead: boolean;
      residence: { iso3: string; name: string; nameIn: string };
      basis: WealthBasis;
      /** Where the parent-child correlation comes from. */
      persistence: 'country' | 'region' | 'pooled';
    })
  /**
   * Share of everyone alive in the world in `birthYear` living on less than the household the
   * drawn person was born into, at its within-country `rank`.
   */
  | (ContextBase & {
      kind: 'livedOnLess';
      rank: number;
      basis: WealthBasis;
      /** Where the household's rank came from: a survey's wealth decile, or uniform. */
      rankFrom: { tier: 'none' } | { tier: 'survey'; surveyYear: number };
    });

export const INTERVAL = 0.9;
/** A cohort's fertility is called expected once this share of its births is projected. */
const PROJECTED_SHARE = 0.01;

/** Central estimate plus a percentile range across all replicates. */
export function estimateAcross(replicates: number, f: (world: World) => number): Estimate {
  const values: number[] = [];
  for (let r = 0; r < replicates; r++) values.push(f(World.forReplicate(r)));
  values.sort((a, b) => a - b);
  const tail = (1 - INTERVAL) / 2;
  const lo = values[Math.floor(tail * replicates)]!;
  const hi = values[Math.max(0, Math.ceil((1 - tail) * replicates) - 1)]!;
  return { p: f(World.central()), lo, hi };
}

export function birthShare(core: CoreShard, iso3: string, birthYear: number, world: World): number {
  const i = core.countries.findIndex((c) => c.iso3 === iso3);
  return i < 0 ? 0 : birthShareAt(core, i, birthYear, world);
}

/** Probability of surviving from birth to exact age `ages`, on the cohort diagonal. */
export function cohortSurvival(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  ages: number,
  world: World,
): number {
  let s = 1;
  for (let age = 0; age < ages; age++) {
    s *= 1 - deathProbability(country, sex, birthYear + age, age, world);
  }
  return s;
}

function stockYear(years: number[], year: number): number {
  return Math.min(Math.max(year, years[0]!), years[years.length - 1]!);
}

/** The context numbers for a drawn person, in story order. */
export async function contextFor(data: DataSource, person: DrawnPerson): Promise<ContextStat[]> {
  const [manifest, core, country, residence] = await Promise.all([
    data.manifest(),
    data.core(),
    data.country(person.birth.iso3),
    data.country(person.residence.iso3),
  ]);
  const R = manifest.replicates;
  const Y = person.birthYear;
  const { sex } = person.birth;
  const coreEntry = core.countries.find((c) => c.iso3 === person.birth.iso3);
  if (!coreEntry) throw new Error(`no core entry for ${person.birth.iso3}`);
  const common = {
    interval: INTERVAL,
    replicates: R,
    place: { iso3: country.iso3, name: country.name, nameIn: country.nameIn },
    birthYear: Y,
  };

  const stats: ContextStat[] = [
    {
      ...common,
      kind: 'birthShare',
      estimate: estimateAcross(R, (w) => birthShare(core, country.iso3, Y, w)),
      dataYears: [Y, Y],
      sources: coreEntry.src,
      uncertainty: core.birthsUncertainty,
    },
  ];

  const { rank } = person.birth.wealth;
  const { hand } = person.birth;
  if (hand.tier === 'tables') {
    const f = country.family;
    const { urban } = hand;
    stats.push({
      ...common,
      kind: 'urban',
      urban,
      basis: f.basis.urban,
      estimate: estimateAcross(R, (w) => {
        const u = urbanShare(country, Y, w);
        return urban ? u : 1 - u;
      }),
      dataYears: [Y, Y],
      sources: f.src.urban,
      uncertainty: f.uncertainty,
    });
    for (const parent of ['mother', 'father'] as const) {
      const level = parent === 'mother' ? hand.motherLevel : hand.fatherLevel;
      const who = parent === 'mother' ? 'mothers' : 'fathers';
      stats.push({
        ...common,
        kind: 'parentSchooling',
        parent,
        level,
        basis: f.basis.parents,
        estimate: estimateAcross(R, (w) => atLeast(parentsShares(country, who, Y, w), level)),
        dataYears: [Y, Y],
        sources: f.src.parents,
        uncertainty: f.uncertainty,
      });
    }
  }
  const basis = country.wealth.basis[Y - country.startYear];
  if (basis === undefined) throw new Error(`${country.iso3}: no wealth basis for ${Y}`);
  stats.push({
    ...common,
    kind: 'livedOnLess',
    rank,
    basis,
    rankFrom:
      hand.tier === 'survey' ? { tier: 'survey', surveyYear: hand.surveyYear } : { tier: 'none' },
    estimate: estimateAcross(R, (w) => globalPercentile(country, Y, rank, w) / 100),
    dataYears: [Y, Y],
    sources: [...(hand.tier === 'survey' ? (country.hands?.src ?? []) : []), ...country.wealth.src],
    uncertainty: country.wealth.uncertainty,
  });

  if (person.schooling) {
    const { level } = person.schooling;
    const readAtBase =
      country.schooling.basis.shares === 'base-year' &&
      Y + country.schooling.readOffset < WIC_BASE_YEAR;
    const read = readAtBase ? WIC_BASE_YEAR : Y + country.schooling.readOffset;
    stats.push({
      ...common,
      kind: 'schooling',
      sex,
      level,
      projected: Y >= country.schooling.firstProjected,
      basis: country.schooling.basis.shares,
      readAtBase,
      estimate: estimateAcross(R, (w) => shareAtLeast(country, sex, Y, level, w)),
      dataYears: [read, read],
      sources: schoolingSources(country, Y, false),
      uncertainty: country.schooling.sharesUncertainty,
    });
  }

  if (person.children) {
    const f = country.fertility;
    const projected = (f.projected[Y - country.startYear] ?? 0) >= PROJECTED_SHARE;
    const lastAge = f.minAge + 5 * (f.profile[0]?.length ?? 0) - 1;
    stats.push({
      ...common,
      kind: 'children',
      sex,
      projected,
      estimate: estimateAcross(R, (w) => cohortFertility(country, Y, w)),
      dataYears: [Y + f.minAge, Y + lastAge],
      sources: f.src.mean,
      uncertainty: f.meanUncertainty,
    });
  }

  if (person.adultWealth) {
    const { rank, year } = person.adultWealth;
    const wb = residence.wealth.basis[year - residence.startYear];
    if (wb === undefined) throw new Error(`${residence.iso3}: no wealth basis for ${year}`);
    stats.push({
      ...common,
      kind: 'adultLivedOnLess',
      rank,
      year,
      dead: person.life.status === 'dead',
      residence: { iso3: residence.iso3, name: residence.name, nameIn: residence.nameIn },
      basis: wb,
      persistence: country.adultWealth.basis,
      estimate: estimateAcross(R, (w) => globalPercentile(residence, year, rank, w) / 100),
      dataYears: [year, year],
      sources: [...country.adultWealth.src, ...country.family.src.rho, ...residence.wealth.src],
      uncertainty: residence.wealth.uncertainty,
    });
  }

  if (person.life.status === 'dead') {
    const birthday = person.life.ageAtDeath + 1;
    stats.push({
      ...common,
      kind: 'diedBefore',
      sex,
      birthday,
      estimate: estimateAcross(R, (w) => 1 - cohortSurvival(country, sex, Y, birthday, w)),
      dataYears: [Y, Y + birthday - 1],
      sources: country.src.q,
      uncertainty: country.qUncertainty,
    });
  } else if (person.life.ageToday > 0) {
    const age = person.life.ageToday;
    stats.push({
      ...common,
      kind: 'aliveIn',
      sex,
      age,
      referenceYear: person.referenceYear,
      estimate: estimateAcross(R, (w) => cohortSurvival(country, sex, Y, age, w)),
      dataYears: [Y, Y + age - 1],
      sources: country.src.q,
      uncertainty: country.qUncertainty,
    });
  }
  if (person.moves.length > 0 && country.migration) {
    const year = person.life.status === 'dead' ? person.life.deathYear : person.referenceYear;
    stats.push({
      ...common,
      kind: 'livedAbroad',
      sex,
      year,
      estimate: estimateAcross(R, (w) => shareAbroad(country, sex, year - Y, year, w)),
      // The stock years the share is taken from (held before the first and after the last).
      dataYears: [
        stockYear(country.migration.years, year),
        stockYear(country.migration.years, year),
      ],
      sources: country.migration.src,
      uncertainty: country.migration.uncertainty,
    });
  }
  if (person.life.status === 'alive') {
    const age = person.life.ageToday;
    const usesHand = hand.tier === 'survey' && country.mortality.hand !== null;
    stats.push({
      ...common,
      kind: 'expectedAge',
      sex,
      age,
      fifth: quintileOf(rank) + 1,
      residence: { iso3: residence.iso3, name: residence.name, nameIn: residence.nameIn },
      estimate: estimateAcross(R, (w) =>
        expectedAgeAtDeath(
          country,
          sex,
          Y,
          age,
          mortalityProfile(country, Y, rank, hand, w),
          w,
          residence,
        ),
      ),
      dataYears: [Y, Y + country.q.maxAge],
      sources: [
        ...residence.src.q,
        ...country.mortality.src,
        ...(usesHand ? (country.mortality.hand?.src ?? []) : []),
        ...(hand.tier === 'tables' ? (country.mortality.rural?.src ?? []) : []),
      ],
      uncertainty: country.mortality.uncertainty,
    });
  }
  return stats;
}
