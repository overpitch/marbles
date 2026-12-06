import { describe, expect, it } from 'vitest';
import { dlog } from '../src/dmath.ts';
import { drawPerson } from '../src/draw.ts';
import {
  CHILDREN_MIN_AGE,
  cohortFertility,
  fertilityByLevel,
  parityProgression,
  parityShares,
  pprMean,
  sampleChildren,
} from '../src/fertility.ts';
import { cohortSchooling, levelAt } from '../src/schooling.ts';
import { SCHOOL_LEVELS } from '../src/types.ts';
import { World } from '../src/world.ts';
import { countries, fixtureData } from './fixture.ts';

const central = World.central();
const ind = countries.find((c) => c.iso3 === 'IND')!;
const nga = countries.find((c) => c.iso3 === 'NGA')!;
const usa = countries.find((c) => c.iso3 === 'USA')!;

describe('dlog', () => {
  it('matches Math.log to near machine precision', () => {
    for (const x of [1e-300, 1e-9, 0.01, 0.5, 0.7071, 1, 1.4142, 2, Math.E, 7.3, 1e6, 1e300]) {
      expect(Math.abs(dlog(x) - Math.log(x))).toBeLessThan(
        1e-15 * Math.max(1, Math.abs(Math.log(x))),
      );
    }
    expect(dlog(0)).toBe(-Infinity);
    expect(dlog(-1)).toBeNaN();
  });
});

describe('parity progression', () => {
  it('reproduces any mean exactly, with shares summing to 1', () => {
    for (const mean of [0.7, 1.2, 1.8, 2.5, 4, 6.5, 8.5]) {
      const q = parityProgression(ind.fertility.ppr, mean);
      expect(pprMean(q)).toBeCloseTo(mean, 8);
      const shares = parityShares(q);
      expect(shares.reduce((a, b) => a + b, 0)).toBeCloseTo(1, 12);
      for (const s of shares) expect(s).toBeGreaterThanOrEqual(0);
    }
  });

  it('has fewer women without children where the mean is higher', () => {
    const p0 = (mean: number) => parityShares(parityProgression(ind.fertility.ppr, mean))[0]!;
    expect(p0(1.5)).toBeGreaterThan(p0(3));
    expect(p0(3)).toBeGreaterThan(p0(6));
    // Low fertility concentrates on two children.
    const s = parityShares(parityProgression(ind.fertility.ppr, 2));
    expect(s[2]).toBe(Math.max(...s));
  });
});

describe('cohort mean and schooling', () => {
  it('keeps the cohort mean over the cohort schooling shares', () => {
    for (const [c, y] of [
      [ind, 1960],
      [nga, 1985],
      [usa, 2005],
    ] as const) {
      const byLevel = fertilityByLevel(c, 'female', y, central);
      const shares = cohortSchooling(c, 'female', y, central);
      const mean = byLevel.reduce((a, m, k) => a + m * shares[k]!, 0);
      expect(mean).toBeCloseTo(cohortFertility(c, y, central), 10);
    }
  });

  it('has more children at lower levels of schooling where the tables say so', () => {
    const byLevel = fertilityByLevel(nga, 'female', 1980, central);
    expect(byLevel[0]!).toBeGreaterThan(byLevel[5]!);
  });

  it('draws counts whose average is the cohort mean', () => {
    const y = 1965;
    const shares = cohortSchooling(nga, 'female', y, central);
    let total = 0;
    const N = 6000;
    for (let i = 0; i < N; i++) {
      const level = SCHOOL_LEVELS[levelAt(shares, (i + 0.5) / N)]!;
      total += sampleChildren(nga, 'female', y, level, 100, central, 1000 + i);
    }
    const mean = cohortFertility(nga, y, central);
    expect(Math.abs(total / N - mean) / mean).toBeLessThan(0.04);
  });

  it('counts only children born before the age reached', () => {
    let early = 0;
    let late = 0;
    for (let seed = 1; seed <= 500; seed++) {
      early += sampleChildren(ind, 'female', 1970, 'primary', 22, central, seed);
      late += sampleChildren(ind, 'female', 1970, 'primary', 60, central, seed);
      expect(sampleChildren(ind, 'female', 1970, 'primary', 10, central, seed)).toBe(0);
    }
    expect(early).toBeLessThan(late);
    expect(early).toBeGreaterThan(0);
  });
});

describe('drawn person', () => {
  it('shows children from age 25 or after a first child', async () => {
    const data = fixtureData();
    let shown = 0;
    for (let seed = 1; seed <= 300; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 2005 });
      const reached = p.life.status === 'dead' ? p.life.ageAtDeath : p.life.ageToday;
      if (p.children) {
        shown++;
        expect(reached >= CHILDREN_MIN_AGE || p.children.count > 0).toBe(true);
        expect(p.sources).toContain('wpp2024-fertility');
        expect(p.sources).toContain('dhs-statcompiler-ceb');
      } else {
        expect(reached < CHILDREN_MIN_AGE).toBe(true);
      }
      // Schooling still shows only from 25.
      expect(p.schooling !== null).toBe(reached >= 25);
    }
    // Born 2005, aged 21 in 2026: some have had a child.
    expect(shown).toBeGreaterThan(0);
  });
});
