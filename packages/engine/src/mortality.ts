/**
 * Circumstance-adjusted mortality (plan §5.2 step 4).
 *
 * Each year a drawn person's chance of dying is the life-table value times a relative risk for
 * their stratum, divided by the average relative risk of everyone in their birth cohort still
 * alive that year:
 *
 *     q_i(a, t) = q(a, t) × RR_i(a) / Σ_s w_s(a) RR_s(a)
 *
 * The weights w_s start at the cohort's mix of strata at birth (births.ts: poorer fifths have
 * more births) and follow it as the cohort ages
 * (strata with higher risk thin out faster). The cohort's average death probability therefore
 * equals the life table's in every year, while poorer households lose more of their members.
 *
 * Strata: the household's wealth fifth; with a family from the published tables also urban or
 * rural (5 × 2 = 10 strata); with a survey-based birth hand urban or rural and the mother's
 * schooling (5 × 2 × 4 = 40 strata). Relative risks come from the shard's mortality block: a
 * wealth gradient per age band for everyone; under age 5 with a family from the tables, the
 * wealth gradient net of residence and the rural rate ratio (DHS published rates); under age 5
 * with a survey hand, a joint model of wealth, rural and mother's schooling.
 *
 * Everything here is arithmetic on the draw's world (plus dexp), so it is bit-reproducible.
 */

import { birthShares } from './births.ts';
import { dexp, normCdf, probit, shiftLogit } from './dmath.ts';
import { familyRhos, urbanShare } from './family.ts';
import { surveyFor } from './hand.ts';
import { perturbDist } from './sample.ts';
import {
  EDU_LEVELS,
  type BirthHand,
  type CountryShard,
  type Dist,
  type MortalityGradients,
  type Sex,
} from './types.ts';
import type { World } from './world.ts';

/** A stratum's place in the cohort, and the relative risk for each age band. */
export interface MortalityProfile {
  /** Share of the birth cohort in each stratum. */
  weights: number[];
  /** [band][stratum] relative risk (unnormalized). */
  rr: number[][];
  /** The drawn person's stratum. */
  person: number;
  /** Lower age bound of each band. */
  bands: number[];
}

/** Midpoint rank of wealth fifth `q` (0–4), centred: +0.4 for the poorest, −0.4 the richest. */
function centredRank(q: number): number {
  return 0.5 - (q + 0.5) / 5;
}

/** Wealth fifth (0–4) of a within-country rank. */
export function quintileOf(rank: number): number {
  return Math.min(4, Math.max(0, Math.floor(rank * 5)));
}

/** Log RII of the wealth gradient per band, in this world. */
function wealthGradient(m: MortalityGradients, world: World): number[] {
  const { g, sd, shock } = m.wealth;
  return g.map((v, b) => v + sd[b]! * world.shock(shock[b]!));
}

/** Joint under-5 coefficients per band in this world: coef + L·z (correlated shocks). */
function handCoefficients(m: MortalityGradients, world: World): number[][] {
  const h = m.hand!;
  return h.coef.map((coef, b) => {
    const z = coef.map((_, k) => world.shock(`rr:mics:${b}:${k}`));
    return coef.map((c, i) => {
      let s = c;
      const row = h.chol[b]![i]!;
      for (let k = 0; k <= i; k++) s += row[k]! * z[k]!;
      return s;
    });
  });
}

function normalized(p: number[]): number[] {
  let t = 0;
  for (const v of p) t += v;
  return t > 0 ? p.map((v) => v / t) : p.map(() => 1 / p.length);
}

/** Cohort mix over (wealth fifth, rural, mother's level) from a survey's perturbed tables. */
function handCohortWeights(country: CountryShard, birthYear: number, world: World): number[] {
  const s = surveyFor(country, birthYear)!;
  const g = `hand:${s.id}`;
  const pd = (d: Dist, group: string) => normalized(perturbDist(d, world, group));
  const w = new Array<number>(5 * 2 * 4).fill(0);
  const place = pd(s.place, `${g}:place`);
  for (let cell = 0; cell < place.length; cell++) {
    const pc = place[cell]!;
    if (pc <= 0) continue;
    const p = Math.floor(cell / 2);
    const u = cell % 2;
    const dec = pd(s.wealth[p]![u]!, `${g}:wealth:${p}:${u}`);
    for (let q = 0; q < 5; q++) {
      const pq = pc * (dec[2 * q]! + dec[2 * q + 1]!);
      if (pq <= 0) continue;
      const mom = pd(s.motherEdu[p]![u]![q]!, `${g}:mother:${p}:${u}:${q}`);
      for (let m = 0; m < 4; m++) w[stratum(q, u === 0, m)]! += pq * mom[m]!;
    }
  }
  return w;
}

