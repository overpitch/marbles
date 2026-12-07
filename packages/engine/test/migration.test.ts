import { describe, expect, it } from 'vitest';
import { walkLife } from '../src/draw.ts';
import { destinationWeights, moveProbability, shareAbroad } from '../src/migration.ts';
import { mortalityProfile } from '../src/mortality.ts';
import type { CountryShard, MigrationTables } from '../src/types.ts';
import { World } from '../src/world.ts';
import { countries } from './fixture.ts';

const nga = countries.find((c) => c.iso3 === 'NGA')!;
const central = World.central();

/** Synthetic tables: share abroad rising with age to `peak` at 40, then falling to half. */
function tables(peak: number): MigrationTables {
  const ageMid = [2.5, 12.5, 22.5, 32.5, 42.5, 52.5, 62.5, 80];
  const row = [0.01, 0.03, 0.15, 0.6, 1, 0.8, 0.6, 0.5].map((f) => f * peak);
  return {
    years: [1990, 2024],
    ageMid,
    female: [row, row],
    male: [row, row],
    dest: {
      iso3: ['BBB', 'CCC'],
      share: [
        [0.75, 0.25],
        [0.25, 0.75],
      ],
    },
    logitSd: nga.qLogitSd.map(() => 0.2),
    uncertainty: { kind: 'assumed', basis: 'assumed-migration-v2' },
    src: ['un-ims2024'],
  };
}

const home: CountryShard = { ...nga, iso3: 'AAA', name: 'A', nameIn: 'A', migration: tables(0.3) };
// Destinations share the birth country's life tables, so survival does not depend on residence.
const dest = (iso3: string): CountryShard => ({
  ...nga,
  iso3,
  name: iso3,
  nameIn: iso3,
  migration: null,
});
const shards = new Map([home, dest('BBB'), dest('CCC')].map((c) => [c.iso3, c]));
const load = async (iso3: string) => shards.get(iso3)!;

describe('share abroad', () => {
  it('returns the stored shares at the stored ages and years (central world)', () => {
    const m = home.migration!;
    m.ageMid.forEach((a, k) => {
      expect(shareAbroad(home, 'female', a, 1990, central)).toBeCloseTo(m.female[0]![k]!, 12);
    });
    // Interpolated between age midpoints, held beyond the stock years.
    expect(shareAbroad(home, 'male', 27.5, 2000, central)).toBeCloseTo((0.045 + 0.18) / 2, 12);
    expect(shareAbroad(home, 'male', 42.5, 1960, central)).toBeCloseTo(0.3, 12);
    expect(shareAbroad(dest('ZZZ'), 'male', 42.5, 2000, central)).toBe(0);
  });

  it('interpolates over unevenly spaced stock years (1960, 1970, 1980, 1990, …)', () => {
    const m = tables(0.3);
    const scaled = (f: number) => m.female[0]!.map((v) => v * f);
    const early: CountryShard = {
      ...home,
      migration: {
        ...m,
        years: [1960, 1970, 1980, 1990, 1995],
        female: [scaled(0.5), scaled(0.6), scaled(0.8), scaled(1), scaled(1)],
        dest: {
          iso3: m.dest.iso3,
          share: [
            [1, 0],
            [1, 0],
            [0.5, 0.5],
            [0, 1],
            [0, 1],
          ],
        },
      },
    };
    expect(shareAbroad(early, 'female', 42.5, 1985, central)).toBeCloseTo(0.3 * 0.9, 12);
    expect(shareAbroad(early, 'female', 42.5, 1950, central)).toBeCloseTo(0.3 * 0.5, 12);
    expect(destinationWeights(early.migration!, 1975)).toEqual([0.75, 0.25]);
  });

  it('moves with one shock per birth country across worlds', () => {
    const vals = Array.from({ length: 50 }, (_, r) =>
      shareAbroad(home, 'female', 42.5, 2000, World.forReplicate(r)),
    );
    expect(Math.min(...vals)).toBeLessThan(0.3);
    expect(Math.max(...vals)).toBeGreaterThan(0.3);
    expect(vals.every((v) => v > 0 && v < 1)).toBe(true);
  });

  it('interpolates destinations between stock years', () => {
    const w = destinationWeights(home.migration!, 2007);
    expect(w[0]).toBeCloseTo(0.5, 12);
    expect(w[1]).toBeCloseTo(0.5, 12);
  });

  it('gives moves only in the direction the cohort share changes', () => {
    // Rising at 30: leaving, no returns; falling at 55: returns, no leaving.
    expect(moveProbability(home, 'male', 30, 2000, false, central)).toBeGreaterThan(0);
    expect(moveProbability(home, 'male', 30, 2000, true, central)).toBe(0);
    expect(moveProbability(home, 'male', 55, 2000, false, central)).toBe(0);
    expect(moveProbability(home, 'male', 55, 2000, true, central)).toBeGreaterThan(0);
  });
});

describe('walking lives with migration', () => {
  async function simulate(birthYear: number, n: number) {
    const ref = 2026;
    const age = ref - birthYear;
    let alive = 0;
    let abroad = 0;
    let movedBack = 0;
    const byDest = new Map<string, number>();
    for (let seed = 0; seed < n; seed++) {
      const profile = mortalityProfile(home, birthYear, 0.5, { tier: 'none' }, central);
      const w = await walkLife(home, 'female', birthYear, ref, central, seed, profile, load);
      if (w.moves.some((m) => m.kind === 'home')) movedBack++;
      for (const m of w.moves)
        if (m.kind === 'abroad') byDest.set(m.to.iso3, (byDest.get(m.to.iso3) ?? 0) + 1);
      if (w.life.status !== 'alive') continue;
      alive++;
      if (w.residence.iso3 !== 'AAA') abroad++;
    }
    return { alive, abroad, movedBack, byDest, age };
  }

  it('reproduces the share of the cohort living abroad', async () => {
    const { alive, abroad, age } = await simulate(1986, 6000);
    const expected = shareAbroad(home, 'female', age, 2026, central);
    const se = Math.sqrt((expected * (1 - expected)) / alive);
    expect(Math.abs(abroad / alive - expected)).toBeLessThan(4 * se + 0.01);
  });

  it('brings people back home when the share falls, and spreads destinations', async () => {
    const { movedBack, byDest } = await simulate(1960, 3000);
    expect(movedBack).toBeGreaterThan(0);
    expect(byDest.get('BBB')).toBeGreaterThan(0);
    expect(byDest.get('CCC')).toBeGreaterThan(0);
  });

  it('applies the residence life table to someone abroad', async () => {
    // A destination where nobody dies before 100: no deaths abroad.
    const safe: CountryShard = {
      ...dest('BBB'),
      q: { ...nga.q, female: nga.q.female.map((r) => r.map((v, a) => (a < nga.q.maxAge ? 0 : v))) },
    };
    const only: CountryShard = {
      ...home,
      migration: { ...home.migration!, dest: { iso3: ['BBB'], share: [[1], [1]] } },
    };
    for (let seed = 0; seed < 2000; seed++) {
      const profile = mortalityProfile(only, 1950, 0.5, { tier: 'none' }, central);
      const w = await walkLife(
        only,
        'female',
        1950,
        2026,
        central,
        seed,
        profile,
        async () => safe,
      );
      if (w.life.status === 'dead') expect(w.residence.iso3).toBe('AAA');
    }
  });
});
