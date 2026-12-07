/**
 * Income as an adult (see docs/methodology/en/04g-adult-wealth.md).
 *
 * The household a drawn person lives in as an adult gets a position among the households of
 * their country on the normal scale, z_a = a·z_s + b·z_p + c·ε, where z_p is the household
 * they were born into (its within-country rank) and z_s their own position in schooling (see
 * schooling.ts). a and b are set so that z_a correlates with z_p by r (GDIM's income
 * elasticity, read as a correlation) and with z_s by kappa (assumed), given the correlation
 * rho of z_s with z_p (the schooling persistence). Where those imply a negative weight on the
 * parents, the weight is set to zero. The rank is held over adult life, and placed on the
 * world's income scale through the distribution of the country the drawn person lives in.
 */

import { normCdf, probit } from './dmath.ts';
import { Stream } from './prng.ts';
import { schoolingRho } from './schooling.ts';
import type { CountryShard } from './types.ts';
import type { World } from './world.ts';

/** Income as an adult is shown for drawn people who reached this age. */
export const ADULT_MIN_AGE = 25;
const EDGE = 1e-12;
const MAX_CORR = 0.95;

const clamp01 = (x: number, hi = MAX_CORR) => Math.min(hi, Math.max(0, x));

/** Weights (a on schooling, b on parents, c on noise) for this world. */
export function adultWeights(
  country: CountryShard,
  birthYear: number,
  world: World,
): { a: number; b: number; c: number } {
  const m = country.adultWealth;
  const r = clamp01(m.r + m.rSd * world.shock(`adult:r:${country.iso3}`));
  const k = clamp01(m.kappa + m.kappaSd * world.shock('adult:kappa'));
  const rho = schoolingRho(country, birthYear, world);
  const d = 1 - rho * rho;
  let a = (k - rho * r) / d;
  let b = (r - rho * k) / d;
  if (b < 0) {
    a = k;
    b = 0;
  } else if (a < 0) {
    a = 0;
    b = r;
  }
  const explained = a * a + b * b + 2 * a * b * rho;
  if (explained > MAX_CORR * MAX_CORR) {
    const s = MAX_CORR / Math.sqrt(explained);
    a *= s;
    b *= s;
  }
  return { a, b, c: Math.sqrt(Math.max(0, 1 - (a * a + b * b + 2 * a * b * rho))) };
}

/** The adult household's rank (0-1) among the country's households. */
export function sampleAdultRank(
  country: CountryShard,
  birthYear: number,
  birthRank: number,
  schoolingZ: number,
  world: World,
  seed: number,
): number {
  const clamp = (u: number) => Math.min(1 - EDGE, Math.max(EDGE, u));
  const { a, b, c } = adultWeights(country, birthYear, world);
  const zp = probit(clamp(birthRank));
  const eps = probit(clamp(new Stream(seed, 'life.adultWealth').uniform()));
  return normCdf(a * schoolingZ + b * zp + c * eps);
}
