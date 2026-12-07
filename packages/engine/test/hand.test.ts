import { describe, expect, it } from 'vitest';
import { memoryDataSource } from '../src/data-source.ts';
import { drawPerson } from '../src/draw.ts';
import { sampleHand, surveyFor } from '../src/hand.ts';
import { perturbDist } from '../src/sample.ts';
import type { CountryShard, Dist, HandSurvey } from '../src/types.ts';
import { World } from '../src/world.ts';
import { core, countries, manifest } from './fixture.ts';

// A synthetic survey (the committed fixture carries no tables derived from registered microdata).
const d = (p: number[], ess = 400): Dist => ({ p, ess });
const flat = (n: number) => d(Array.from({ length: n }, () => 1 / n));

function survey(id: string, year: number): HandSurvey {
  return {
    id,
    source: 'mics',
    year,
    fromYear: year - 15,
    places: [
      { name: 'North', nameIn: 'the North', admin1: null },
      { name: 'Capital', nameIn: 'the Capital', admin1: 'XXX-capital' },
    ],
    // North rural 50%, North urban 10%, Capital rural 0%, Capital urban 40%.
    place: d([0.5, 0.1, 0, 0.4], 5000),
    wealth: [
      [d([0.4, 0.3, 0.2, 0.1, 0, 0, 0, 0, 0, 0]), flat(10)],
      [flat(10), d([0, 0, 0, 0, 0, 0, 0, 0, 0.5, 0.5])],
    ],
    motherEdu: [0, 1].map(() => [0, 1].map(() => [0, 1, 2, 3, 4].map(() => flat(4)))),
    fatherEdu: [0, 1].map(() =>
      [0, 1, 2, 3, 4].map(() =>
        [0, 1, 2, 3].map((m) => d([0, 0, 0, 0].map((_, k) => (k === m ? 1 : 0)))),
      ),
    ),
  };
}

const nga = countries.find((c) => c.iso3 === 'NGA')!;
const withHands: CountryShard = {
  ...nga,
  hands: {
    surveys: [survey('NGA2015TEST', 2015), survey('NGA2005TEST', 2005)],
    uncertainty: { kind: 'assumed', basis: 'survey-sampling-v1' },
    src: ['unicef-mics'],
  },
};
const data = memoryDataSource(
  manifest,
  core,
  countries.map((c) => (c.iso3 === 'NGA' ? withHands : c)),
);

describe('birth hands', () => {
  it('uses the nearest survey covering the birth year', () => {
    expect(surveyFor(withHands, 1985)).toBeNull();
    expect(surveyFor(withHands, 1995)!.id).toBe('NGA2005TEST');
    expect(surveyFor(withHands, 2011)!.id).toBe('NGA2015TEST');
    expect(surveyFor(withHands, 2026)!.id).toBe('NGA2015TEST');
    expect(surveyFor(nga, 2015)).toBeNull();
  });

  it('samples places and deciles in proportion to the tables', () => {
    const N = 20_000;
    const cells = [0, 0, 0, 0];
    let capitalTop = 0;
    for (let seed = 0; seed < N; seed++) {
      const h = sampleHand(withHands, 2015, World.central(), seed);
      if (h.tier !== 'survey') throw new Error('expected a survey hand');
      const p = h.place.name === 'North' ? 0 : 1;
      cells[p * 2 + (h.urban ? 1 : 0)]!++;
      if (p === 1) {
        expect(h.wealthDecile).toBeGreaterThanOrEqual(9);
        capitalTop++;
      }
      // Fathers' table here copies the mother's level.
      expect(h.fatherEdu).toBe(h.motherEdu);
    }
    [0.5, 0.1, 0, 0.4].forEach((share, i) => {
      const se = Math.sqrt((share * (1 - share)) / N) || 1e-9;
      expect(Math.abs(cells[i]! / N - share)).toBeLessThan(4 * se + 1e-12);
    });
    expect(capitalTop).toBe(cells[3]);
  });

  it('draws the wealth rank inside the hand decile', async () => {
    for (let seed = 0; seed < 300; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 2012 });
      if (p.birth.iso3 !== 'NGA') continue;
      const { hand, wealth } = p.birth;
      if (hand.tier !== 'survey') throw new Error('expected a survey hand');
      expect(wealth.rank).toBeGreaterThanOrEqual((hand.wealthDecile - 1) / 10);
      expect(wealth.rank).toBeLessThan(hand.wealthDecile / 10);
      expect(p.sources).toContain('unicef-mics');
    }
  });

  it('uses the published tables before any survey covers the birth year', async () => {
    for (let seed = 0; seed < 300; seed++) {
      const p = await drawPerson(data, { seed, birthYear: 1970 });
      expect(p.birth.hand.tier).toBe('tables');
      expect(p.sources).not.toContain('unicef-mics');
    }
  });
});

describe('perturbDist', () => {
  const dist = d([0.6, 0.3, 0.1, 0], 100);

  it('leaves the central world and zero shares unchanged', () => {
    expect(perturbDist(dist, World.central(), 'g')).toEqual(dist.p);
    for (let r = 0; r < 20; r++) {
      expect(perturbDist(dist, World.forReplicate(r), 'g')[3]).toBe(0);
    }
  });

  it('spreads shares about as a Dirichlet of the effective size would', () => {
    const shares: number[] = [];
    for (let r = 0; r < 200; r++) {
      const w = perturbDist(dist, World.forReplicate(r), 'g');
      shares.push(w[0]! / w.reduce((a, b) => a + b, 0));
    }
    const mean = shares.reduce((a, b) => a + b, 0) / shares.length;
    const sd = Math.sqrt(shares.reduce((a, b) => a + (b - mean) ** 2, 0) / shares.length);
    const dirichletSd = Math.sqrt((0.6 * 0.4) / 101);
    expect(Math.abs(mean - 0.6)).toBeLessThan(0.02);
    expect(sd).toBeGreaterThan(0.6 * dirichletSd);
    expect(sd).toBeLessThan(1.6 * dirichletSd);
  });
});
