import en from '../messages/en.json' with { type: 'json' };
import type { Messages } from './translator.ts';

export const messages: Record<string, Messages> = { en };
export { createTranslator, type Translate, type Values, type Messages } from './translator.ts';
export {
  renderStory,
  blockText,
  formatFreq,
  type StoryBlock,
  type Segment,
  type NumberRef,
  type BlockId,
} from './story.ts';
export { toFrequency, boundLike, freqValue, type Freq } from './frequency.ts';
export { BANNED_WORDS, findBannedWords } from './lint.ts';
