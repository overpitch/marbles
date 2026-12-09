import en from '../messages/en.json' with { type: 'json' };
import type { Messages } from './translator.ts';

export const messages: Record<string, Messages> = { en };
export { createTranslator, type Translate, type Values, type Messages } from './translator.ts';
export {
  renderStory,
  renderBirthplace,
  blockText,
  formatFreq,
  type StoryBlock,
  type Segment,
  type NumberRef,
  type BlockId,
} from './story.ts';
export {
  renderCards,
  cardText,
  type DataCard,
  type CardRow,
  type CardFact,
  type CardContext,
  type CardId,
} from './cards.ts';
export { toFrequency, boundLike, freqValue, type Freq } from './frequency.ts';
export { BANNED_WORDS, findBannedWords } from './lint.ts';
