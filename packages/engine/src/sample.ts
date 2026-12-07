/** Sampling helpers shared by the draw steps. */

import { dexp } from './dmath.ts';
import type { Stream } from './prng.ts';
import type { Dist } from './types.ts';
import type { World } from './world.ts';

/** Samples an index proportionally to non-negative weights. */
export function pickWeighted(weights: readonly number[], stream: Stream): number {
  let total = 0;
  for (const w of weights) total += w;
  let u = stream.uniform() * total;
  for (let i = 0; i < weights.length; i++) {
    u -= weights[i]!;
    if (u < 0) return i;
  }
  return weights.length - 1;
}

/** Largest log-scale spread given to one share, so tiny cells can't swing without bound. */
const MAX_SIGMA = 1.5;

/**
 * A distribution's shares in this world: each share p is multiplied by e^(σz) with
 * σ = 1/√(ess·p), one standard-normal z per share and group, then renormalized. This matches a
 * Dirichlet draw with concentration ess to first order (the spread of a Gamma(α) is about
 * 1/√α on the log scale). Zero shares stay zero; the central world returns p unchanged.
 */
export function perturbDist(dist: Dist, world: World, group: string): number[] {
  const out: number[] = [];
  for (let k = 0; k < dist.p.length; k++) {
    const p = dist.p[k]!;
    if (p <= 0) {
      out.push(0);
      continue;
    }
    const z = world.shock(`${group}:${k}`);
    if (z === 0) {
      out.push(p);
      continue;
    }
    const sigma = Math.min(MAX_SIGMA, 1 / Math.sqrt(dist.ess * p));
    out.push(p * dexp(sigma * z));
  }
  return out;
}

/** Index of the level whose band of `shares` contains u. */
export function levelAt(shares: readonly number[], u: number): number {
  let cum = 0;
  for (let k = 0; k < shares.length - 1; k++) {
    cum += shares[k]!;
    if (u < cum) return k;
  }
  return shares.length - 1;
}
