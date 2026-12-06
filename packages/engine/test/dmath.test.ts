import fc from 'fast-check';
import { describe, expect, it } from 'vitest';
import { dexp, shiftLogit } from '../src/dmath.ts';

describe('dexp', () => {
  it('agrees with Math.exp to within a few ulps', () => {
    fc.assert(
      fc.property(fc.double({ min: -700, max: 700, noNaN: true }), (x) => {
        const a = dexp(x);
        const b = Math.exp(x);
        return Math.abs(a - b) <= 4e-16 * Math.abs(b) + Number.MIN_VALUE;
      }),
      { numRuns: 20_000 },
    );
  });

  it('handles edges', () => {
    expect(dexp(0)).toBe(1);
    expect(dexp(1000)).toBe(Infinity);
    expect(dexp(-1000)).toBe(0);
    expect(Number.isNaN(dexp(NaN))).toBe(true);
  });

  it('has stable bit patterns (golden values)', () => {
    expect([dexp(1), dexp(-2.5), dexp(0.123456789), dexp(42)]).toMatchSnapshot();
  });
});

describe('shiftLogit', () => {
  it('is the identity for a zero shift and keeps probabilities in (0, 1)', () => {
    fc.assert(
      fc.property(
        fc.double({ min: 1e-9, max: 1 - 1e-9, noNaN: true }),
        fc.double({ min: -5, max: 5, noNaN: true }),
        (p, s) => {
          const q = shiftLogit(p, s);
          return shiftLogit(p, 0) === p && q > 0 && q < 1 && (s > 0 ? q >= p : q <= p);
        },
      ),
    );
  });
});
