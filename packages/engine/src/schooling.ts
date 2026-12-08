/**
 * Schooling completed (plan §5.5 step 1).
 *
 * Each birth cohort's shares by level come from the Wittgenstein Centre (WCDE). Where a drawn
 * person lands within them follows the parents' position, through a Gaussian copula: the parents'
 * position z_p and the child's z_c are standard normal with correlation ρ (fitted to the World
 * Bank GDIM parent-child tables), and the child's level is the one whose band of the cohort's
 * cumulative shares contains Φ(z_c).
 *
 * The parents' position is their rank among the cohort's parents:
 * - where a survey hand applies, by the higher of the mother's and father's schooling, drawn
 *   uniformly within that level's band of the cohort's parents (the hand tables give the band);
 * - where the family comes from published tables (family.ts), the parents' drawn position z_p;
 * - elsewhere, by the household's place among the year's births (births.ts; assumed to stand in
 *   for the parents' schooling, with the same ρ).
 *
 * The cohort's shares describe the people who reach adulthood, and child deaths fall more on
 * households with less income, so the level cut points are placed among the drawn persons who
 * reach SCHOOLING_MIN_AGE: the parents' positions are weighted by the birth cohort's mix of
 * wealth fifths at that age (the same mortality model the life walk uses; each fifth spans its
 * share of the year's births, births.ts), and the cut points
 * on z_c solve, for each level k, P(z_c < c_k | reached the age) = the cohort's share below k.
 * Where the parents' position is drawn from the tables, it follows the wealth position with
 * correlation λ (family.ts), so within a fifth z_c ~ N(ρλ·z_w, 1 − ρ²λ²). Where a survey hand
 * ranks parents by schooling, the wealth fifths stand in for it (λ = 1).
 */

import { normCdf, probit, shiftLogit } from './dmath.ts';
import { familyRhos, parentsLambda } from './family.ts';
import { surveyFor } from './hand.ts';
import { birthTenths } from './births.ts';
import { baseDeathProbability, CohortCalibration, mortalityProfile } from './mortality.ts';
import { Stream } from './prng.ts';
import { levelAt, perturbDist } from './sample.ts';
import {
  EDU_LEVELS,
  SCHOOL_LEVELS,
  type BirthHand,
  type CountryShard,
  type SchoolLevel,
  type Sex,
} from './types.ts';
import type { World } from './world.ts';

/** Schooling is told only for drawn persons who reached this age. */
export const SCHOOLING_MIN_AGE = 25;
const RHO_MIN = -0.2;
const RHO_MAX = 0.97;
const EDGE = 1e-12;
/** WIC base year (projections from here) and last reconstructed year. */
export const WIC_BASE_YEAR = 2020;
const WIC_LAST_RECONSTRUCTED = 2015;

function yearIndex(country: CountryShard, birthYear: number): number {
  const i = birthYear - country.startYear;
  if (i < 0 || i >= country.schooling.rho.length) {
    throw new Error(`${country.iso3}: no schooling table for ${birthYear}`);
  }
  return i;
}

/**
 * Sources of a birth cohort's shares: the reconstruction for years read up to 2015, the
 * projections from 2020 (and for countries read from 2020 at older ages), both in between; plus
 * the parent-child source when `withRho`.
 */
export function schoolingSources(
  country: CountryShard,
  birthYear: number,
  withRho: boolean,
): string[] {
  const s = country.schooling;
  const read = birthYear + s.readOffset;
  const fromBase = s.basis.shares === 'base-year' && read < WIC_BASE_YEAR;
  const out = [
    ...(read < WIC_BASE_YEAR && !fromBase ? s.src.reconstruction : []),
    ...(read > WIC_LAST_RECONSTRUCTED || fromBase ? s.src.projection : []),
  ];
  return withRho ? [...out, ...s.src.rho] : out;
}

/** Shares of the birth cohort by level in this world: one logit shift on every cumulative share. */
export function cohortSchooling(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  world: World,
): number[] {
  const s = country.schooling;
  const i = yearIndex(country, birthYear);
  const p = s[sex][i]!;
  const shift = s.logitSd[i]! * world.shock(`edu:${country.iso3}`);
  const out: number[] = [];
  let cum = 0;
  let prev = 0;
  for (let k = 0; k < p.length; k++) {
    cum += p[k]!;
    const c = k === p.length - 1 ? 1 : shiftLogit(Math.min(cum, 1), shift);
    out.push(Math.max(0, c - prev));
    prev = Math.max(prev, c);
  }
  return out;
}

/** Correlation of parents' and child's positions in this world. */
export function schoolingRho(country: CountryShard, birthYear: number, world: World): number {
  const s = country.schooling;
  const i = yearIndex(country, birthYear);
  const r = s.rho[i]! + s.rhoSd[i]! * world.shock(`edu:rho:${country.iso3}`);
  return Math.min(RHO_MAX, Math.max(RHO_MIN, r));
}

