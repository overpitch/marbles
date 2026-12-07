/**
 * International migration (plan §5.2 step 4).
 *
 * For each birth country the shard stores the share of people born there who live abroad, by
 * sex, age group and stock year (the World Bank's 1960–1980, then the UN's 1990–2024; see the
 * pipeline's migration stage), and where they live. Along a drawn person's life the engine
 * follows their birth cohort's share abroad, A(age, year):
 *
 * - at home, they move abroad with probability max(0, A_next − A_now) / (1 − A_now);
 * - abroad, they move back with probability max(0, A_now − A_next) / A_now;
 *
 * where A_now = A(age, year) (0 at birth) and A_next = A(age + 1, year + 1). Across many draws
 * the share of each birth cohort living abroad then follows the stock figures. A destination
 * is drawn from the birth country's emigrants' destinations that year. People who leave and
 * return between two years, and moves between foreign countries, are not simulated.
 */

import { shiftLogit } from './dmath.ts';
import type { CountryShard, MigrationTables, Sex } from './types.ts';
import type { World } from './world.ts';

/** Index and weight for linear interpolation of `x` over ascending `xs`, clamped at the ends. */
function bracket(xs: number[], x: number): [number, number] {
  if (x <= xs[0]!) return [0, 0];
  const last = xs.length - 1;
  if (x >= xs[last]!) return [last - 1, 1];
  let i = 0;
  while (x > xs[i + 1]!) i++;
  return [i, (x - xs[i]!) / (xs[i + 1]! - xs[i]!)];
}

function lerp(row: number[], i: number, f: number): number {
  return f === 0 || i + 1 >= row.length ? row[i]! : row[i]! + f * (row[i + 1]! - row[i]!);
}

/**
 * Share of people born in `country`, of `sex`, aged `age` in `year`, who live abroad, in this
 * world. Interpolated over age-group midpoints and stock years; held outside them.
 */
export function shareAbroad(
  country: CountryShard,
  sex: Sex,
  age: number,
  year: number,
  world: World,
): number {
  const m = country.migration;
  if (!m) return 0;
  const table = m[sex];
  const [yi, yf] = m.years.length > 1 ? bracket(m.years, year) : [0, 0];
  const [ai, af] = bracket(m.ageMid, age);
  const a0 = lerp(table[yi]!, ai, af);
  const a1 = yf > 0 ? lerp(table[yi + 1]!, ai, af) : a0;
  const share = a0 + yf * (a1 - a0);
  const sd =
    m.logitSd[Math.min(Math.max(year, country.startYear), country.endYear) - country.startYear] ??
    0;
  return shiftLogit(share, sd * world.shock(`mig:${country.iso3}`));
}

/** Weights over `migration.dest.iso3` for a move in `year`. */
export function destinationWeights(m: MigrationTables, year: number): number[] {
  const [i, f] = m.years.length > 1 ? bracket(m.years, year) : [0, 0];
  const a = m.dest.share[i]!;
  const b = m.dest.share[Math.min(i + 1, m.dest.share.length - 1)]!;
  return a.map((v, k) => v + f * (b[k]! - v));
}

/**
 * Probability of moving during the year at `age` (from `year` to `year + 1`): abroad if at home,
 * back home if abroad.
 */
export function moveProbability(
  country: CountryShard,
  sex: Sex,
  age: number,
  year: number,
  abroad: boolean,
  world: World,
): number {
  if (!country.migration) return 0;
  const now = age === 0 ? 0 : shareAbroad(country, sex, age, year, world);
  const next = shareAbroad(country, sex, age + 1, year + 1, world);
  if (abroad) return now > 0 ? Math.max(0, now - next) / now : 1;
  return now < 1 ? Math.max(0, next - now) / (1 - now) : 0;
}
