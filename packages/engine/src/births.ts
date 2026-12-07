/**
 * Births across a country's households (see docs/methodology/en/04-wealth.md, "Births by
 * household wealth").
 *
 * The income scale ranks people: a household's rank is the share of the country's people living
 * on less. Births are not spread like people: poorer households have more children. Each draw
 * therefore first takes the birth's position among the cohort's births (u, uniform on 0-1), then
 * reads the household's rank among people from it. Births in wealth fifth q (0 = poorest) are in
 * proportion to exp(β·c_q), c_q the fifth's centred rank (+0.4 to −0.4), with β the shard's
 * slope for the year (fitted to DHS fertility by wealth quintile), and spread evenly within the
 * fifth. Where a survey hand applies, the survey's own births by wealth decile give the mix.
 *
 * Correlations that describe births (the family at birth, the parents' place for schooling)
 * work on the position; mortality strata and the income scale use the rank.
 */

import { dexp } from './dmath.ts';
import { surveyFor } from './hand.ts';
import { perturbDist } from './sample.ts';
import type { BirthHand, CountryShard } from './types.ts';
import type { World } from './world.ts';

const CENTRED = [0.4, 0.2, 0, -0.2, -0.4];

/** The slope of births on the wealth fifths in this world (never below zero). */
export function birthsBeta(country: CountryShard, birthYear: number, world: World): number {
  const b = country.birthsByWealth;
  const v = b.beta[birthYear - country.startYear];
  if (v === undefined) throw new Error(`${country.iso3}: no births slope for ${birthYear}`);
  return Math.max(0, v + b.betaSd * world.shock(`births:wealth:${country.iso3}`));
}

/** Share of the year's births in each wealth fifth, poorest first, without a survey hand. */
export function birthShares(country: CountryShard, birthYear: number, world: World): number[] {
  const beta = birthsBeta(country, birthYear, world);
  const w = CENTRED.map((c) => dexp(beta * c));
  const total = w.reduce((a, b) => a + b, 0);
  return w.map((x) => x / total);
}

/**
 * Share of the year's births in each tenth of households, poorest first: the survey hand's own
 * (its places' wealth deciles, as perturbed in this world) where one applies, else the fifths'
 * shares split evenly.
 */
export function birthTenths(
  country: CountryShard,
  birthYear: number,
  hand: BirthHand,
  world: World,
): number[] {
  const s = hand.tier === 'survey' ? surveyFor(country, birthYear) : null;
  if (s) {
    const g = `hand:${s.id}`;
    const norm = (v: number[]) => {
      const t = v.reduce((a, b) => a + b, 0);
      return t > 0 ? v.map((x) => x / t) : v;
    };
    const place = norm(perturbDist(s.place, world, `${g}:place`));
    const out = new Array<number>(10).fill(0);
    for (let cell = 0; cell < place.length; cell++) {
      const pc = place[cell]!;
      if (pc <= 0) continue;
      const p = Math.floor(cell / 2);
      const u = cell % 2;
      const dec = norm(perturbDist(s.wealth[p]![u]!, world, `${g}:wealth:${p}:${u}`));
      for (let d = 0; d < 10; d++) out[d]! += pc * dec[d]!;
    }
    return norm(out);
  }
  return birthShares(country, birthYear, world).flatMap((x) => [x / 2, x / 2]);
}

/** Cumulative bounds (11 values, 0 to 1) of the tenths' shares. */
function bounds(tenths: number[]): number[] {
  const out = [0];
  for (const x of tenths) out.push(out[out.length - 1]! + x);
  out[out.length - 1] = 1;
  return out;
}

/** The household's rank among people (0-1) at position `u` among the year's births. */
export function rankAt(tenths: number[], u: number): number {
  const g = bounds(tenths);
  let d = 0;
  while (d < 9 && (u >= g[d + 1]! || tenths[d]! <= 0)) d++;
  const f = tenths[d]! > 0 ? (u - g[d]!) / tenths[d]! : 0.5;
  return (d + Math.min(1, Math.max(0, f))) / 10;
}

/** The position among the year's births (0-1) of a household at rank `rank` among people. */
export function positionAt(tenths: number[], rank: number): number {
  const g = bounds(tenths);
  const r = Math.min(1, Math.max(0, rank));
  const d = Math.min(9, Math.floor(r * 10));
  return g[d]! + (r * 10 - d) * tenths[d]!;
}
