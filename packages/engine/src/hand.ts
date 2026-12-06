/**
 * Birth hands (plan §5.2 step 3): the place, household wealth and parents' schooling a drawn
 * person is born into, sampled from a survey's chain of conditional tables. Each table's shares
 * are perturbed per plausible world (see perturbDist).
 */

import { perturbDist, pickWeighted } from './sample.ts';
import { Stream } from './prng.ts';
import { EDU_LEVELS, type BirthHand, type CountryShard, type HandSurvey } from './types.ts';
import type { World } from './world.ts';

/** The survey whose hand applies to `birthYear`: the nearest in time among those covering it. */
export function surveyFor(country: CountryShard, birthYear: number): HandSurvey | null {
  let best: HandSurvey | null = null;
  for (const s of country.hands?.surveys ?? []) {
    if (birthYear < s.fromYear) continue;
    if (!best || Math.abs(s.year - birthYear) < Math.abs(best.year - birthYear)) best = s;
  }
  return best;
}

export function sampleHand(
  country: CountryShard,
  birthYear: number,
  world: World,
  seed: number,
): BirthHand {
  const s = surveyFor(country, birthYear);
  if (!s) return { tier: 'none' };
  const g = `hand:${s.id}`;
  const cell = pickWeighted(
    perturbDist(s.place, world, `${g}:place`),
    new Stream(seed, 'birth.place'),
  );
  const p = Math.floor(cell / 2);
  const u = cell % 2;
  const wealthDist = s.wealth[p]![u]!;
  const decile =
    1 +
    pickWeighted(
      perturbDist(wealthDist, world, `${g}:wealth:${p}:${u}`),
      new Stream(seed, 'birth.decile'),
    );
  const q = Math.floor((decile - 1) / 2);
  const m = pickWeighted(
    perturbDist(s.motherEdu[p]![u]![q]!, world, `${g}:mother:${p}:${u}:${q}`),
    new Stream(seed, 'birth.mother'),
  );
  const f = pickWeighted(
    perturbDist(s.fatherEdu[u]![q]![m]!, world, `${g}:father:${u}:${q}:${m}`),
    new Stream(seed, 'birth.father'),
  );
  return {
    tier: 'survey',
    survey: s.id,
    surveyYear: s.year,
    place: s.places[p]!,
    urban: u === 1,
    wealthDecile: decile,
    motherEdu: EDU_LEVELS[m]!,
    fatherEdu: EDU_LEVELS[f]!,
  };
}
