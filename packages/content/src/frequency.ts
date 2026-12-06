/**
 * Natural frequencies (requirements §9): "about 1 in 7", "about 23 out of 100".
 *
 * Precision follows confidence. Candidate roundings are tried from coarse to fine, and the first
 * one that stays inside the uncertainty range, and within a quarter of the range's width of the
 * estimate itself, is used: a wide range
 * gives "about 1 in 70", a narrow one "about 1 in 73". Displays are whole numbers with at most
 * three significant figures.
 *
 * Forms: below 1 in 5 → "1 in N"; up to 99 in 100 → "N out of 100"; above that → "N out of
 * 1,000", or "nearly all".
 */

export type Freq =
  | { kind: 'none' }
  | { kind: 'all' }
  | { kind: 'nearlyAll' }
  | { kind: 'oneIn'; n: number }
  | { kind: 'outOf'; k: number; of: 100 | 1000 };

/** The value a frequency stands for, as a probability. */
export function freqValue(f: Freq): number {
  switch (f.kind) {
    case 'none':
      return 0;
    case 'all':
      return 1;
    case 'nearlyAll':
      return 0.9995;
    case 'oneIn':
      return 1 / f.n;
    case 'outOf':
      return f.k / f.of;
  }
}

function roundSig(x: number, sig: number): number {
  if (x === 0) return 0;
  const mag = Math.pow(10, Math.floor(Math.log10(Math.abs(x))) - sig + 1);
  return Math.round(x / mag) * mag;
}

function roundTo(x: number, step: number): number {
  return Math.round(x / step) * step;
}

/** Candidate displays for p, from coarsest to finest. */
function candidates(p: number): Freq[] {
  if (p <= 0) return [{ kind: 'none' }];
  if (p >= 1) return [{ kind: 'all' }];
  if (p < 0.2) {
    const inv = 1 / p;
    const oneIn: Freq[] = [1, 2, 3].map((sig) => ({
      kind: 'oneIn',
      n: Math.max(2, Math.round(roundSig(inv, sig))),
    }));
    // "1 in 6" and "1 in 7" are far apart; if neither fits a narrow range, say "15 out of 100".
    if (p >= 0.05) oneIn.push({ kind: 'outOf', k: Math.max(1, Math.round(p * 100)), of: 100 });
    return oneIn;
  }
  if (p <= 0.99) {
    return [10, 5, 1].map((step) => ({
      kind: 'outOf',
      k: Math.min(99, Math.max(1, roundTo(p * 100, step))),
      of: 100,
    }));
  }
  const k = Math.round(p * 1000);
  if (k >= 1000) return [{ kind: 'nearlyAll' }];
  return [{ kind: 'outOf', k: Math.max(991, k), of: 1000 }];
}

/** Hedged display for a point estimate, as precise as its range justifies. */
export function toFrequency(p: number, lo = p, hi = p): Freq {
  const c = candidates(p);
  const low = Math.min(lo, p);
  const high = Math.max(hi, p);
  for (const f of c) {
    const v = freqValue(f);
    if (v >= low && v <= high && Math.abs(v - p) <= 0.25 * (high - low)) return f;
  }
  return c[c.length - 1]!;
}

/** Display for a range bound, in the same form as the point estimate so they compare easily. */
export function boundLike(point: Freq, p: number): Freq {
  if (point.kind === 'oneIn') {
    if (p <= 0) return { kind: 'none' };
    return { kind: 'oneIn', n: Math.max(2, Math.round(roundSig(1 / p, 2))) };
  }
  if (point.kind === 'outOf') {
    const max = point.of - 1;
    return { kind: 'outOf', k: Math.min(max, Math.max(1, Math.round(p * point.of))), of: point.of };
  }
  return toFrequency(p);
}
