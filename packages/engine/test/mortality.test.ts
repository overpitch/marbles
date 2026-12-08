import { describe, expect, it } from 'vitest';
import { birthShares } from '../src/births.ts';
import { memoryDataSource } from '../src/data-source.ts';
import { normCdf, probit } from '../src/dmath.ts';
import { familyRhos, urbanShare } from '../src/family.ts';
import { drawPerson } from '../src/draw.ts';
import {
  baseDeathProbability,
  CohortCalibration,
  mortalityProfile,
  quintileOf,
  type MortalityProfile,
} from '../src/mortality.ts';
import type { BirthHand, CountryShard, Dist, HandSurvey } from '../src/types.ts';
import { World } from '../src/world.ts';
import { core, countries, fixtureData, manifest } from './fixture.ts';

const byIso = new Map(countries.map((c) => [c.iso3, c]));
const nga = byIso.get('NGA')!;
const usa = byIso.get('USA')!;
const central = World.central();

/** Survival to each age for every stratum, following the cohort as a whole. */
function stratumSurvival(
  country: CountryShard,
  profile: MortalityProfile,
  birthYear: number,
  ages: number,
  world: World,
): number[][] {
  return profile.weights.map((_, s) => {
    const cal = new CohortCalibration({ ...profile, person: s });
    const out = [1];
    for (let a = 0; a < ages; a++) {
      const q = cal.next(baseDeathProbability(country, 'female', birthYear + a, a, world));
      out.push(out[a]! * (1 - q));
    }
    return out;
  });
}

describe('cohort calibration', () => {
  for (const [label, world] of [
    ['central world', central],
    ['a perturbed world', World.forReplicate(17)],
  ] as const) {
    it(`keeps the cohort on the life table (${label})`, () => {
      const birthYear = 1960;
      const ages = 66;
      const profile = mortalityProfile(nga, birthYear, 0.5, { tier: 'none' }, world);
      const byStratum = stratumSurvival(nga, profile, birthYear, ages, world);
      let table = 1;
      for (let a = 0; a <= ages; a++) {
        const cohort = profile.weights.reduce((s, w, i) => s + w * byStratum[i]![a]!, 0);
        expect(cohort).toBeCloseTo(table, 12);
        table *= 1 - baseDeathProbability(nga, 'female', birthYear + a, a, world);
      }
    });
  }

  it('gives poorer households higher child mortality, by about the published ratio', () => {
    const profile = mortalityProfile(nga, 2000, 0.5, { tier: 'none' }, central);
    const s = stratumSurvival(nga, profile, 2000, 5, central);
    const q5 = s.map((row) => 1 - row[5]!);
    for (let i = 1; i < 5; i++) expect(q5[i]!).toBeLessThan(q5[i - 1]!);
    // Infant and child bands combined: between the two bands' poorest/richest ratios.
    const [gi, gc] = nga.mortality.wealth.g;
    const ratio = q5[0]! / q5[4]!;
    expect(ratio).toBeGreaterThan(Math.exp(0.8 * gi!) * 0.9);
    expect(ratio).toBeLessThan(Math.exp(0.8 * gc!) * 1.1);
  });

  it('maps ranks to wealth fifths', () => {
    expect([0, 0.19, 0.2, 0.5, 0.99, 1].map(quintileOf)).toEqual([0, 0, 1, 2, 4, 4]);
  });
});

