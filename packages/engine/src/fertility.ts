/**
 * Children ever born (see docs/methodology/en/04f-children.md).
 *
 * 1. **Cohort mean.** Completed fertility of the women born in the country and year (WPP, along
 *    the cohort diagonal), with this world's log-scale shock.
 * 2. **Schooling.** Relative fertility at each level of schooling (WIC2023, 2020-2025), scaled in
 *    each world and renormalized over the cohort's shares, so the cohort's mean is unchanged.
 *    The drawn person's mean is the one for their own level.
 * 3. **Number.** Parity progression ratios for that mean: the lines fitted to DHS distributions
 *    (logit PPR_k linear in the log of the mean), shifted together so the mean is exact. The
 *    count is drawn by progressing parity by parity.
 * 4. **Timing.** Each child's birth age is drawn from the cohort's age profile (uniform within
 *    the 5-year group); for men, MALE_AGE_OFFSET years older (assumed). Only children born
 *    before the drawn person's death or the reference year count.
 *
 * Men are given the women's distribution for their level (assumed): WPP publishes fertility by
 * the age of mothers only.
 */

import { dexp, dlog } from './dmath.ts';
import { Stream } from './prng.ts';
import { pickWeighted } from './sample.ts';
import { cohortSchooling } from './schooling.ts';
import type { CountryShard, SchoolLevel, Sex } from './types.ts';
import { SCHOOL_LEVELS } from './types.ts';
import type { World } from './world.ts';

/** The children sentence shows for a drawn person who reached this age (or had a child). */
export const CHILDREN_MIN_AGE = 25;
/** Fathers are taken to be this many years older than mothers at each birth (assumed). */
export const MALE_AGE_OFFSET = 4;
const MAX_CHILDREN = 30;
const BISECT_STEPS = 80;

function row<T>(country: CountryShard, arr: T[], birthYear: number, what: string): T {
  const v = arr[birthYear - country.startYear];
  if (v === undefined) throw new Error(`${country.iso3}: no ${what} for ${birthYear}`);
  return v;
}

/** Completed fertility of the women born in `birthYear`, in this world. */
export function cohortFertility(country: CountryShard, birthYear: number, world: World): number {
  const f = country.fertility;
  const mean = row(country, f.mean, birthYear, 'fertility');
  const sd = row(country, f.logSd, birthYear, 'fertility SD');
  return mean * dexp(sd * world.shock(`fert:${country.iso3}`));
}

/** Mean children at each level of SCHOOL_LEVELS for people of `sex` born in `birthYear`. */
export function fertilityByLevel(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  world: World,
): number[] {
  const f = country.fertility;
  const scale = Math.max(0, 1 + f.gradientSd * world.shock(`fert:edu:${country.iso3}`));
  const rel = f.logRelative.map((x) => dexp(scale * x));
  const shares = cohortSchooling(country, sex, birthYear, world);
  let norm = 0;
  for (let k = 0; k < rel.length; k++) norm += shares[k]! * rel[k]!;
  const mean = cohortFertility(country, birthYear, world);
  return rel.map((r) => (mean * r) / norm);
}

const logistic = (x: number) => 1 / (1 + dexp(-x));

/** Mean of the distribution given by PPR_0..PPR_9 (PPR_9 held beyond 9 children). */
export function pprMean(q: number[]): number {
  let s = 1;
  let total = 0;
  for (const x of q) {
    s *= x;
    total += s;
  }
  const t = q[q.length - 1]!;
  return t >= 1 ? Infinity : total + (s * t) / (1 - t);
}

/**
 * Parity progression ratios PPR_0..PPR_9 for a distribution with mean `mean`: the fitted lines
 * at log(mean), plus `p0Shift` on PPR_0, plus a common logit shift found by bisection so the
 * mean is exact.
 */
export function parityProgression(
  ppr: { a: number[]; b: number[] },
  mean: number,
  p0Shift = 0,
): number[] {
  const lm = dlog(mean);
  const base = ppr.a.map((a, k) => a + ppr.b[k]! * lm + (k === 0 ? p0Shift : 0));
  let lo = -30;
  let hi = 30;
  for (let i = 0; i < BISECT_STEPS; i++) {
    const mid = 0.5 * (lo + hi);
    if (pprMean(base.map((x) => logistic(x + mid))) < mean) lo = mid;
    else hi = mid;
  }
  const c = 0.5 * (lo + hi);
  return base.map((x) => logistic(x + c));
}

/** P(N = k) for k = 0..top-1, then P(N >= top). */
export function parityShares(q: number[], top = 12): number[] {
  const out: number[] = [];
  let s = 1;
  for (let k = 0; k < top; k++) {
    const x = q[Math.min(k, q.length - 1)]!;
    out.push(s * (1 - x));
    s *= x;
  }
  out.push(s);
  return out;
}

/** The PPRs for a drawn person of `sex` at schooling `level`, in this world. */
export function personPprs(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  level: SchoolLevel,
  world: World,
): number[] {
  const f = country.fertility;
  const mean = fertilityByLevel(country, sex, birthYear, world)[SCHOOL_LEVELS.indexOf(level)]!;
  return parityProgression(f.ppr, mean, f.ppr.p0Sd * world.shock(`fert:p0:${country.iso3}`));
}

/**
 * Children born to the drawn person before age `reached` (their age at death, or their age in
 * the reference year): the completed number from their PPRs, each with a birth age from the
 * cohort's profile.
 */
export function sampleChildren(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  level: SchoolLevel,
  reached: number,
  world: World,
  seed: number,
): number {
  const f = country.fertility;
  const q = personPprs(country, sex, birthYear, level, world);
  const stream = new Stream(seed, 'life.children');
  let completed = 0;
  while (completed < MAX_CHILDREN && stream.bernoulli(q[Math.min(completed, q.length - 1)]!)) {
    completed++;
  }
  const profile = row(country, f.profile, birthYear, 'fertility profile');
  const offset = f.minAge + (sex === 'male' ? MALE_AGE_OFFSET : 0);
  let born = 0;
  for (let i = 0; i < completed; i++) {
    const g = pickWeighted(profile, stream);
    if (offset + 5 * (g + stream.uniform()) < reached) born++;
  }
  return born;
}

/** Source ids for a drawn person's children. */
export function fertilitySources(country: CountryShard): string[] {
  const { src } = country.fertility;
  return [...src.mean, ...src.relative, ...src.shape];
}
