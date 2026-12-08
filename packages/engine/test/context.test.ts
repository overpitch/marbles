import { describe, expect, it } from 'vitest';
import { birthShare, cohortSurvival, contextFor, estimateAcross } from '../src/context.ts';
import { drawPerson } from '../src/draw.ts';
import { urbanShare } from '../src/family.ts';
import type { DrawnPerson } from '../src/types.ts';
import { World } from '../src/world.ts';
import { core, countries, fixtureData, manifest } from './fixture.ts';

const data = fixtureData();
const nga = countries.find((c) => c.iso3 === 'NGA')!;

function person(over: Partial<DrawnPerson>): DrawnPerson {
  const base = {
    seed: 1,
    replicate: 0,
    build: manifest.build,
    referenceYear: manifest.referenceYear,
    birthYear: 1962,
    birth: {
      iso3: 'NGA',
      countryName: 'Nigeria',
      countryNameIn: 'Nigeria',
      sex: 'female',
      wealth: { rank: 0.5, position: 0.5, globalPercentile: 50, basis: 'survey' },
      hand: { tier: 'none' },
    },
    life: { status: 'dead', deathYear: 1962, ageAtDeath: 0 },
    moves: [],
    sources: [],
    ...over,
  };
  const { iso3, countryName: name, countryNameIn: nameIn } = base.birth;
  return { residence: { iso3, name, nameIn }, schooling: null, ...base } as DrawnPerson;
}

describe('estimateAcross', () => {
  it('brackets the central estimate with a 90% replicate range', () => {
    const e = estimateAcross(200, (w) => cohortSurvival(nga, 'female', 1962, 30, w));
    expect(e.lo).toBeLessThan(e.p);
    expect(e.hi).toBeGreaterThan(e.p);
    expect(e.hi - e.lo).toBeLessThan(0.3);
  });

  it('collapses to a point when nothing is uncertain', () => {
    const e = estimateAcross(200, () => 0.25);
    expect(e).toEqual({ p: 0.25, lo: 0.25, hi: 0.25 });
  });
});

describe('statistics match the tables', () => {
  it('central birth share equals the published births share', () => {
    const yi = 1962 - core.startYear;
    const total = core.countries.reduce((s, c) => s + c.births[yi]!, 0);
    const ngaBirths = core.countries.find((c) => c.iso3 === 'NGA')!.births[yi]!;
    expect(birthShare(core, 'NGA', 1962, World.central())).toBeCloseTo(ngaBirths / total, 12);
  });

  it('central infant mortality equals q0 for the birth year', () => {
    const q0 = nga.q.female[1962 - nga.startYear]![0]! / nga.q.scale;
    expect(1 - cohortSurvival(nga, 'female', 1962, 1, World.central())).toBeCloseTo(q0, 12);
  });
});

