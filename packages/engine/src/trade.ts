/**
 * The 100-marble trade (requirements §3.5, plan §5.6).
 *
 * For each birth year the pipeline simulates a bank of N drawn persons, the i-th from seed
 * bankSeed(birthYear, i), and keeps only their four axis values. The app shows 100 of them,
 * picked with the user's draw seed, beside the user's drawn person on each axis; a swap picks
 * one of the 100 at random and replays its seed through the engine for the full story. The
 * replay reproduces the bank's values exactly (same seed, same data, deterministic engine).
 */

import { hash32, Stream } from './prng.ts';
import type { DrawnPerson, SchoolLevel, TradeBank } from './types.ts';

export const TRADE_SHOWN = 100;
const BANK_SALT = 0x7a4d_e001;

/** Approximate years of schooling for each level (WIC's levels, typical durations). */
export const LEVEL_YEARS: Record<SchoolLevel, number> = {
  none: 0,
  somePrimary: 3,
  primary: 6,
  lowerSecondary: 9,
  upperSecondary: 12,
  postSecondary: 15,
};
/** Age at which schooling starts, for counting years completed so far. */
export const SCHOOL_START_AGE = 6;

/** Seed of the i-th drawn person in a birth year's bank. */
export function bankSeed(birthYear: number, i: number): number {
  return hash32(BANK_SALT, birthYear, i);
}

export type Reached5 = 'yes' | 'no' | 'notYet';

export interface TradeAxes {
  /** Age at death, or expected age at death, to a tenth of a year. */
  lifespan: number;
  expected: boolean;
  /** Global income percentile today or at death, to a tenth. */
  wealth: number;
  schoolYears: number;
  reached5: Reached5;
}

const tenth = (x: number) => Math.round(x * 10) / 10;

/** A drawn person's four trade axes. */
export function tradeAxes(p: DrawnPerson): TradeAxes {
  const { life } = p;
  const dead = life.status === 'dead';
  return {
    lifespan: tenth(dead ? life.ageAtDeath : life.expectedAgeAtDeath),
    expected: !dead,
    wealth: tenth(p.endWealth.globalPercentile),
    schoolYears: p.schoolYears,
    reached5: dead ? (life.ageAtDeath >= 5 ? 'yes' : 'no') : life.ageToday >= 5 ? 'yes' : 'notYet',
  };
}

const R5: Reached5[] = ['no', 'yes', 'notYet'];

/** Encodes bank records (in order) as a TradeBank. */
export function encodeBank(
  build: string,
  birthYear: number,
  axes: TradeAxes[],
  schema: number,
): TradeBank {
  return {
    schema,
    build,
    birthYear,
    n: axes.length,
    lifespan: axes.map((a) => Math.round(a.lifespan * 10)),
    expected: axes.map((a) => (a.expected ? '1' : '0')).join(''),
    wealth: axes.map((a) => Math.round(a.wealth * 10)),
    schoolYears: axes.map((a) => a.schoolYears),
    reached5: axes.map((a) => String(R5.indexOf(a.reached5))).join(''),
  };
}

/** The i-th record of a bank. */
export function bankRecord(bank: TradeBank, i: number): TradeAxes {
  return {
    lifespan: bank.lifespan[i]! / 10,
    expected: bank.expected[i] === '1',
    wealth: bank.wealth[i]! / 10,
    schoolYears: bank.schoolYears[i]!,
    reached5: R5[Number(bank.reached5[i])]!,
  };
}

/** The 100 bank indices shown with a draw, distinct, chosen with the draw's seed. */
export function tradeSample(seed: number, n: number, k = TRADE_SHOWN): number[] {
  const stream = new Stream(seed, 'trade.sample');
  const chosen = new Set<number>();
  const out: number[] = [];
  while (out.length < Math.min(k, n)) {
    const i = stream.int(n);
    if (!chosen.has(i)) {
      chosen.add(i);
      out.push(i);
    }
  }
  return out;
}

/** Which of the shown records a swap gives (index into the sample). */
export function tradePick(seed: number, k = TRADE_SHOWN): number {
  return new Stream(seed, 'trade.pick').int(k);
}
