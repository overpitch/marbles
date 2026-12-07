import { describe, expect, it } from 'vitest';
import { birthShares, birthTenths, positionAt, rankAt } from '../src/births.ts';
import { drawPerson } from '../src/draw.ts';
import { World } from '../src/world.ts';
import type { CountryShard } from '../src/types.ts';
import { countries, fixtureData } from './fixture.ts';

const central = World.central();
const byIso = new Map(countries.map((s) => [s.iso3, s]));
const nga = byIso.get('NGA')!;

describe('births across wealth fifths', () => {
  it('give poorer fifths more births where the slope is positive', () => {
    const s = birthShares(nga, 1990, central);
    expect(s.reduce((a, b) => a + b, 0)).toBeCloseTo(1, 12);
    for (let q = 0; q < 4; q++) expect(s[q]!).toBeGreaterThan(s[q + 1]!);
    const flat: CountryShard = {
      ...nga,
      birthsByWealth: { ...nga.birthsByWealth, beta: nga.birthsByWealth.beta.map(() => 0) },
    };
    for (const x of birthShares(flat, 1990, central)) expect(x).toBeCloseTo(0.2, 12);
  });

  it('map positions to ranks and back', () => {
    const tenths = birthTenths(nga, 1990, { tier: 'none' }, central);
    for (const u of [0, 0.01, 0.2, 0.37, 0.5, 0.81, 0.999]) {
      const r = rankAt(tenths, u);
      expect(positionAt(tenths, r)).toBeCloseTo(u, 10);
    }
    // The first tenth of births reaches less far than a tenth of people.
    expect(rankAt(tenths, 0.1)).toBeLessThan(0.1);
    expect(rankAt(tenths, 1)).toBe(1);
  });

  it('place drawn births in the fifths in proportion to the shares', async () => {
    const data = fixtureData();
    const counts = [0, 0, 0, 0, 0];
    let n = 0;
    for (let seed = 0; n < 6000; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 1990, uncertainty: false });
      if (p.birth.iso3 !== 'NGA') continue;
      n++;
      counts[Math.min(4, Math.floor(p.birth.wealth.rank * 5))]!++;
    }
    const s = birthShares(nga, 1990, central);
    counts.forEach((c, q) => {
      const se = Math.sqrt((s[q]! * (1 - s[q]!)) / n);
      expect(Math.abs(c / n - s[q]!)).toBeLessThan(4 * se);
    });
  }, 30_000);
});

describe('adult ranks', () => {
  it('spread evenly over the households among those who reach 25', async () => {
    const data = fixtureData();
    const tenths = new Array<number>(10).fill(0);
    let n = 0;
    for (let seed = 0; n < 8000; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 1960, uncertainty: false });
      if (p.birth.iso3 !== 'NGA' || !p.adultWealth) continue;
      n++;
      tenths[Math.min(9, Math.floor(p.adultWealth.rank * 10))]!++;
    }
    const se = Math.sqrt(0.09 / n);
    for (const c of tenths) expect(Math.abs(c / n - 0.1)).toBeLessThan(4 * se);
  }, 60_000);
});
