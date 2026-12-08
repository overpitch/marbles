/**
 * Income as an adult (see docs/methodology/en/04g-adult-wealth.md).
 *
 * The household a drawn person lives in as an adult gets a position among the households of
 * their country on the normal scale, z_a = a·z_s + b·z_p + c·ε, where z_p is the household
 * they were born into (its within-country rank) and z_s their own position in schooling (see
 * schooling.ts). a and b are set so that z_a correlates with z_p by r (GDIM's income
 * elasticity, read as a correlation) and with z_s by kappa, given the correlation rho of z_s
 * with z_p (the schooling persistence). kappa is the correlation of women's (men's) schooling
 * with the wealth of the household they live in, fitted to DHS tables by the family stage
 * (FamilyTables.motherRho, fatherRho) and sharing their shocks. Where those imply a negative weight on the
 * parents, the weight is set to zero. z_p here is the household's position among the year's
 * births (births.ts). The rank is z_a's place among the cohort's drawn persons who reach
 * ADULT_MIN_AGE (deaths in childhood thin the poorer households), held over adult life, and
 * placed on the world's income scale through the distribution of the country the drawn person
 * lives in.
 */

import { normCdf, probit } from './dmath.ts';
import { familyRhos } from './family.ts';
import { Stream } from './prng.ts';
import { schoolingRho, schoolingSlope, survivorFifths } from './schooling.ts';
import type { BirthHand, CountryShard, Sex } from './types.ts';
import type { World } from './world.ts';

/** Income as an adult is shown for drawn people who reached this age. */
export const ADULT_MIN_AGE = 25;
const EDGE = 1e-12;
const MAX_CORR = 0.95;

const clamp01 = (x: number, hi = MAX_CORR) => Math.min(hi, Math.max(0, x));

/**
 * Correlation of a woman's (man's) schooling position with her (his) household's wealth
 * position: the family stage's fit to DHS schooling by wealth quintile, in this world.
 */
export function schoolingKappa(country: CountryShard, sex: Sex, world: World): number {
  const r = familyRhos(country, world);
  return sex === 'female' ? r.mother : r.father;
}

/** Weights (a on schooling, b on parents, c on noise) for this world. */
export function adultWeights(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  world: World,
): { a: number; b: number; c: number } {
  const m = country.adultWealth;
  const r = clamp01(m.r + m.rSd * world.shock(`adult:r:${country.iso3}`));
  const k = clamp01(schoolingKappa(country, sex, world));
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

/** Grid on which the adults' distribution is tabulated (z from −CDF_BOUND to CDF_BOUND). */
const CDF_BOUND = 6;
const CDF_STEP = 0.05;
const cdfCache = new WeakMap<CountryShard, WeakMap<World, Map<string, number[]>>>();

/**
 * Distribution of z_a among the birth cohort's drawn persons who reach ADULT_MIN_AGE, tabulated:
 * a mixture over the survivors' wealth fifths and the births' positions within each
 * (schooling.ts), with z_a | z_w ~ N((a·s + b)·z_w, a²(1 − s²) + c²), s the slope of z_c on z_w.
 */
function adultCdfTable(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  hand: BirthHand,
  world: World,
): number[] {
  const key = `${sex}:${birthYear}:${hand.tier}`;
  let byWorld = cdfCache.get(country);
  if (!byWorld) {
    byWorld = new WeakMap();
    cdfCache.set(country, byWorld);
  }
  let byKey = byWorld.get(world);
  if (!byKey) {
    byKey = new Map();
    byWorld.set(world, byKey);
  }
  const hit = byKey.get(key);
  if (hit) return hit;
  const { a, b, c } = adultWeights(country, sex, birthYear, world);
  const { v, z } = survivorFifths(country, sex, birthYear, hand, world);
  const s = schoolingSlope(country, birthYear, hand, world);
  const slope = a * s + b;
  const sd = Math.sqrt(Math.max(1e-9, a * a * (1 - s * s) + c * c));
  const n = Math.round((2 * CDF_BOUND) / CDF_STEP);
  const table: number[] = [];
  for (let i = 0; i <= n; i++) {
    const x = -CDF_BOUND + i * CDF_STEP;
    let t = 0;
    for (let q = 0; q < 5; q++) {
      const zs = z[q]!;
      let m = 0;
      for (const zw of zs) m += normCdf((x - slope * zw) / sd);
      t += (v[q]! * m) / zs.length;
    }
    table.push(t);
  }
  byKey.set(key, table);
  return table;
}

function adultCdf(table: number[], x: number): number {
  const f = (Math.min(CDF_BOUND, Math.max(-CDF_BOUND, x)) + CDF_BOUND) / CDF_STEP;
  const i = Math.min(table.length - 2, Math.floor(f));
  return table[i]! + (f - i) * (table[i + 1]! - table[i]!);
}

/**
 * The adult household's rank (0-1) among the country's households: z_a placed among those of
 * the birth cohort who reach ADULT_MIN_AGE, so that the ranks of adults are spread evenly over
 * the country's households even though deaths in childhood fall more on poorer households.
 */
export function sampleAdultRank(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  hand: BirthHand,
  /** The birth's position among the year's births (births.ts). */
  birthPosition: number,
  schoolingZ: number,
  world: World,
  seed: number,
): number {
  const clamp = (u: number) => Math.min(1 - EDGE, Math.max(EDGE, u));
  const { a, b, c } = adultWeights(country, sex, birthYear, world);
  const zw = probit(clamp(birthPosition));
  const eps = probit(clamp(new Stream(seed, 'life.adultWealth').uniform()));
  const za = a * schoolingZ + b * zw + c * eps;
  return clamp(adultCdf(adultCdfTable(country, sex, birthYear, hand, world), za));
}
