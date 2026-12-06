/**
 * Story: an ordered list of sentence blocks rendered from a drawn person.
 * Each block is one ICU message; the block list grows as the model gains attributes.
 */

import type { DrawnPerson } from '@marbles/engine';
import type { Translate } from './translator.ts';

export interface StoryBlock {
  id: 'birth' | 'death' | 'alive';
  text: string;
}

export function renderStory(p: DrawnPerson, t: Translate): StoryBlock[] {
  const blocks: StoryBlock[] = [
    {
      id: 'birth',
      text: t('story.birth', {
        sex: p.birth.sex,
        country: p.birth.countryName,
        birthYear: String(p.birthYear),
      }),
    },
  ];
  if (p.life.status === 'dead') {
    blocks.push({
      id: 'death',
      text: t('story.death', { age: p.life.ageAtDeath, deathYear: String(p.life.deathYear) }),
    });
  } else {
    blocks.push({
      id: 'alive',
      text: t('story.alive', { age: p.life.ageToday, referenceYear: String(p.referenceYear) }),
    });
  }
  return blocks;
}
