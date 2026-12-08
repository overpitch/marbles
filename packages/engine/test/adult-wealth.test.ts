import { describe, expect, it } from 'vitest';
import {
  ADULT_MIN_AGE,
  adultWeights,
  sampleAdultRank,
  schoolingKappa,
} from '../src/adult-wealth.ts';
import { probit } from '../src/dmath.ts';
import { familyRhos } from '../src/family.ts';
import { drawPerson } from '../src/draw.ts';
import { Stream } from '../src/prng.ts';
import { schoolingRho } from '../src/schooling.ts';
import type { CountryShard } from '../src/types.ts';
import { World } from '../src/world.ts';
import { countries, fixtureData } from './fixture.ts';

const central = World.central();
const ind = countries.find((c) => c.iso3 === 'IND')!;
const usa = countries.find((c) => c.iso3 === 'USA')!;

function corr(x: number[], y: number[]): number {
  const n = x.length;
  const mx = x.reduce((a, b) => a + b, 0) / n;
  const my = y.reduce((a, b) => a + b, 0) / n;
  let sxy = 0;
  let sxx = 0;
  let syy = 0;
  for (let i = 0; i < n; i++) {
    sxy += (x[i]! - mx) * (y[i]! - my);
    sxx += (x[i]! - mx) ** 2;
    syy += (y[i]! - my) ** 2;
  }
  return sxy / Math.sqrt(sxx * syy);
}

/** Simulates (parents, schooling, adult) positions on the normal scale. */
function simulate(country: CountryShard, birthYear: number, n: number) {
  const rho = schoolingRho(country, birthYear, central);
  const s = new Stream(7, 'test');
  const zp: number[] = [];
  const zs: number[] = [];
  const za: number[] = [];
  for (let i = 0; i < n; i++) {
    const u = (i + 0.5) / n;
    const p = probit(u);
    const sz = rho * p + Math.sqrt(1 - rho * rho) * s.normal();
    zp.push(p);
    zs.push(sz);
    za.push(
      probit(
        sampleAdultRank(country, 'female', birthYear, { tier: 'none' }, u, sz, central, 1000 + i),
      ),
    );
  }
  return { zp, zs, za };
}

describe('income as an adult', () => {
  it('weights reproduce the target correlations', () => {
    for (const c of [ind, usa]) {
      for (const sex of ['female', 'male'] as const) {
        const rho = schoolingRho(c, 1970, central);
        const { a, b, c: e } = adultWeights(c, sex, 1970, central);
        const r = b + a * rho;
        const kappa = a + b * rho;
        expect(a * a + b * b + 2 * a * b * rho + e * e).toBeCloseTo(1, 10);
        if (a > 0 && b > 0) {
          expect(r).toBeCloseTo(Math.min(0.95, c.adultWealth.r), 6);
          // Schooling and the household: the DHS fit for women, or for men.
          expect(kappa).toBeCloseTo(sex === 'female' ? c.family.motherRho : c.family.fatherRho, 6);
        }
      }
    }
  });

  it('shares the uncertainty of the family stage fits', () => {
    for (let r = 0; r < 20; r++) {
      const w = World.forReplicate(r);
      expect(schoolingKappa(ind, 'female', w)).toBe(familyRhos(ind, w).mother);
      expect(schoolingKappa(ind, 'male', w)).toBe(familyRhos(ind, w).father);
    }
  });

  it('follows the parents and the schooling in simulation', () => {
    const { zp, zs, za } = simulate(usa, 1970, 8000);
    const { a, b } = adultWeights(usa, 'female', 1970, central);
    const rho = schoolingRho(usa, 1970, central);
    expect(corr(zp, za)).toBeCloseTo(b + a * rho, 1);
    expect(corr(zs, za)).toBeCloseTo(a + b * rho, 1);
  });

  it('is more persistent where the income elasticity is higher', () => {
    const low: CountryShard = { ...ind, adultWealth: { ...ind.adultWealth, r: 0.2 } };
    const high = simulate(ind, 1970, 4000);
    const lo = simulate(low, 1970, 4000);
    expect(corr(high.zp, high.za)).toBeGreaterThan(corr(lo.zp, lo.za) + 0.2);
  });

  it('is shown for drawn people who reached 25, where they live', async () => {
    const data = fixtureData();
    for (let seed = 1; seed <= 200; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 1960 });
      const reached = p.life.status === 'dead' ? p.life.ageAtDeath : p.life.ageToday;
      expect(p.adultWealth !== null).toBe(reached >= ADULT_MIN_AGE);
      if (p.adultWealth) {
        expect(p.adultWealth.iso3).toBe(p.residence.iso3);
        expect(p.adultWealth.year).toBe(
          p.life.status === 'dead' ? p.life.deathYear : p.referenceYear,
        );
        expect(p.adultWealth.rank).toBeGreaterThan(0);
        expect(p.adultWealth.rank).toBeLessThan(1);
        expect(p.sources).toContain('gdim-income-2025');
      }
    }
  });
});
