import { describe, expect, it } from 'vitest';
import {
  familyRhos,
  parentsLambda,
  parentsShares,
  sampleFamily,
  urbanShare,
} from '../src/family.ts';
import { baseDeathProbability, CohortCalibration, mortalityProfile } from '../src/mortality.ts';
import { Stream } from '../src/prng.ts';
import { cohortSchooling, SCHOOLING_MIN_AGE, schoolingPosition } from '../src/schooling.ts';
import { SCHOOL_LEVELS, type BirthHand } from '../src/types.ts';
import { World } from '../src/world.ts';
import { countries } from './fixture.ts';

const central = World.central();
const nga = countries.find((c) => c.iso3 === 'NGA')!;
const usa = countries.find((c) => c.iso3 === 'USA')!;

function tables(h: BirthHand) {
  if (h.tier !== 'tables') throw new Error(`expected tables, got ${h.tier}`);
  return h;
}

describe('family from published tables', () => {
  it('reproduces the urban share and the parents’ shares over uniform household ranks', () => {
    const N = 20000;
    const stream = new Stream(3, 'test.ranks');
    for (const c of [nga, usa]) {
      let urban = 0;
      const mothers = new Array<number>(6).fill(0);
      const fathers = new Array<number>(6).fill(0);
      for (let i = 0; i < N; i++) {
        const h = tables(sampleFamily(c, 1985, stream.uniform(), central, i));
        if (h.urban) urban++;
        mothers[SCHOOL_LEVELS.indexOf(h.motherLevel)]!++;
        fathers[SCHOOL_LEVELS.indexOf(h.fatherLevel)]!++;
      }
      const tol = (p: number) => 4 * Math.sqrt((p * (1 - p)) / N) + 1e-9;
      const u = urbanShare(c, 1985, central);
      expect(Math.abs(urban / N - u)).toBeLessThan(tol(u));
      parentsShares(c, 'mothers', 1985, central).forEach((p, k) => {
        expect(Math.abs(mothers[k]! / N - p)).toBeLessThan(tol(p));
      });
      parentsShares(c, 'fathers', 1985, central).forEach((p, k) => {
        expect(Math.abs(fathers[k]! / N - p)).toBeLessThan(tol(p));
      });
    }
  });

  it('follows the household: richer households, more often urban, parents with more schooling', () => {
    const N = 4000;
    const mean = (rank: number) => {
      let urban = 0;
      let level = 0;
      for (let i = 0; i < N; i++) {
        const h = tables(sampleFamily(nga, 1990, rank, central, i));
        if (h.urban) urban++;
        level += SCHOOL_LEVELS.indexOf(h.motherLevel) + SCHOOL_LEVELS.indexOf(h.fatherLevel);
      }
      return { urban: urban / N, level: level / N };
    };
    const poor = mean(0.1);
    const rich = mean(0.9);
    expect(rich.urban - poor.urban).toBeGreaterThan(0.4);
    expect(rich.level - poor.level).toBeGreaterThan(2);
  });

  it('keeps the three correlations a valid correlation matrix in every world', () => {
    for (let r = 0; r < 200; r++) {
      for (const c of [nga, usa]) {
        const { mother: a, father: b, parents: p } = familyRhos(c, World.forReplicate(r));
        expect(1 - a * a - b * b - p * p + 2 * a * b * p).toBeGreaterThan(0);
        expect(parentsLambda(familyRhos(c, World.forReplicate(r)))).toBeLessThanOrEqual(1);
      }
    }
  });

  it('keeps the cohort’s schooling shares among those who reach 25', () => {
    // Births weighted by their chance of reaching 25 (same mortality model as the walk).
    const N = 20000;
    const stream = new Stream(9, 'test.ranks');
    const none: BirthHand = { tier: 'none' };
    const survival = (rank: number) => {
      const cohort = new CohortCalibration(mortalityProfile(nga, 1975, rank, none, central));
      let s = 1;
      for (let age = 0; age < SCHOOLING_MIN_AGE; age++) {
        s *= 1 - cohort.next(baseDeathProbability(nga, 'female', 1975 + age, age, central));
      }
      return s;
    };
    const byFifth = [0, 1, 2, 3, 4].map((q) => survival((q + 0.5) / 5));
    const got = new Array<number>(6).fill(0);
    let total = 0;
    for (let i = 0; i < N; i++) {
      const rank = stream.uniform();
      const hand = sampleFamily(nga, 1975, rank, central, i);
      const w = byFifth[Math.min(4, Math.floor(rank * 5))]!;
      const { level } = schoolingPosition(nga, 'female', 1975, hand, rank, central, i);
      got[SCHOOL_LEVELS.indexOf(level)]! += w;
      total += w;
    }
    cohortSchooling(nga, 'female', 1975, central).forEach((p, k) => {
      expect(Math.abs(got[k]! / total - p)).toBeLessThan(4 * Math.sqrt((p * (1 - p)) / N) + 1e-9);
    });
  });

  it('is part of every draw where no survey applies, with its sources', async () => {
    const { drawPerson } = await import('../src/draw.ts');
    const { fixtureData } = await import('./fixture.ts');
    const p = await drawPerson(fixtureData(), { seed: 11, birthYear: 1980 });
    expect(p.birth.hand.tier).toBe('tables');
    expect(p.sources).toContain('wup2025-urban');
    expect(p.sources).toContain('dhs-statcompiler-family');
  });
});
