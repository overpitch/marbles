import fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import {
  drawBirthplace,
  drawPerson,
  globalPercentile,
  UnsupportedBirthYearError,
} from '../src/draw.ts';
import { World } from '../src/world.ts';
import { core, countries, fixtureData, manifest } from './fixture.ts';

const data = fixtureData();
const byIso = new Map(countries.map((c) => [c.iso3, c]));

describe('drawPerson', () => {
  it('is reproducible from its seed', async () => {
    const a = await drawPerson(data, { seed: 12345, birthYear: 1962 });
    const b = await drawPerson(data, { seed: 12345, birthYear: 1962 });
    expect(a).toEqual(b);
  });

  it('is born where drawBirthplace said, without the shards', async () => {
    const coreOnly = {
      manifest: data.manifest,
      core: data.core,
      country: () => Promise.reject(new Error('no shards before the birthplace')),
    };
    await fc.assert(
      fc.asyncProperty(
        fc.integer({ min: 0, max: 0xffffffff }),
        fc.integer({ min: manifest.minBirthYear, max: manifest.referenceYear }),
        fc.boolean(),
        async (seed, birthYear, uncertainty) => {
          const place = await drawBirthplace(coreOnly, { seed, birthYear, uncertainty });
          const p = await drawPerson(data, { seed, birthYear, uncertainty });
          expect(place).toEqual({
            iso3: p.birth.iso3,
            name: p.birth.countryName,
            nameIn: p.birth.countryNameIn,
            birthYear,
          });
        },
      ),
      { numRuns: 60 },
    );
    await expect(drawBirthplace(coreOnly, { seed: 1, birthYear: 1949 })).rejects.toBeInstanceOf(
      UnsupportedBirthYearError,
    );
  });

  it('rejects unsupported birth years', async () => {
    await expect(drawPerson(data, { seed: 1, birthYear: 1949 })).rejects.toBeInstanceOf(
      UnsupportedBirthYearError,
    );
    await expect(
      drawPerson(data, { seed: 1, birthYear: manifest.referenceYear + 1 }),
    ).rejects.toBeInstanceOf(UnsupportedBirthYearError);
  });

  it('always returns a coherent life', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.integer({ min: 0, max: 0xffffffff }),
        fc.integer({ min: manifest.minBirthYear, max: manifest.referenceYear }),
        async (seed, birthYear) => {
          const p = await drawPerson(data, { seed, birthYear });
          if (p.life.status === 'alive') {
            return p.life.ageToday === manifest.referenceYear - birthYear;
          }
          return (
            p.life.deathYear === birthYear + p.life.ageAtDeath &&
            p.life.deathYear < manifest.referenceYear &&
            p.life.ageAtDeath >= 0
          );
        },
      ),
      { numRuns: 500 },
    );
  });
});

describe('calibration against the fixture tables (uncertainty off)', () => {
  const N = 40_000;
  const birthYear = 1962;

  it('samples birth countries in proportion to births', async () => {
    const counts = new Map<string, number>();
    for (let seed = 0; seed < N; seed++) {
      const p = await drawPerson(data, { seed, birthYear, uncertainty: false });
      counts.set(p.birth.iso3, (counts.get(p.birth.iso3) ?? 0) + 1);
    }
    const yi = birthYear - core.startYear;
    const total = core.countries.reduce((s, c) => s + c.births[yi]!, 0);
    for (const c of core.countries) {
      const share = c.births[yi]! / total;
      const se = Math.sqrt((share * (1 - share)) / N);
      expect(Math.abs((counts.get(c.iso3) ?? 0) / N - share)).toBeLessThan(4 * se);
    }
  });

  it('reproduces cohort survival from the life tables', async () => {
    const iso = 'NGA';
    const country = byIso.get(iso)!;
    const sex = 'female';
    // Expected: probability of surviving to the reference year on the cohort diagonal.
    let survive = 1;
    for (let age = 0; birthYear + age < manifest.referenceYear; age++) {
      const row = country.q[sex][birthYear + age - country.startYear]!;
      survive *= 1 - row[age]! / country.q.scale;
    }
    let n = 0;
    let alive = 0;
    for (let seed = 0; n < 4000; seed++) {
      const p = await drawPerson(data, { seed, birthYear, uncertainty: false });
      if (p.birth.iso3 !== iso || p.birth.sex !== sex) continue;
      n++;
      if (p.life.status === 'alive') alive++;
    }
    const se = Math.sqrt((survive * (1 - survive)) / n);
    expect(Math.abs(alive / n - survive)).toBeLessThan(4 * se);
  }, 30_000);
});

describe('global wealth scale', () => {
  const usa = byIso.get('USA')!;
  const ind = byIso.get('IND')!;
  const central = World.central();

  it('returns the stored percentiles at the stored ranks in the central world', () => {
    const yi = 2000 - usa.startYear;
    usa.wealth.ranks.forEach((r, k) => {
      expect(globalPercentile(usa, 2000, r, central)).toBe(usa.wealth.gp[yi]![k]);
    });
  });

  it('interpolates between ranks and rises with rank', () => {
    const yi = 1990 - ind.startYear;
    const { ranks, gp } = ind.wealth;
    const mid = (ranks[3]! + ranks[4]!) / 2;
    expect(globalPercentile(ind, 1990, mid, central)).toBeCloseTo(
      (gp[yi]![3]! + gp[yi]![4]!) / 2,
      9,
    );
    let prev = -1;
    for (let r = 0; r <= 1; r += 0.01) {
      const g = globalPercentile(ind, 1990, r, central);
      expect(g).toBeGreaterThanOrEqual(prev);
      prev = g;
    }
  });

  it('stays within 0–100 in every plausible world', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 0, max: manifest.replicates - 1 }),
        fc.double({ min: 0, max: 1, noNaN: true }),
        fc.integer({ min: manifest.minBirthYear, max: manifest.referenceYear }),
        (rep, rank, year) => {
          const world = World.forReplicate(rep);
          for (const c of countries) {
            const g = globalPercentile(c, year, rank, world);
            if (!(g >= 0 && g <= 100)) return false;
          }
          return true;
        },
      ),
    );
  });

  it('places a drawn person on the scale for their birth year', async () => {
    const p = await drawPerson(data, { seed: 7, birthYear: 1975, uncertainty: false });
    const country = byIso.get(p.birth.iso3)!;
    const { rank, globalPercentile: gp, basis } = p.birth.wealth;
    expect(rank).toBeGreaterThanOrEqual(0);
    expect(rank).toBeLessThan(1);
    expect(gp).toBe(globalPercentile(country, 1975, rank, central));
    expect(basis).toBe('backcast');
    expect(p.sources).toContain('pip-lineup');
  });
});
