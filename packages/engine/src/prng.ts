/**
 * Counter-based pseudo-random numbers.
 *
 * Every value is a pure function of (seed, stream, counter), built only from 32-bit integer
 * operations (Math.imul, shifts, xor). Results are therefore bit-identical in every JavaScript
 * engine, and a decision's randomness never depends on how many numbers earlier steps used.
 */

const TWO_32 = 4294967296;

/** Final avalanche of MurmurHash3 (fmix32). */
function fmix32(h: number): number {
  h ^= h >>> 16;
  h = Math.imul(h, 0x85ebca6b);
  h ^= h >>> 13;
  h = Math.imul(h, 0xc2b2ae35);
  h ^= h >>> 16;
  return h >>> 0;
}

/** Mixes any number of 32-bit words into one well-distributed uint32. */
export function hash32(...words: number[]): number {
  let h = 0x9747b28c;
  for (const w of words) {
    let k = Math.imul(w >>> 0, 0xcc9e2d51);
    k = (k << 15) | (k >>> 17);
    k = Math.imul(k, 0x1b873593);
    h ^= k;
    h = (h << 13) | (h >>> 19);
    h = (Math.imul(h, 5) + 0xe6546b64) | 0;
  }
  h ^= words.length * 4;
  return fmix32(h);
}

/** FNV-1a hash of a string (UTF-16 code units), used to name streams. */
export function hashString(s: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/** A named, independent stream of random numbers derived from a seed. */
export class Stream {
  private counter = 0;
  private readonly key: number;

  constructor(
    private readonly seed: number,
    name: string,
  ) {
    this.key = hashString(name);
  }

  /** Next uniform uint32. */
  nextU32(): number {
    return hash32(this.seed, this.key, this.counter++);
  }

  /** Uniform in [0, 1), exactly representable (k / 2^32). */
  uniform(): number {
    return this.nextU32() / TWO_32;
  }

  /** Uniform integer in [0, n). Bias is below n / 2^32, negligible for our n. */
  int(n: number): number {
    return Math.floor(this.uniform() * n);
  }

  /**
   * Approximately standard normal (Irwin–Hall: sum of 12 uniforms − 6).
   * Uses only addition, so it is bit-reproducible; tails are bounded at ±6, which is
   * fine for parameter-uncertainty shocks.
   */
  normal(): number {
    let s = 0;
    for (let i = 0; i < 12; i++) s += this.uniform();
    return s - 6;
  }

  /** True with probability p, decided by an integer comparison. */
  bernoulli(p: number): boolean {
    if (p <= 0) return false;
    if (p >= 1) return true;
    return this.nextU32() < Math.floor(p * TWO_32);
  }
}

/** Seeds are uint32. Draws a fresh one from the platform's crypto RNG. */
export function freshSeed(): number {
  const buf = new Uint32Array(1);
  globalThis.crypto.getRandomValues(buf);
  return buf[0]!;
}
