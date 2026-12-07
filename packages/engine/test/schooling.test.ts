import { describe, expect, it } from 'vitest';
import { normCdf, probit } from '../src/dmath.ts';
import { baseDeathProbability, CohortCalibration, mortalityProfile } from '../src/mortality.ts';
import { Stream } from '../src/prng.ts';
import {
  cohortSchooling,
  levelAt,
  parentsSchooling,
  sampleSchooling,
  SCHOOLING_MIN_AGE,
  schoolingRho,
  shareAtLeast,
} from '../src/schooling.ts';
import {
  SCHOOL_LEVELS,
  type BirthHand,
  type CountryShard,
  type Dist,
  type HandSurvey,
} from '../src/types.ts';
import { World } from '../src/world.ts';
import { countries } from './fixture.ts';

const nga = countries.find((c) => c.iso3 === 'NGA')!;
const central = World.central();
const n = nga.schooling.rho.length;

/** A shard with the given cohort shares and correlation in every birth year. */
function withSchooling(shares: number[], rho: number): CountryShard {
  return {
    ...nga,
    schooling: {
      ...nga.schooling,
      female: Array.from({ length: n }, () => shares),
      male: Array.from({ length: n }, () => shares),
      rho: Array.from({ length: n }, () => rho),
      rhoSd: Array.from({ length: n }, () => 0.05),
    },
  };
}

const SHARES = [0.3, 0.1, 0.2, 0.1, 0.2, 0.1];

describe('deterministic normal functions', () => {
  it('match known values', () => {
    expect(normCdf(0)).toBeCloseTo(0.5, 7);
    expect(normCdf(1.959963985)).toBeCloseTo(0.975, 6);
    expect(normCdf(-2.326347874)).toBeCloseTo(0.01, 6);
    expect(probit(0.975)).toBeCloseTo(1.959964, 4);
    expect(probit(0.5)).toBeCloseTo(0, 6);
    for (const u of [1e-6, 0.01, 0.3, 0.77, 0.999]) expect(normCdf(probit(u))).toBeCloseTo(u, 6);
  });
});

describe('cohort shares', () => {
  it('are the table in the central world, and stay a distribution under shocks', () => {
    const c = withSchooling(SHARES, 0.5);
    expect(cohortSchooling(c, 'female', 1980, central)).toEqual(
      SHARES.map((v) => expect.closeTo(v, 12)),
    );
    for (let r = 0; r < 30; r++) {
      const p = cohortSchooling(c, 'female', 1980, World.forReplicate(r));
      expect(p.reduce((a, b) => a + b, 0)).toBeCloseTo(1, 12);
      expect(p.every((v) => v >= 0)).toBe(true);
    }
    expect(shareAtLeast(c, 'male', 1980, 'none', central)).toBeCloseTo(0.3, 12);
    expect(shareAtLeast(c, 'male', 1980, 'upperSecondary', central)).toBeCloseTo(0.3, 12);
  });

  it('keep the correlation within bounds', () => {
    const c = withSchooling(SHARES, 0.95);
    for (let r = 0; r < 50; r++) {
      const rho = schoolingRho(c, 1980, World.forReplicate(r));
      expect(rho).toBeLessThanOrEqual(0.97);
    }
  });

  it('pick the level whose band contains u', () => {
    expect(levelAt(SHARES, 0)).toBe(0);
    expect(levelAt(SHARES, 0.35)).toBe(1);
    expect(levelAt(SHARES, 0.999)).toBe(5);
  });
});

