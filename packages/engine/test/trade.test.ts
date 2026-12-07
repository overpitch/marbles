import { describe, expect, it } from 'vitest';
import { drawPerson } from '../src/draw.ts';
import {
  bankRecord,
  bankSeed,
  encodeBank,
  LEVEL_YEARS,
  tradeAxes,
  tradePick,
  tradeSample,
  TRADE_SHOWN,
} from '../src/trade.ts';
import { fixtureData, manifest, trades } from './fixture.ts';

const data = fixtureData();

describe('trade bank', () => {
  it('covers every birth year in the fixture', () => {
    const years = trades.map((t) => t.birthYear).sort((a, b) => a - b);
    expect(years[0]).toBe(manifest.minBirthYear);
    expect(years[years.length - 1]).toBe(manifest.referenceYear);
    for (const t of trades) {
      expect(t.lifespan).toHaveLength(t.n);
      expect(t.expected).toHaveLength(t.n);
      expect(t.reached5).toHaveLength(t.n);
    }
  });

  it('replays: a record is the engine draw from its seed', async () => {
    for (const year of [1950, 1962, 1988, 2010, 2024, 2026]) {
      const bank = await data.trade!(year);
      for (const i of [0, 1, 17, 500, bank.n - 1]) {
        const p = await drawPerson(data, { seed: bankSeed(year, i), birthYear: year });
        expect(tradeAxes(p), `${year}#${i}`).toEqual(bankRecord(bank, i));
      }
    }
  });

  it('encodes and decodes losslessly', () => {
    const axes = [
      { lifespan: 0.0, expected: false, wealth: 3.4, schoolYears: 0, reached5: 'no' as const },
      { lifespan: 81.3, expected: true, wealth: 99.9, schoolYears: 15, reached5: 'yes' as const },
      { lifespan: 79.5, expected: true, wealth: 50, schoolYears: 0, reached5: 'notYet' as const },
    ];
    const bank = encodeBank('x', 2024, axes, manifest.schema);
    expect(axes.map((_, i) => bankRecord(bank, i))).toEqual(axes);
  });

  it('shows 100 distinct records and picks one of them', () => {
    const s = tradeSample(12345, 1000);
    expect(new Set(s).size).toBe(TRADE_SHOWN);
    expect(Math.max(...s)).toBeLessThan(1000);
    expect(tradeSample(12345, 1000)).toEqual(s);
    expect(tradeSample(12346, 1000)).not.toEqual(s);
    const k = tradePick(12345);
    expect(k).toBeGreaterThanOrEqual(0);
    expect(k).toBeLessThan(TRADE_SHOWN);
  });

  it('has plausible axes', () => {
    const bank = trades.find((t) => t.birthYear === 1960)!;
    const recs = Array.from({ length: bank.n }, (_, i) => bankRecord(bank, i));
    const died5 = recs.filter((r) => r.reached5 === 'no').length / bank.n;
    // Fixture countries (IND, NGA, USA, BRA): under-5 mortality for 1960 births was high.
    expect(died5).toBeGreaterThan(0.1);
    expect(died5).toBeLessThan(0.35);
    for (const r of recs) {
      expect(r.wealth).toBeGreaterThanOrEqual(0);
      expect(r.wealth).toBeLessThanOrEqual(100);
      expect(r.schoolYears).toBeLessThanOrEqual(LEVEL_YEARS.postSecondary);
      if (r.reached5 === 'no') expect(r.lifespan).toBeLessThan(5);
    }
    // 2026 births: none has reached 5.
    const young = trades.find((t) => t.birthYear === 2026)!;
    expect(young.reached5.includes('1')).toBe(false);
  });
});
