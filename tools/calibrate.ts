#!/usr/bin/env -S npx tsx
// Calibration suite, simulation side (plan §8): runs the engine over large birth cohorts of a
// data build, with the tables as published (no uncertainty shocks), and writes tallies with
// the engine's own targets to <build>/validation/sim.json. `marbles-pipeline validate` then
// compares them with published figures the model was not fitted to.
// Usage: npx tsx tools/calibrate.ts <build dir> [--n 200000] [--years 1955,1965,...]
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  cohortFertility,
  cohortSchooling,
  cohortSurvival,
  drawPerson,
  hash32,
  decodeCore,
  decodeCountry,
  memoryDataSource,
  SCHOOL_LEVELS,
  World,
  type CoreShard,
  type CountryShard,
  type DrawnPerson,
  type Manifest,
  type Sex,
} from '../packages/engine/src/index.ts';

const args = process.argv.slice(2);
const dir = args[0];
if (!dir) throw new Error('usage: calibrate.ts <build dir> [--n N] [--years Y1,Y2]');
const opt = (name: string) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
};
const N = Number(opt('--n') ?? 200_000);
const YEARS = (opt('--years') ?? '1955,1965,1975,1985,1995,2005,2015').split(',').map(Number);
const AGES = [1, 5, 15, 30, 50, 65];
const MIGRATION_YEAR = 2020;
const SALT = 0xca11_b8a7;

const read = <T>(p: string): T => JSON.parse(readFileSync(join(dir, p), 'utf8')) as T;
const manifest = read<Manifest>('manifest.json');
const core = decodeCore(read<CoreShard>('core.json'));
const shards = new Map(
  readdirSync(join(dir, 'country')).map((f) => {
    const c = decodeCountry(read<CountryShard>(`country/${f}`));
    return [c.iso3, c] as const;
  }),
);
const data = memoryDataSource(manifest, core, [...shards.values()]);
const central = World.central();
const ref = manifest.referenceYear;

type Counter = Record<string, number>;
const inc = (o: Counter, k: string, by = 1) => (o[k] = (o[k] ?? 0) + by);

/** Tenth (1–10) of a value on a 0–100 scale. */
const tenth = (x: number) => Math.min(10, Math.max(1, Math.floor(x / 10) + 1));

const reachedOf = (p: DrawnPerson) =>
  p.life.status === 'dead' ? p.life.ageAtDeath : p.life.ageToday;

/** Where the drawn person lived during `year` (moves take effect the year after). */
function residenceIn(p: DrawnPerson, year: number): string {
  let at = p.birth.iso3;
  for (const m of p.moves) if (m.year < year) at = m.to.iso3;
  return at;
}

