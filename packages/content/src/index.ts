import en from '../messages/en.json' with { type: 'json' };
import type { Messages } from './translator.ts';

export const messages: Record<string, Messages> = { en };
export { createTranslator, type Translate, type Values, type Messages } from './translator.ts';
export { renderStory, type StoryBlock } from './story.ts';
export { BANNED_WORDS, findBannedWords } from './lint.ts';