/** 8-point Gauss–Legendre nodes and weights on [−1, 1]. */
const GL_X = [
  -0.9602898564975363, -0.7966664774136267, -0.525532409916329, -0.1834346424956498,
  0.1834346424956498, 0.525532409916329, 0.7966664774136267, 0.9602898564975363,
];
const GL_W = [
  0.1012285362903763, 0.2223810344533745, 0.3137066458778873, 0.362683783378362, 0.362683783378362,
  0.3137066458778873, 0.2223810344533745, 0.1012285362903763,
];
const Z_BOUND = 8.3;

/**
 * Cohort mix over (wealth fifth, rural) for families from the published tables: the births'
 * shares of the fifths (births.ts) times the chance that a family in the fifth is rural, as
 * family.ts draws it (urban when a_u·z_w + √(1 − a_u²)·ε exceeds Φ⁻¹(1 − urban share)), averaged
 * over the fifth's births positions z_w by Gauss–Legendre quadrature against the normal density.
 */
const tablesCache = new WeakMap<CountryShard, WeakMap<World, Map<number, number[]>>>();

function tablesCohortWeights(country: CountryShard, birthYear: number, world: World): number[] {
  let byWorld = tablesCache.get(country);
  if (!byWorld) {
    byWorld = new WeakMap();
    tablesCache.set(country, byWorld);
  }
  let byYear = byWorld.get(world);
  if (!byYear) {
    byYear = new Map();
    byWorld.set(world, byYear);
  }
  const hit = byYear.get(birthYear);
  if (hit) return hit;
  const w = computeTablesWeights(country, birthYear, world);
  byYear.set(birthYear, w);
  return w;
}

function computeTablesWeights(country: CountryShard, birthYear: number, world: World): number[] {
  const shares = birthShares(country, birthYear, world);
  const a = familyRhos(country, world).urban;
  const t = probit(1 - urbanShare(country, birthYear, world));
  const sd = Math.sqrt(1 - a * a);
  const w = new Array<number>(10).fill(0);
  let cum = 0;
  let lo = -Z_BOUND;
  for (let q = 0; q < 5; q++) {
    const share = shares[q]!;
    cum += share;
    const hi = q === 4 ? Z_BOUND : probit(cum);
    let mass = 0;
    let urban = 0;
    // Two panels per fifth: the outer fifths reach far into the tails.
    const cut = q === 0 ? Math.max(lo, hi - 2) : q === 4 ? Math.min(hi, lo + 2) : (lo + hi) / 2;
    for (const [p0, p1] of [
      [lo, cut],
      [cut, hi],
    ] as const) {
      const half = (p1 - p0) / 2;
      const mid = (p1 + p0) / 2;
      for (let k = 0; k < GL_X.length; k++) {
        const z = mid + half * GL_X[k]!;
        const f = half * GL_W[k]! * dexp(-0.5 * z * z);
        mass += f;
        urban += f * (1 - normCdf((t - a * z) / sd));
      }
    }
    const pu = mass > 0 ? urban / mass : 0.5;
    w[2 * q] = share * pu;
    w[2 * q + 1] = share * (1 - pu);
    lo = hi;
  }
  return w;
}

/** Under-5 net wealth gradient and rural log ratio per band, in this world. */
function ruralCoefficients(m: MortalityGradients, world: World) {
  const r = m.rural!;
  return {
    beta: r.beta.map((v, b) => v + r.betaSd[b]! * world.shock(m.wealth.shock[b]!)),
    rho: r.rho.map((v, b) => v + r.rhoSd[b]! * world.shock(r.shock[b]!)),
  };
}

function stratum(q: number, rural: boolean, m: number): number {
  return (q * 2 + (rural ? 1 : 0)) * 4 + m;
}

/** Strata, cohort weights and relative risks for one draw. */
export function mortalityProfile(
  country: CountryShard,
  birthYear: number,
  rank: number,
  hand: BirthHand,
  world: World,
): MortalityProfile {
  const m = country.mortality;
  const g = wealthGradient(m, world);
  const bands = m.bands;
  if (hand.tier === 'tables' && m.rural) {
    const { beta, rho } = ruralCoefficients(m, world);
    return {
      bands,
      weights: tablesCohortWeights(country, birthYear, world),
      rr: g.map((gb, b) =>
        Array.from({ length: 10 }, (_, s) => {
          const c = centredRank(Math.floor(s / 2));
          if (b >= beta.length) return dexp(gb * c);
          return dexp(beta[b]! * c + (s % 2 === 1 ? rho[b]! : 0));
        }),
      ),
      person: quintileOf(rank) * 2 + (hand.urban ? 0 : 1),
    };
  }
  if (hand.tier !== 'survey' || !m.hand) {
    return {
      bands,
      weights: birthShares(country, birthYear, world),
      rr: g.map((gb) => [0, 1, 2, 3, 4].map((q) => dexp(gb * centredRank(q)))),
      person: quintileOf(rank),
    };
  }
  const coef = handCoefficients(m, world);
  const n = 40;
  const rr = bands.map((_, b) =>
    Array.from({ length: n }, (_, s) => {
      const q = Math.floor(s / 8);
      const rural = Math.floor(s / 4) % 2 === 1;
      const mom = s % 4;
      const c = coef[b];
      if (!c) return dexp(g[b]! * centredRank(q));
      // terms: wealth, rural, mother_primary, mother_secondary, mother_higher
      const x = c[0]! * centredRank(q) + (rural ? c[1]! : 0) + (mom > 0 ? c[1 + mom]! : 0);
      return dexp(x);
    }),
  );
  const q = Math.floor((hand.wealthDecile - 1) / 2);
  return {
    bands,
    weights: handCohortWeights(country, birthYear, world),
    rr,
    person: stratum(q, !hand.urban, EDU_LEVELS.indexOf(hand.motherEdu)),
  };
}

