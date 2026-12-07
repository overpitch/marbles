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
 * - elsewhere, by the household's wealth rank within the country (assumed to stand in for the
 *   parents' schooling, with the same ρ).
 */

import { normCdf, probit, shiftLogit } from './dmath.ts';
import { surveyFor } from './hand.ts';
import { Stream } from './prng.ts';
import { perturbDist } from './sample.ts';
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

/** Index of the level whose band of `shares` contains u. */
export function levelAt(shares: number[], u: number): number {
  let cum = 0;
  for (let k = 0; k < shares.length - 1; k++) {
    cum += shares[k]!;
    if (u < cum) return k;
  }
  return shares.length - 1;
}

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

/**
 * The drawn person's level and their position among the cohort on the normal scale (z), which
 * income as an adult also follows.
 */
export function schoolingPosition(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  hand: BirthHand,
  wealthRank: number,
  world: World,
  seed: number,
): { level: SchoolLevel; z: number } {
  const stream = new Stream(seed, 'life.schooling');
  const clamp = (u: number) => Math.min(1 - EDGE, Math.max(EDGE, u));
  const zp = probit(clamp(parentsRank(country, birthYear, hand, wealthRank, world, stream)));
  const rho = schoolingRho(country, birthYear, world);
  const zc = rho * zp + Math.sqrt(1 - rho * rho) * probit(clamp(stream.uniform()));
  const shares = cohortSchooling(country, sex, birthYear, world);
  return { level: SCHOOL_LEVELS[levelAt(shares, normCdf(zc))]!, z: zc };
}

/** Share of the birth cohort at `level` or above (for "none", the share with no schooling). */
export function shareAtLeast(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  level: SchoolLevel,
  world: World,
): number {
  const shares = cohortSchooling(country, sex, birthYear, world);
  const k = SCHOOL_LEVELS.indexOf(level);
  if (k === 0) return shares[0]!;
  let t = 0;
  for (let j = k; j < shares.length; j++) t += shares[j]!;
  return t;
}
