import { describe, expect, it } from 'vitest';
import { Stream, hash32, hashString } from '../src/prng.ts';

describe('prng', () => {
  it('is a pure function of seed, stream name and counter (golden values)', () => {
    // Golden values pin the generator: changing them changes every published draw.
    expect(hash32(0)).toBe(hash32(0));
    expect([hash32(1, 2, 3), hashString('birth.country')]).toMatchSnapshot();
    const s = new Stream(42, 'test');
    expect([s.nextU32(), s.nextU32(), s.nextU32()]).toMatchSnapshot();
  });

  it('gives independent streams for different names', () => {
    const a = new Stream(7, 'a');
    const b = new Stream(7, 'b');
    expect(a.nextU32()).not.toBe(b.nextU32());
  });

  it('produces roughly uniform values', () => {
    const s = new Stream(123, 'uniform');
    const bins = new Array<number>(10).fill(0);
    const n = 100_000;
    for (let i = 0; i < n; i++) bins[Math.floor(s.uniform() * 10)]!++;
    for (const b of bins) expect(Math.abs(b - n / 10)).toBeLessThan(5 * Math.sqrt(n / 10));
  });

  it('produces approximately standard normal shocks', () => {
    const s = new Stream(9, 'normal');
    let sum = 0;
    let sq = 0;
    const n = 50_000;
    for (let i = 0; i < n; i++) {
      const z = s.normal();
      sum += z;
      sq += z * z;
    }
    expect(Math.abs(sum / n)).toBeLessThan(0.03);
    expect(Math.abs(sq / n - 1)).toBeLessThan(0.03);
  });

  it('bernoulli matches its probability', () => {
    const s = new Stream(5, 'b');
    let hits = 0;
    const n = 100_000;
    for (let i = 0; i < n; i++) if (s.bernoulli(0.137)) hits++;
    expect(Math.abs(hits / n - 0.137)).toBeLessThan(0.005);
  });
});
