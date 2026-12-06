import fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import { drawPerson, UnsupportedBirthYearError } from '../src/draw.ts';
import { core, countries, fixtureData, manifest } from './fixture.ts';

const data = fixtureData();
const byIso = new Map(countries.map((c) => [c.iso3, c]));

describe('drawPerson', () => {
  it('is reproducible from its seed', async () => {
    const a = await drawPerson(data, { seed: 12345, birthYear: 1962 });
    const b = await drawPerson(data, { seed: 12345, birthYear: 1962 });
    expect(a).toEqual(b);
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
  });
});
