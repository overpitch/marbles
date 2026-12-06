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
 * Applies a logit-scale shock to a probability: logit(p') = logit(p) + shift.
 * Computed as p·m / (1 − p + p·m) with m = e^shift, so no log is needed.
 */
export function shiftLogit(p: number, shift: number): number {
  if (shift === 0 || p <= 0 || p >= 1) return p;
  const m = dexp(shift);
  return (p * m) / (1 - p + p * m);
}