const out: Record<string, unknown> = {
  build: manifest.build,
  referenceYear: ref,
  n: N,
  ages: AGES,
  migrationYear: MIGRATION_YEAR,
  levels: SCHOOL_LEVELS,
  cohorts: {},
};
const t0 = Date.now();
for (const Y of YEARS) {
  const births: Counter = {};
  const alive: Counter = {}; // iso3:sex:age → alive at exact age
  const bySex: Counter = {}; // iso3:sex → births
  const u5: Counter = {}; // iso3:q:births / iso3:q:deaths
  const u5Urban: Counter = {}; // iso3:u:births / iso3:u:deaths, u 1 urban, 0 rural (with a hand)
  const residence: Counter = {}; // alive in the reference year, by country of residence
  const mig: Counter = {}; // dest:total / dest:foreign, alive in MIGRATION_YEAR
  const school: Counter = {}; // iso3:sex:level, reached 25
  // iso3:sex:fifth:level, reached 25 and living in the birth country, by the fifth of the
  // household's rank as an adult (as DHS tabulates schooling by the household's wealth).
  const schoolByFifth: Counter = {};
  const kids: Counter = {}; // iso3:women / iso3:children / iso3:none, women who reached 50
  // Alive in the reference year: tenth of the household's rank among households in the country
  // of residence (iso3:tenth), and tenth of its place on the world scale (tenth).
  const rankLiving: Counter = {};
  const worldLiving: Counter = {};
  for (let i = 0; i < N; i++) {
    const p = await drawPerson(data, {
      seed: hash32(SALT, Y, i),
      birthYear: Y,
      uncertainty: false,
    });
    const c = p.birth.iso3;
    const sex = p.birth.sex;
    const reached = reachedOf(p);
    inc(births, c);
    inc(bySex, `${c}:${sex}`);
    for (const a of AGES) if (Y + a <= ref && reached >= a) inc(alive, `${c}:${sex}:${a}`);
    if (Y + 5 <= ref) {
      const q = Math.min(5, Math.floor(p.birth.wealth.rank * 5) + 1);
      inc(u5, `${c}:${q}:births`);
      if (reached < 5) inc(u5, `${c}:${q}:deaths`);
      const hand = p.birth.hand;
      if (hand.tier !== 'none') {
        const u = hand.urban ? 1 : 0;
        inc(u5Urban, `${c}:${u}:births`);
        if (reached < 5) inc(u5Urban, `${c}:${u}:deaths`);
      }
    }
    if (p.life.status === 'alive') {
      inc(residence, p.residence.iso3);
      const rank = p.adultWealth?.rank ?? p.birth.wealth.rank;
      inc(rankLiving, `${p.residence.iso3}:${tenth(rank * 100)}`);
      inc(worldLiving, String(tenth(p.endWealth.globalPercentile)));
    }
    const aliveIn2020 =
      Y <= MIGRATION_YEAR && (p.life.status === 'alive' || p.life.deathYear > MIGRATION_YEAR);
    if (aliveIn2020) {
      const d = residenceIn(p, MIGRATION_YEAR);
      inc(mig, `${d}:total`);
      if (d !== c) inc(mig, `${d}:foreign`);
    }
    if (p.schooling) inc(school, `${c}:${sex}:${p.schooling.level}`);
    if (p.schooling && p.adultWealth && p.adultWealth.iso3 === c) {
      const q = Math.min(5, Math.floor(p.adultWealth.rank * 5) + 1);
      inc(schoolByFifth, `${c}:${sex}:${q}:${p.schooling.level}`);
    }
    if (sex === 'female' && reached >= 50 && p.children) {
      inc(kids, `${c}:women`);
      inc(kids, `${c}:children`, p.children.count);
      if (p.children.count === 0) inc(kids, `${c}:none`);
    }
  }
  // The engine's own targets for the countries in the cohort.
  const survivalTarget: Record<string, number> = {};
  const schoolingTarget: Record<string, number[]> = {};
  const fertilityTarget: Record<string, number> = {};
  for (const c of Object.keys(births)) {
    const shard = shards.get(c)!;
    for (const sex of ['female', 'male'] as Sex[]) {
      for (const a of AGES) {
        if (Y + a <= ref)
          survivalTarget[`${c}:${sex}:${a}`] = cohortSurvival(shard, sex, Y, a, central);
      }
      schoolingTarget[`${c}:${sex}`] = cohortSchooling(shard, sex, Y, central);
    }
    fertilityTarget[c] = cohortFertility(shard, Y, central);
  }
  (out.cohorts as Record<number, unknown>)[Y] = {
    births,
    bySex,
    alive,
    survivalTarget,
    u5,
    u5Urban,
    residence,
    migration: mig,
    school,
    schoolByFifth,
    schoolingTarget,
    kids,
    fertilityTarget,
    rankLiving,
    worldLiving,
  };
  console.log(`${Y}: ${N} drawn persons, ${((Date.now() - t0) / 1000).toFixed(0)} s`);
}
mkdirSync(join(dir, 'validation'), { recursive: true });
writeFileSync(join(dir, 'validation', 'sim.json'), JSON.stringify(out));
console.log(`calibrate: ${dir}/validation/sim.json`);
