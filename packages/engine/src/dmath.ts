/**
 * Deterministic math.
 *
 * ECMAScript leaves Math.exp/log/pow "implementation-approximated", so results can differ in
 * the last bit between engines. Basic arithmetic (+ − × ÷) is exact IEEE 754 everywhere, so
 * functions built only from it give identical results in Chrome, Safari, Firefox and Node.
 */

const LN2_HI = 6.9314718036912381649e-1; // high bits of ln 2 (exact in double)
const LN2_LO = 1.90821492927058770002e-10; // ln 2 − LN2_HI
const INV_LN2 = 1.442695040888963387;

const f64 = new Float64Array(1);
const u32 = new Uint32Array(f64.buffer);
const HI = new Uint8Array(new Uint16Array([1]).buffer)[0] === 1 ? 1 : 0; // little-endian → 1

/** 2^k for integer k in [-1022, 1023], built from the exponent bits. */
function pow2(k: number): number {
  u32[HI] = (k + 1023) << 20;
  u32[1 - HI] = 0;
  return f64[0]!;
}

/** Deterministic e^x. Relative error < 2e-16 for |x| < 700. */
export function dexp(x: number): number {
  if (Number.isNaN(x)) return NaN;
  if (x > 700) return Infinity;
  if (x < -700) return 0;
  const k = Math.round(x * INV_LN2);
  const r = x - k * LN2_HI - k * LN2_LO; // |r| <= ~0.347
  // Taylor series to r^13 / 13!, Horner form.
  let p = 1 / 6227020800;
  p = p * r + 1 / 479001600;
  p = p * r + 1 / 39916800;
  p = p * r + 1 / 3628800;
  p = p * r + 1 / 362880;
  p = p * r + 1 / 40320;
  p = p * r + 1 / 5040;
  p = p * r + 1 / 720;
  p = p * r + 1 / 120;
  p = p * r + 1 / 24;
  p = p * r + 1 / 6;
  p = p * r + 0.5;
  p = p * r + 1;
  p = p * r + 1;
  return p * pow2(k);
}

/**
 * Deterministic natural log. Scales x by powers of 2 (exact) into [√½, √2), then sums the
 * series ln m = 2·atanh(t), t = (m − 1)/(m + 1), |t| < 0.172, to t^29.
 */
export function dlog(x: number): number {
  if (Number.isNaN(x) || x < 0) return NaN;
  if (x === 0) return -Infinity;
  if (x === Infinity) return Infinity;
  let m = x;
  let e = 0;
  while (m >= 2) {
    m /= 2;
    e++;
  }
  while (m < 1) {
    m *= 2;
    e--;
  }
  if (m > Math.SQRT2) {
    m /= 2;
    e++;
  }
  const t = (m - 1) / (m + 1);
  const t2 = t * t;
  let s = 1 / 29;
  for (let k = 27; k >= 1; k -= 2) s = s * t2 + 1 / k;
  return e * LN2_HI + e * LN2_LO + 2 * t * s;
}

/**
 * Applies a logit-scale shock to a probability: logit(p') = logit(p) + shift.
 * Computed as p·m / (1 − p + p·m) with m = e^shift, so no log is needed.
 */
export function shiftLogit(p: number, shift: number): number {
  if (shift === 0 || p <= 0 || p >= 1) return p;
  const m = dexp(shift);
  return (p * m) / (1 - p + p * m);
}

/**
 * Deterministic standard normal CDF, Φ(x). Uses the Chebyshev fit to erfc from Numerical
 * Recipes (fractional error below 1.2e-7) with dexp, so it is bit-reproducible.
 */
export function normCdf(x: number): number {
  const z = Math.abs(x) / Math.SQRT2;
  const t = 1 / (1 + 0.5 * z);
  const poly =
    -1.26551223 +
    t *
      (1.00002368 +
        t *
          (0.37409196 +
            t *
              (0.09678418 +
                t *
                  (-0.18628806 +
                    t *
                      (0.27886807 +
                        t *
                          (-1.13520398 +
                            t * (1.48851587 + t * (-0.82215223 + t * 0.17087277))))))));
  const erfc = t * dexp(-z * z + poly);
  return x >= 0 ? 1 - 0.5 * erfc : 0.5 * erfc;
}

const PROBIT_BOUND = 8.3;

/** Deterministic inverse of normCdf on (0, 1), by bisection (no log needed). */
export function probit(u: number): number {
  if (!(u > 0)) return -PROBIT_BOUND;
  if (!(u < 1)) return PROBIT_BOUND;
  let lo = -PROBIT_BOUND;
  let hi = PROBIT_BOUND;
  for (let i = 0; i < 56; i++) {
    const mid = 0.5 * (lo + hi);
    if (normCdf(mid) < u) lo = mid;
    else hi = mid;
  }
  return 0.5 * (lo + hi);
}