describe('projected life tables', () => {
  it('interpolates between the last estimate year and the first projection', () => {
    const { endYear, startYear, q, qProj } = usa;
    const y1 = qProj.years[0]!;
    const mid = Math.floor((endYear + y1) / 2);
    const f = (mid - endYear) / (y1 - endYear);
    const a = 60;
    const r0 = q.male[endYear - startYear]![a]!;
    const r1 = qProj.male[0]![a]!;
    expect(baseDeathProbability(usa, 'male', mid, a, central)).toBeCloseTo(
      (r0 + f * (r1 - r0)) / q.scale,
      12,
    );
    expect(baseDeathProbability(usa, 'male', 2150, a, central)).toBe(
      qProj.male[qProj.years.length - 1]![a]! / q.scale,
    );
    expect(baseDeathProbability(usa, 'male', 2150, q.maxAge, central)).toBe(1);
  });

  it('gives the living an expected age at death beyond today', async () => {
    const data = fixtureData();
    for (let seed = 0; seed < 200; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 1990 });
      if (p.life.status !== 'alive') continue;
      expect(p.life.expectedAgeAtDeath).toBeGreaterThan(p.life.ageToday);
      expect(p.life.expectedAgeAtDeath).toBeLessThan(manifest.referenceYear - 1990 + 80);
    }
  });

  it('expects longer lives for richer households', async () => {
    const data = fixtureData();
    const byFifth: number[][] = [[], [], [], [], []];
    for (let seed = 0; seed < 3000; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 1980, uncertainty: false });
      if (p.life.status !== 'alive' || p.birth.iso3 !== 'IND') continue;
      byFifth[quintileOf(p.birth.wealth.rank)]!.push(p.life.expectedAgeAtDeath);
    }
    const mean = (xs: number[]) => xs.reduce((s, x) => s + x, 0) / xs.length;
    expect(mean(byFifth[4]!)).toBeGreaterThan(mean(byFifth[0]!) + 2);
  });
});

describe('joint under-5 model with a birth hand', () => {
  // Synthetic tables and coefficients: the fixture carries nothing derived from registered
  // microdata.
  const d = (p: number[], ess = 400): Dist => ({ p, ess });
  const flat = (n: number) => d(Array.from({ length: n }, () => 1 / n));
  const survey: HandSurvey = {
    id: 'NGA2015TEST',
    source: 'mics',
    year: 2015,
    fromYear: 2000,
    places: [{ name: 'North', nameIn: 'the North', admin1: null }],
    place: d([0.7, 0.3], 5000),
    wealth: [[flat(10), flat(10)]],
    // [place][urban][wealth fifth]
    motherEdu: [[0, 1].map(() => [0, 1, 2, 3, 4].map(() => d([0.4, 0.3, 0.2, 0.1])))],
    fatherEdu: [0, 1].map(() => [0, 1, 2, 3, 4].map(() => [0, 1, 2, 3].map(() => flat(4)))),
  };
  const shard: CountryShard = {
    ...nga,
    hands: {
      surveys: [survey],
      uncertainty: { kind: 'assumed', basis: 'survey-sampling-v1' },
      src: ['test'],
    },
    mortality: {
      ...nga.mortality,
      hand: {
        terms: ['wealth', 'rural', 'mother_primary', 'mother_secondary', 'mother_higher'],
        coef: [
          [0.6, 0.1, 0, -0.2, -0.5],
          [1.2, 0, -0.2, -0.2, -0.2],
        ],
        chol: [0, 1].map(() =>
          [0, 1, 2, 3, 4].map((i) => [0, 1, 2, 3, 4].map((k) => (k === i ? 0.1 : 0))),
        ),
        src: ['test-joint'],
      },
    },
  };
  const hand = (urban: boolean, wealthDecile: number, motherEdu: 'none' | 'higher'): BirthHand => ({
    tier: 'survey',
    survey: survey.id,
    surveyYear: 2015,
    place: survey.places[0]!,
    urban,
    wealthDecile,
    motherEdu,
    fatherEdu: 'none',
  });

  it('builds the cohort mix from the survey tables', () => {
    const prof = mortalityProfile(shard, 2010, 0, hand(true, 1, 'none'), central);
    expect(prof.weights).toHaveLength(40);
    expect(prof.weights.reduce((a, b) => a + b, 0)).toBeCloseTo(1, 12);
    // Rural share 70%, mother's levels 40/30/20/10 in every cell.
    const rural = prof.weights.filter((_, s) => Math.floor(s / 4) % 2 === 1);
    expect(rural.reduce((a, b) => a + b, 0)).toBeCloseTo(0.7, 12);
    expect(prof.weights[3]).toBeCloseTo(0.2 * 0.3 * 0.1, 12); // poorest, urban, higher
  });

  it('applies the joint coefficients under 5 and the wealth gradient after', () => {
    const poorRural = mortalityProfile(shard, 2010, 0, hand(false, 1, 'none'), central);
    const richEducated = mortalityProfile(shard, 2010, 0.95, hand(true, 10, 'higher'), central);
    const rr = (p: MortalityProfile, b: number) => p.rr[b]![p.person]!;
    // Infant band: wealth 0.6 × 0.8 + rural 0.1 + mother's higher 0.5.
    expect(Math.log(rr(poorRural, 0) / rr(richEducated, 0))).toBeCloseTo(0.6 * 0.8 + 0.1 + 0.5, 9);
    // Adults: wealth only.
    const g = nga.mortality.wealth.g[3]!;
    expect(Math.log(rr(poorRural, 3) / rr(richEducated, 3))).toBeCloseTo(g * 0.8, 9);
  });

  it('cites the joint model in draws that use it', async () => {
    const data = memoryDataSource(
      manifest,
      core,
      countries.map((c) => (c.iso3 === 'NGA' ? shard : c)),
    );
    let seen = 0;
    for (let seed = 0; seed < 300; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 2010 });
      if (p.birth.iso3 !== 'NGA') continue;
      seen++;
      expect(p.sources).toContain('test-joint');
      expect(p.sources).toContain('dhs-statcompiler');
    }
    expect(seen).toBeGreaterThan(0);
  });
});