function bandOf(bands: number[], age: number): number {
  let b = 0;
  while (b + 1 < bands.length && age >= bands[b + 1]!) b++;
  return b;
}

/**
 * Life-table death probability for `year`, including projected years: stored every few years
 * after the last estimate year and interpolated linearly in between; held after the last.
 */
export function baseDeathProbability(
  country: CountryShard,
  sex: Sex,
  year: number,
  age: number,
  world: World,
): number {
  const { q, qProj, qLogitSd, startYear, endYear } = country;
  if (age >= q.maxAge) return 1;
  let raw: number | undefined;
  if (year <= endYear) {
    raw = q[sex][year - startYear]?.[age];
  } else {
    const ys = qProj.years;
    const rows = qProj[sex];
    let i = 0;
    while (i < ys.length && ys[i]! < year) i++;
    if (i >= ys.length) {
      raw = rows[ys.length - 1]![age];
    } else {
      const y1 = ys[i]!;
      const r1 = rows[i]![age]!;
      const y0 = i === 0 ? endYear : ys[i - 1]!;
      const r0 = i === 0 ? q[sex][endYear - startYear]![age]! : rows[i - 1]![age]!;
      raw = r0 + ((year - y0) / (y1 - y0)) * (r1 - r0);
    }
  }
  if (raw === undefined) throw new Error(`${country.iso3}: no life table for ${year}, age ${age}`);
  const sd = qLogitSd[Math.min(year, endYear) - startYear] ?? 0;
  return shiftLogit(raw / q.scale, sd * world.shock(`q:${country.iso3}:${sex}`));
}

/** Expected-lifespan tail ends once survival is this small. */
const SURVIVAL_EPS = 1e-9;

/**
 * Expected age at death for someone of `profile`'s stratum still alive at exact age `ageToday`
 * and living in `residence` (their birth country unless they moved): the birth cohort is
 * followed from birth (so its mix at `ageToday` is right), then survival is summed over the
 * later years on the residence's life tables and their projections, plus half a year. Assumes
 * no further moves.
 */
export function expectedAgeAtDeath(
  country: CountryShard,
  sex: Sex,
  birthYear: number,
  ageToday: number,
  profile: MortalityProfile,
  world: World,
  residence: CountryShard = country,
): number {
  const cohort = new CohortCalibration(profile);
  let age = 0;
  for (; age < ageToday; age++) {
    cohort.next(baseDeathProbability(country, sex, birthYear + age, age, world));
  }
  let survival = 1;
  let years = 0;
  for (; survival > SURVIVAL_EPS; age++) {
    const year = birthYear + age;
    const qBirth = baseDeathProbability(country, sex, year, age, world);
    const q = cohort.next(
      qBirth,
      residence === country ? qBirth : baseDeathProbability(residence, sex, year, age, world),
    );
    survival *= 1 - q;
    years += survival;
    if (q >= 1) break;
  }
  return ageToday + years + 0.5;
}

/** Follows the birth cohort's mix year by year, from age 0; `next` advances one year. */
export class CohortCalibration {
  private w: number[];
  private age = 0;

  constructor(private readonly profile: MortalityProfile) {
    this.w = normalized(profile.weights);
  }

  /** The mix of strata among the cohort still alive at the current age. */
  mix(): number[] {
    return [...this.w];
  }

  /**
   * The person's death probability at the next age. `qBase` is the birth country's life-table
   * value, which moves the cohort; `qHere` is the life-table value where the person lives now
   * (the same unless they have moved abroad), to which their relative risk is applied.
   */
  next(qBase: number, qHere: number = qBase): number {
    const { rr, bands, person } = this.profile;
    const r = rr[bandOf(bands, this.age)]!;
    this.age++;
    if (qBase >= 1 || qHere >= 1) return 1;
    let mean = 0;
    for (let s = 0; s < r.length; s++) mean += this.w[s]! * r[s]!;
    if (!(mean > 0)) return qHere;
    const k = qBase / mean;
    let total = 0;
    for (let s = 0; s < r.length; s++) {
      const ws = this.w[s]! * (1 - Math.min(1, k * r[s]!));
      this.w[s] = ws;
      total += ws;
    }
    if (total > 0) for (let s = 0; s < r.length; s++) this.w[s]! /= total;
    return Math.min(1, (qHere === qBase ? k : qHere / mean) * r[person]!);
  }
}