describe('drawing schooling', () => {
  const none: BirthHand = { tier: 'none' };
  function simulate(c: CountryShard, ranks: (i: number) => number, count: number) {
    const counts = new Array<number>(6).fill(0);
    for (let i = 0; i < count; i++) {
      const level = sampleSchooling(c, 'female', 1980, none, ranks(i), central, i);
      counts[SCHOOL_LEVELS.indexOf(level)]!++;
    }
    return counts.map((k) => k / count);
  }

  it('reproduces the cohort shares when survival does not depend on the household', () => {
    const flatMortality: CountryShard = {
      ...withSchooling(SHARES, 0.6),
      mortality: {
        ...nga.mortality,
        wealth: {
          ...nga.mortality.wealth,
          g: nga.mortality.wealth.g.map(() => 0),
          sd: nga.mortality.wealth.sd.map(() => 0),
        },
      },
    };
    const N = 20000;
    const stream = new Stream(7, 'test.ranks');
    const ranks = Array.from({ length: N }, () => stream.uniform());
    const got = simulate(flatMortality, (i) => ranks[i]!, N);
    SHARES.forEach((p, k) => {
      expect(Math.abs(got[k]! - p)).toBeLessThan(4 * Math.sqrt((p * (1 - p)) / N));
    });
  });

  it('reproduces the cohort shares among those who reach 25', () => {
    // Each birth counts with its chance of reaching 25, from the same mortality model.
    const c = withSchooling(SHARES, 0.6);
    const N = 20000;
    const stream = new Stream(8, 'test.ranks');
    const survival = (rank: number) => {
      const cohort = new CohortCalibration(mortalityProfile(c, 1980, rank, none, central));
      let s = 1;
      for (let age = 0; age < SCHOOLING_MIN_AGE; age++) {
        s *= 1 - cohort.next(baseDeathProbability(c, 'female', 1980 + age, age, central));
      }
      return s;
    };
    const byFifth = [0, 1, 2, 3, 4].map((q) => survival((q + 0.5) / 5));
    const weighted = new Array<number>(6).fill(0);
    const plain = new Array<number>(6).fill(0);
    let total = 0;
    for (let i = 0; i < N; i++) {
      const rank = stream.uniform();
      const w = byFifth[Math.min(4, Math.floor(rank * 5))]!;
      const k = SCHOOL_LEVELS.indexOf(sampleSchooling(c, 'female', 1980, none, rank, central, i));
      weighted[k]! += w;
      plain[k]! += 1 / N;
      total += w;
    }
    SHARES.forEach((p, k) => {
      expect(Math.abs(weighted[k]! / total - p)).toBeLessThan(4 * Math.sqrt((p * (1 - p)) / N));
    });
    // Among all births, a little more of the cohort has no schooling than among survivors.
    expect(byFifth[0]!).toBeLessThan(byFifth[4]!);
    expect(plain[0]!).toBeGreaterThan(weighted[0]! / total);
  });

  it('follows the household: richer households, more schooling; none without correlation', () => {
    const mean = (p: number[]) => p.reduce((a, v, k) => a + v * k, 0);
    const c = withSchooling(SHARES, 0.6);
    const poor = mean(simulate(c, () => 0.1, 4000));
    const rich = mean(simulate(c, () => 0.9, 4000));
    expect(rich - poor).toBeGreaterThan(1);
    const flat = withSchooling(SHARES, 0);
    expect(Math.abs(mean(simulate(flat, () => 0.9, 4000)) - mean(SHARES))).toBeLessThan(0.1);
  });

  it('uses the parents’ schooling where a survey hand applies', () => {
    const d = (p: number[], ess = 400): Dist => ({ p, ess });
    const flat = (k: number) => d(Array.from({ length: k }, () => 1 / k));
    const survey: HandSurvey = {
      id: 'NGA2015TEST',
      source: 'mics',
      year: 2015,
      fromYear: 1950,
      places: [{ name: 'North', nameIn: 'the North', admin1: null }],
      place: d([0.7, 0.3], 5000),
      wealth: [[flat(10), flat(10)]],
      motherEdu: [[0, 1].map(() => [0, 1, 2, 3, 4].map(() => d([0.4, 0.3, 0.2, 0.1])))],
      fatherEdu: [0, 1].map(() => [0, 1, 2, 3, 4].map(() => [0, 1, 2, 3].map(() => flat(4)))),
    };
    const c: CountryShard = {
      ...withSchooling(SHARES, 0.6),
      hands: {
        surveys: [survey],
        uncertainty: { kind: 'assumed', basis: 'survey-sampling-v1' },
        src: ['test'],
      },
    };
    // P(max ≤ k) = P(mother ≤ k) · P(father ≤ k): 0.1, 0.35, 0.675, 1.
    expect(parentsSchooling(c, 1980, central)).toEqual(
      [0.1, 0.25, 0.325, 0.325].map((v) => expect.closeTo(v, 12)),
    );
    const hand = (motherEdu: 'none' | 'higher', fatherEdu: 'none' | 'higher'): BirthHand => ({
      tier: 'survey',
      survey: survey.id,
      surveyYear: 2015,
      place: survey.places[0]!,
      urban: false,
      wealthDecile: 5,
      motherEdu,
      fatherEdu,
    });
    const mean = (h: BirthHand) => {
      let t = 0;
      for (let i = 0; i < 3000; i++) {
        t += SCHOOL_LEVELS.indexOf(sampleSchooling(c, 'male', 1980, h, 0.5, central, i));
      }
      return t / 3000;
    };
    // The household's wealth rank is the same; the parents' schooling makes the difference.
    expect(mean(hand('higher', 'none')) - mean(hand('none', 'none'))).toBeGreaterThan(1.2);
  });
});
