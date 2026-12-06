/**
 * Tone lint (requirements §7): the app's own words never judge a life.
 * Applied to every message and to rendered stories in tests.
 */

export const BANNED_WORDS = [
  'lucky',
  'unlucky',
  'luck',
  'luckily',
  'fortunate',
  'unfortunate',
  'unfortunately',
  'fortunately',
  'better off',
  'worse off',
  'worse',
  'privileged',
  'underprivileged',
  'blessed',
  'tragic',
  'tragically',
  'sadly',
  'poor thing',
  'deprived',
  'doomed',
] as const;

const patterns = BANNED_WORDS.map((w) => ({
  word: w,
  re: new RegExp(`\\b${w.replace(/ /g, '\\s+')}\\b`, 'i'),
}));

/** Returns the banned words found in `text`. */
export function findBannedWords(text: string): string[] {
  return patterns.filter(({ re }) => re.test(text)).map(({ word }) => word);
}