describe('under 5 with a family from the tables', () => {
  const tables = (urban: boolean): BirthHand => ({
    tier: 'tables',
    urban,
    motherLevel: 'none',
    fatherLevel: 'none',
    parentsZ: 0,
  });

  it('mixes the cohort over wealth fifths and town or countryside as the family draw does', () => {
    for (const c of countries) {
      for (const year of [1960, 1990, 2020]) {
        const prof = mortalityProfile(c, year, 0.5, tables(true), central);
        expect(prof.weights).toHaveLength(10);
        // Reference: the chance of an urban family on a fine grid of birth positions.
        const shares = birthShares(c, year, central);
        const a = familyRhos(c, central).urban;
        const t = probit(1 - urbanShare(c, year, central));
        let lo = 0;
        shares.forEach((share, q) => {
          const n = 2000;
          let urban = 0;
          for (let j = 0; j < n; j++) {
            const z = probit(lo + ((j + 0.5) / n) * share);
            urban += 1 - normCdf((t - a * z) / Math.sqrt(1 - a * a));
          }
          lo += share;
          expect(prof.weights[2 * q]!).toBeCloseTo((share * urban) / n, 4);
          expect(prof.weights[2 * q]! + prof.weights[2 * q + 1]!).toBeCloseTo(share, 12);
        });
        const urbanTotal = prof.weights.filter((_, s) => s % 2 === 0).reduce((x, y) => x + y);
        expect(urbanTotal).toBeCloseTo(urbanShare(c, year, central), 3);
      }
    }
  });

  it('adds the rural ratio and the net wealth gradient under 5, the wealth gradient after', () => {
    const r = nga.mortality.rural!;
    const poorRural = mortalityProfile(nga, 2000, 0.05, tables(false), central);
    const richUrban = mortalityProfile(nga, 2000, 0.95, tables(true), central);
    expect(poorRural.person).toBe(1);
    expect(richUrban.person).toBe(8);
    const rr = (p: MortalityProfile, b: number) => p.rr[b]![p.person]!;
    for (const b of [0, 1]) {
      expect(Math.log(rr(poorRural, b) / rr(richUrban, b))).toBeCloseTo(
        r.beta[b]! * 0.8 + r.rho[b]!,
        9,
      );
    }
    const g = nga.mortality.wealth.g[3]!;
    expect(Math.log(rr(poorRural, 3) / rr(richUrban, 3))).toBeCloseTo(g * 0.8, 9);
  });

  it('keeps each cohort on its life table', () => {
    const prof = mortalityProfile(nga, 1990, 0.5, tables(false), central);
    const surv = stratumSurvival(nga, prof, 1990, 6, central);
    let s = 1;
    for (let age = 0; age < 6; age++)
      s *= 1 - baseDeathProbability(nga, 'female', 1990 + age, age, central);
    const w = prof.weights;
    const mean = surv.reduce((acc, row, k) => acc + w[k]! * row[6]!, 0);
    expect(mean).toBeCloseTo(s, 9);
    // Rural children of the same fifth die more often before 5.
    expect(surv[1]![5]!).toBeLessThan(surv[0]![5]!);
  });

  it('cites the rural rates in draws with a family from the tables', async () => {
    const data = fixtureData();
    for (let seed = 0; seed < 50; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 2000 });
      if (p.birth.hand.tier !== 'tables') continue;
      expect(p.sources).toContain('dhs-statcompiler-family');
    }
  });
});
