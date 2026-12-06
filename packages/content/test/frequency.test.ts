import fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import { boundLike, freqValue, toFrequency } from '../src/frequency.ts';
import { createTranslator, formatFreq, messages } from '../src/index.ts';

const t = createTranslator('en', messages.en!);
const show = (p: number, lo?: number, hi?: number) => formatFreq(toFrequency(p, lo, hi), t);

describe('toFrequency', () => {
  it.each([
    // [p, lo, hi, expected]
    [0.142, 0.12, 0.17, 'about 1 in 7'],
    [0.0137, 0.012, 0.016, 'about 1 in 70'],
    [0.0137, 0.0135, 0.0139, 'about 1 in 73'],
    [0.0013, 0.001, 0.002, 'about 1 in 800'],
    [0.62, 0.55, 0.7, 'about 60 out of 100'],
    [0.62, 0.61, 0.63, 'about 62 out of 100'],
    [0.64, 0.62, 0.66, 'about 65 out of 100'],
    [0.557, 0.498, 0.607, 'about 55 out of 100'],
    [0.2, 0.2, 0.2, 'about 20 out of 100'],
    [0.1, 0.1, 0.1, 'about 1 in 10'],
    [0.993, 0.99, 0.995, 'about 993 out of 1,000'],
    [0.9999, 0.9998, 1, 'nearly all'],
    [0, 0, 0, 'none'],
    [1, 1, 1, 'all'],
    [0.00004, 0.000038, 0.000042, 'about 1 in 25,000'],
    [0.00004, 0.00002, 0.00006, 'about 1 in 20,000'],
  ])('p=%f [%f, %f] → %s', (p, lo, hi, expected) => {
    expect(show(p, lo, hi)).toBe(expected);
  });

  it('never strays outside the range when a candidate fits, and stays close otherwise', () => {
    fc.assert(
      fc.property(
        fc.double({ min: 0.00001, max: 0.99999, noNaN: true }),
        fc.double({ min: 0, max: 0.5, noNaN: true }),
        (p, rel) => {
          const lo = p * (1 - rel);
          const hi = Math.min(1, p * (1 + rel));
          const v = freqValue(toFrequency(p, lo, hi));
          // Finest candidate is at most 0.5 units of its rounding away from p.
          return Math.abs(v - p) <= Math.max(hi - lo, 0.006 * p + 0.0051);
        },
      ),
      { numRuns: 5000 },
    );
  });
});

describe('boundLike', () => {
  it('keeps the point estimate form', () => {
    const point = toFrequency(0.142, 0.12, 0.17);
    expect(formatFreq(boundLike(point, 0.12), t, true)).toBe('1 in 8');
    expect(formatFreq(boundLike(point, 0.17), t, true)).toBe('1 in 6');
    const pct = toFrequency(0.62, 0.55, 0.7);
    expect(formatFreq(boundLike(pct, 0.553), t, true)).toBe('55 out of 100');
  });
});