function normalized(p: number[]): number[] {
  let t = 0;
  for (const v of p) t += v;
  return t > 0 ? p.map((v) => v / t) : p.map(() => 1 / p.length);
}

/**
 * Shares of the cohort's parents by the higher of the mother's and father's level (EDU_LEVELS),
 * from the survey hand's perturbed tables (the same perturbation the hand was drawn with).
 */
export function parentsSchooling(country: CountryShard, birthYear: number, world: World): number[] {
  const s = surveyFor(country, birthYear);
  if (!s) throw new Error(`${country.iso3}: no survey hand for ${birthYear}`);
  const g = `hand:${s.id}`;
  const out = new Array<number>(EDU_LEVELS.length).fill(0);
  const place = normalized(perturbDist(s.place, world, `${g}:place`));
  for (let cell = 0; cell < place.length; cell++) {
    const pc = place[cell]!;
    if (pc <= 0) continue;
    const p = Math.floor(cell / 2);
    const u = cell % 2;
    const dec = normalized(perturbDist(s.wealth[p]![u]!, world, `${g}:wealth:${p}:${u}`));
    for (let q = 0; q < 5; q++) {
      const pq = pc * (dec[2 * q]! + dec[2 * q + 1]!);
      if (pq <= 0) continue;
      const mom = normalized(
        perturbDist(s.motherEdu[p]![u]![q]!, world, `${g}:mother:${p}:${u}:${q}`),
      );
      for (let m = 0; m < EDU_LEVELS.length; m++) {
        const pm = pq * mom[m]!;
        if (pm <= 0) continue;
        const dad = normalized(
          perturbDist(s.fatherEdu[u]![q]![m]!, world, `${g}:father:${u}:${q}:${m}`),
        );
        for (let f = 0; f < EDU_LEVELS.length; f++) out[Math.max(m, f)]! += pm * dad[f]!;
      }
    }
  }
  return normalized(out);
}

/** The parents' rank among the cohort's parents (0–1). */
function parentsRank(
  country: CountryShard,
  birthYear: number,
  hand: BirthHand,
  wealthRank: number,
  world: World,
  stream: Stream,
): number {
  if (hand.tier !== 'survey') return wealthRank;
  const shares = parentsSchooling(country, birthYear, world);
  const k = Math.max(EDU_LEVELS.indexOf(hand.motherEdu), EDU_LEVELS.indexOf(hand.fatherEdu));
  let below = 0;
  for (let j = 0; j < k; j++) below += shares[j]!;
  return below + stream.uniform() * shares[k]!;
}

export { levelAt };

export function sampleSchooling(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  hand: BirthHand,
  wealthRank: number,
  world: World,
  seed: number,
): SchoolLevel {
  return schoolingPosition(country, sex, birthYear, hand, wealthRank, world, seed).level;
}

/** Points per wealth fifth in the integrals over the cohort's positions. */
const FIFTH_POINTS = 10;
const CUT_BOUND = 8;
const CUT_STEPS = 48;

interface Survivors {
  /** Share of those who reach SCHOOLING_MIN_AGE in each wealth fifth, poorest first. */
  v: number[];
  /** [fifth] positions among the year's births (probit), at FIFTH_POINTS midpoints. */
  z: number[][];
}

const survivorCache = new WeakMap<CountryShard, WeakMap<World, Map<string, Survivors>>>();

/**
 * The birth cohort at SCHOOLING_MIN_AGE: its mix of wealth fifths (the same mortality model the
 * life walk uses) and, within each fifth, the positions among the year's births it spans.
 */
export function survivorFifths(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  hand: BirthHand,
  world: World,
): Survivors {
  const key = `${sex}:${birthYear}:${hand.tier}`;
  let byWorld = survivorCache.get(country);
  if (!byWorld) {
    byWorld = new WeakMap();
    survivorCache.set(country, byWorld);
  }
  let byKey = byWorld.get(world);
  if (!byKey) {
    byKey = new Map();
    byWorld.set(world, byKey);
  }
  const hit = byKey.get(key);
  if (hit) return hit;

  const profile = mortalityProfile(country, birthYear, 0.5, hand, world);
  const cohort = new CohortCalibration(profile);
  for (let age = 0; age < SCHOOLING_MIN_AGE; age++) {
    cohort.next(baseDeathProbability(country, sex, birthYear + age, age, world));
  }
  const mix = cohort.mix();
  const perFifth = mix.length / 5; // 1 stratum per fifth, 2 with a family from the tables, 8 with a survey hand
  const v = [0, 0, 0, 0, 0];
  for (let st = 0; st < mix.length; st++) v[Math.floor(st / perFifth)]! += mix[st]!;

  const tenths = birthTenths(country, birthYear, hand, world);
  const z: number[][] = [];
  let lo = 0;
  for (let q = 0; q < 5; q++) {
    const width = tenths[2 * q]! + tenths[2 * q + 1]!;
    z.push(
      Array.from({ length: FIFTH_POINTS }, (_, j) =>
        probit(Math.min(1 - EDGE, Math.max(EDGE, lo + ((j + 0.5) / FIFTH_POINTS) * width))),
      ),
    );
    lo += width;
  }
  const out = { v, z };
  byKey.set(key, out);
  return out;
}

