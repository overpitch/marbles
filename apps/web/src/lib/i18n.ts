import { createTranslator, messages } from '@marbles/content';

// English only at launch; every string still goes through the translator (requirements §13).
export const t = createTranslator('en', messages.en!);