describe('contextFor', () => {
  it('gives birth share and infant death context for an infant death', async () => {
    const stats = await contextFor(data, person({}));
    expect(stats.map((s) => s.kind)).toEqual(['birthShare', 'livedOnLess', 'diedBefore']);
    const died = stats[2]!;
    expect(died.kind === 'diedBefore' && died.birthday).toBe(1);
    expect(died.dataYears).toEqual([1962, 1962]);
    expect(died.uncertainty.kind).toBe('assumed');
  });

  it('gives survival context for a living person', async () => {
    const stats = await contextFor(
      data,
      person({
        birth: {
          iso3: 'USA',
          countryName: 'United States',
          countryNameIn: 'the United States',
          sex: 'male',
          wealth: { rank: 0.5, position: 0.5, globalPercentile: 50, basis: 'survey' },
          hand: { tier: 'none' },
        },
        life: { status: 'alive', ageToday: 64, expectedAgeAtDeath: 80 },
      }),
    );
    const alive = stats[2]!;
    expect(alive.kind).toBe('aliveIn');
    expect(alive.dataYears).toEqual([1962, 2025]);
    expect(alive.estimate.p).toBeGreaterThan(0.5);
    expect(alive.estimate.p).toBeLessThan(0.95);
  });

  it('omits survival context for a baby born in the reference year', async () => {
    const stats = await contextFor(
      data,
      person({
        birthYear: manifest.referenceYear,
        life: { status: 'alive', ageToday: 0, expectedAgeAtDeath: 75 },
      }),
    );
    expect(stats.map((s) => s.kind)).toEqual(['birthShare', 'livedOnLess', 'expectedAge']);
  });

  it('gives a living person an expected age at death with a range', async () => {
    const stats = await contextFor(
      data,
      person({
        birth: {
          iso3: 'USA',
          countryName: 'United States',
          countryNameIn: 'the United States',
          sex: 'female',
          wealth: { rank: 0.05, position: 0.05, globalPercentile: 50, basis: 'survey' },
          hand: { tier: 'none' },
        },
        life: { status: 'alive', ageToday: 64, expectedAgeAtDeath: 80 },
      }),
    );
    const e = stats.find((s) => s.kind === 'expectedAge')!;
    expect(e.kind === 'expectedAge' && e.fifth).toBe(1);
    expect(e.estimate.p).toBeGreaterThan(70);
    expect(e.estimate.p).toBeLessThan(95);
    expect(e.estimate.lo).toBeLessThan(e.estimate.p);
    expect(e.estimate.hi).toBeGreaterThan(e.estimate.p);
    expect(e.sources).toEqual(expect.arrayContaining(['wpp2024-lifetables', 'broadbent-2026']));
  });

  it('agrees with what the simulation produces (uncertainty off)', async () => {
    // Share of simulated US boys born 1962 alive in the reference year ≈ the context estimate.
    let n = 0;
    let alive = 0;
    for (let seed = 0; n < 3000; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 1962, uncertainty: false });
      if (p.birth.iso3 !== 'USA' || p.birth.sex !== 'male') continue;
      n++;
      if (p.life.status === 'alive') alive++;
    }
    const usa = countries.find((c) => c.iso3 === 'USA')!;
    const s = cohortSurvival(usa, 'male', 1962, manifest.referenceYear - 1962, World.central());
    expect(Math.abs(alive / n - s)).toBeLessThan(4 * Math.sqrt((s * (1 - s)) / n));
  });

  it('places the household on the world scale with a range', async () => {
    const stats = await contextFor(data, person({}));
    const w = stats.find((s) => s.kind === 'livedOnLess')!;
    // The test person sits at the middle of Nigeria's distribution in 1962.
    expect(w.estimate.p).toBeGreaterThan(0.2);
    expect(w.estimate.p).toBeLessThan(0.8);
    expect(w.estimate.lo).toBeLessThan(w.estimate.p);
    expect(w.estimate.hi).toBeGreaterThan(w.estimate.p);
    expect(w.sources).toContain('pip-lineup');
  });

  it('tells how common a family from the tables was: area and each parent', async () => {
    const hand = {
      tier: 'tables' as const,
      urban: false,
      motherLevel: 'none' as const,
      fatherLevel: 'primary' as const,
      parentsZ: 0,
    };
    const base = person({});
    const p = { ...base, birth: { ...base.birth, hand } };
    const stats = await contextFor(data, p);
    const urban = stats.find((s) => s.kind === 'urban')!;
    const i = 1962 - nga.startYear;
    expect(urban.estimate.p).toBeCloseTo(1 - nga.family.urban[i]!, 12);
    expect(urban.estimate.p).toBeCloseTo(1 - urbanShare(nga, 1962, World.central()), 12);
    expect(urban.estimate.lo).toBeLessThan(urban.estimate.p);
    expect(urban.estimate.hi).toBeGreaterThan(urban.estimate.p);
    expect(urban.sources).toEqual(nga.family.src.urban);
    const parents = stats.filter((s) => s.kind === 'parentSchooling');
    expect(parents.map((s) => s.kind === 'parentSchooling' && s.parent)).toEqual([
      'mother',
      'father',
    ]);
    // Mother: never went to school; father: primary or more, as published.
    const m = nga.family.mothers[i]!;
    const f = nga.family.fathers[i]!;
    expect(parents[0]!.estimate.p).toBeCloseTo(m[0]!, 12);
    expect(parents[1]!.estimate.p).toBeCloseTo(f[2]! + f[3]! + f[4]! + f[5]!, 12);
    // A family from a survey, or none, gets neither.
    const none = await contextFor(data, person({}));
    expect(none.some((s) => s.kind === 'urban' || s.kind === 'parentSchooling')).toBe(false);
  });
});