/**
 * Slope of the child's schooling position z_c on the household's wealth position: ρλ where the
 * parents come from the tables, ρ elsewhere (a survey hand's parents stand in, λ = 1).
 */
export function schoolingSlope(
  country: CountryShard,
  birthYear: number,
  hand: BirthHand,
  world: World,
): number {
  const lambda = hand.tier === 'tables' ? parentsLambda(familyRhos(country, world)) : 1;
  return schoolingRho(country, birthYear, world) * lambda;
}

const cutCache = new WeakMap<CountryShard, WeakMap<World, Map<string, number[]>>>();

/**
 * Cut points on z_c between the levels (one fewer than the levels), placed so that the cohort's
 * shares hold among the drawn persons who reach SCHOOLING_MIN_AGE (see the header).
 */
export function survivorCuts(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  hand: BirthHand,
  world: World,
): number[] {
  const key = `${sex}:${birthYear}:${hand.tier}`;
  let byWorld = cutCache.get(country);
  if (!byWorld) {
    byWorld = new WeakMap();
    cutCache.set(country, byWorld);
  }
  let byKey = byWorld.get(world);
  if (!byKey) {
    byKey = new Map();
    byWorld.set(world, byKey);
  }
  const hit = byKey.get(key);
  if (hit) return hit;

  const { v, z } = survivorFifths(country, sex, birthYear, hand, world);
  const slope = schoolingSlope(country, birthYear, hand, world);
  const sd = Math.sqrt(1 - slope * slope);
  const below = (c: number) => {
    let t = 0;
    for (let q = 0; q < 5; q++) {
      let m = 0;
      for (const zw of z[q]!) m += normCdf((c - slope * zw) / sd);
      t += (v[q]! * m) / FIFTH_POINTS;
    }
    return t;
  };
  const shares = cohortSchooling(country, sex, birthYear, world);
  const cuts: number[] = [];
  let cum = 0;
  for (let k = 0; k < shares.length - 1; k++) {
    cum += shares[k]!;
    let lo = cuts.length ? cuts[cuts.length - 1]! : -CUT_BOUND;
    let hi = CUT_BOUND;
    if (cum <= 0) {
      cuts.push(-CUT_BOUND);
      continue;
    }
    for (let it = 0; it < CUT_STEPS; it++) {
      const mid = (lo + hi) / 2;
      if (below(mid) < cum) lo = mid;
      else hi = mid;
    }
    cuts.push((lo + hi) / 2);
  }
  byKey.set(key, cuts);
  return cuts;
}

/**
 * The drawn person's level and their position among the cohort on the normal scale (z), which
 * income as an adult also follows.
 */
export function schoolingPosition(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  hand: BirthHand,
  /** The birth's position among the year's births (births.ts). */
  wealthPosition: number,
  world: World,
  seed: number,
): { level: SchoolLevel; z: number } {
  const stream = new Stream(seed, 'life.schooling');
  const clamp = (u: number) => Math.min(1 - EDGE, Math.max(EDGE, u));
  const zp =
    hand.tier === 'tables'
      ? hand.parentsZ
      : probit(clamp(parentsRank(country, birthYear, hand, wealthPosition, world, stream)));
  const rho = schoolingRho(country, birthYear, world);
  const zc = rho * zp + Math.sqrt(1 - rho * rho) * probit(clamp(stream.uniform()));
  const cuts = survivorCuts(country, sex, birthYear, hand, world);
  let k = 0;
  while (k < cuts.length && zc >= cuts[k]!) k++;
  return { level: SCHOOL_LEVELS[k]!, z: zc };
}

/** Share of the birth cohort at `level` or above (for "none", the share with no schooling). */
export function shareAtLeast(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  level: SchoolLevel,
  world: World,
): number {
  return atLeast(cohortSchooling(country, sex, birthYear, world), level);
}

/** Share of `shares` (over SCHOOL_LEVELS) at `level` or above; for "none", the share at none. */
export function atLeast(shares: number[], level: SchoolLevel): number {
  const k = SCHOOL_LEVELS.indexOf(level);
  if (k === 0) return shares[0]!;
  let t = 0;
  for (let j = k; j < shares.length; j++) t += shares[j]!;
  return t;
}
