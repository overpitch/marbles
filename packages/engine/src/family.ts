/**
 * The family a drawn person is born into where no survey hand applies (requirements §3.4): urban
 * or rural, and each parent's schooling, from published tables (FamilyTables).
 *
 * Positions are standard normal and tied to the household's wealth position z_w = Φ⁻¹(rank):
 * - urban: z_u = a_u·z_w + √(1 − a_u²)·ε, urban when Φ(z_u) > 1 − (urban share);
 * - mother: z_m = a_m·z_w + √(1 − a_m²)·ε;
 * - father: z_f = b·z_m + c·z_w + d·ε, so corr(z_f, z_w) = a_f and corr(z_f, z_m) = r;
 * and each parent's level is the one whose band of the year's mothers' (fathers') shares contains
 * Φ(z). The parents' position for the child's schooling is their mean position, rescaled to
 * unit variance: z_p = (z_m + z_f) / √(2 + 2r), whose correlation with z_w is
 * λ = (a_m + a_f) / √(2 + 2r).
 */

import { normCdf, probit, shiftLogit } from './dmath.ts';
import { Stream } from './prng.ts';
import { levelAt } from './sample.ts';
import { SCHOOL_LEVELS, type BirthHand, type CountryShard } from './types.ts';
import type { World } from './world.ts';

const RHO_MAX = 0.97;
const EDGE = 1e-12;

function yearIndex(country: CountryShard, birthYear: number): number {
  const i = birthYear - country.startYear;
  if (i < 0 || i >= country.family.urban.length) {
    throw new Error(`${country.iso3}: no family table for ${birthYear}`);
  }
  return i;
}

const clampRho = (r: number) => Math.min(RHO_MAX, Math.max(0, r));
const clampU = (u: number) => Math.min(1 - EDGE, Math.max(EDGE, u));

export interface FamilyRhos {
  urban: number;
  mother: number;
  father: number;
  /** Mother-father, kept where the three correlations form a valid correlation matrix. */
  parents: number;
}

/** The correlations in this world. */
export function familyRhos(country: CountryShard, world: World): FamilyRhos {
  const f = country.family;
  const iso = country.iso3;
  const urban = clampRho(f.urbanRho + f.urbanRhoSd * world.shock(`family:urbanRho:${iso}`));
  const mother = clampRho(f.motherRho + f.motherRhoSd * world.shock(`family:motherRho:${iso}`));
  const father = clampRho(f.fatherRho + f.fatherRhoSd * world.shock(`family:fatherRho:${iso}`));
  const raw = f.parentsRho + f.parentsRhoSd * world.shock('family:parentsRho');
  // Valid (positive definite) for r within mother·father ± √((1 − mother²)(1 − father²)).
  const centre = mother * father;
  const half = 0.98 * Math.sqrt((1 - mother * mother) * (1 - father * father));
  const parents = Math.min(centre + half, Math.max(centre, raw));
  return { urban, mother, father, parents };
}

/** Correlation of the parents' position z_p with the household's wealth position. */
export function parentsLambda(r: FamilyRhos): number {
  return (r.mother + r.father) / Math.sqrt(2 + 2 * r.parents);
}

/** The urban share in this world. */
export function urbanShare(country: CountryShard, birthYear: number, world: World): number {
  const f = country.family;
  const i = yearIndex(country, birthYear);
  return shiftLogit(f.urban[i]!, f.urbanLogitSd[i]! * world.shock(`family:urban:${country.iso3}`));
}

/** Shares of the year's mothers (or fathers) by level, in this world. */
export function parentsShares(
  country: CountryShard,
  who: 'mothers' | 'fathers',
  birthYear: number,
  world: World,
): number[] {
  const f = country.family;
  const i = yearIndex(country, birthYear);
  const p = f[who][i]!;
  const shift = f.parentsLogitSd[i]! * world.shock(`family:${who}:${country.iso3}`);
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

/** Draws urban or rural and the parents' schooling, given the household's wealth rank. */
export function sampleFamily(
  country: CountryShard,
  birthYear: number,
  wealthRank: number,
  world: World,
  seed: number,
): BirthHand {
  const r = familyRhos(country, world);
  const stream = new Stream(seed, 'birth.family');
  const zw = probit(clampU(wealthRank));
  const noise = () => probit(clampU(stream.uniform()));
  const zu = r.urban * zw + Math.sqrt(1 - r.urban * r.urban) * noise();
  const zm = r.mother * zw + Math.sqrt(1 - r.mother * r.mother) * noise();
  const b = (r.parents - r.mother * r.father) / (1 - r.mother * r.mother);
  const c = r.father - b * r.mother;
  const d = Math.sqrt(Math.max(0, 1 - (b * b + c * c + 2 * b * c * r.mother)));
  const zf = b * zm + c * zw + d * noise();
  const mothers = parentsShares(country, 'mothers', birthYear, world);
  const fathers = parentsShares(country, 'fathers', birthYear, world);
  return {
    tier: 'tables',
    urban: normCdf(zu) > 1 - urbanShare(country, birthYear, world),
    motherLevel: SCHOOL_LEVELS[levelAt(mothers, normCdf(zm))]!,
    fatherLevel: SCHOOL_LEVELS[levelAt(fathers, normCdf(zf))]!,
    parentsZ: (zm + zf) / Math.sqrt(2 + 2 * r.parents),
  };
}

/** Sources of a family drawn from the tables. */
export function familySources(country: CountryShard): string[] {
  const s = country.family.src;
  return [...s.urban, ...s.parents, ...s.rho];
}
