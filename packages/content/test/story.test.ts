import { drawPerson } from '@marbles/engine';
import { describe, expect, it } from 'vitest';
import { fixtureData } from '../../engine/test/fixture.ts';
import { createTranslator, findBannedWords, messages, renderStory } from '../src/index.ts';

const en = messages.en!;
const t = createTranslator('en', en);
const data = fixtureData();

describe('messages', () => {
  it('contain no judgment words', () => {
    for (const [key, msg] of Object.entries(en)) {
      expect(findBannedWords(msg), key).toEqual([]);
    }
  });

  it('lint catches what it should', () => {
    expect(findBannedWords('You were LUCKY.')).toEqual(['lucky']);
    expect(findBannedWords('You were better  off')).toEqual(['better off']);
    expect(findBannedWords('a plucky child')).toEqual([]);
  });
});

describe('story harness (fixture data)', () => {
  it('renders every block variant cleanly across many draws', async () => {
    const seen = new Set<string>();
    for (let seed = 0; seed < 20_000; seed++) {
      const birthYear = 1950 + (seed % 77);
      const p = await drawPerson(data, { seed, birthYear });
      const story = renderStory(p, t);
      const text = story.map((b) => b.text).join(' ');

      // No unresolved placeholders or ICU syntax leaking through.
      expect(text).not.toMatch(/[{}#]/);
      expect(findBannedWords(text)).toEqual([]);
      // Coherence: exactly one of death / alive.
      const ids = story.map((b) => b.id);
      expect(ids[0]).toBe('birth');
      expect(ids.includes('death') !== ids.includes('alive')).toBe(true);

      // Coverage of variants (sex × life branch × age plural branch).
      const age = p.life.status === 'dead' ? p.life.ageAtDeath : p.life.ageToday;
      seen.add(`${p.birth.sex}:${p.life.status}:${age === 0 ? '0' : age === 1 ? '1' : 'n'}`);
    }
    expect([...seen].sort()).toEqual(
      ['female', 'male'].flatMap((s) =>
        ['alive', 'dead'].flatMap((l) => ['0', '1', 'n'].map((a) => `${s}:${l}:${a}`)),
      ),
    );
  });

  it('reads naturally', () => {
    const story = renderStory(
      {
        seed: 1,
        replicate: 0,
        build: 'x',
        referenceYear: 2026,
        birthYear: 1962,
        birth: { iso3: 'PAK', countryName: 'Pakistan', sex: 'female' },
        life: { status: 'dead', deathYear: 1962, ageAtDeath: 0 },
        sources: [],
      },
      t,
    );
    expect(story.map((b) => b.text)).toEqual([
      'You were born a girl in Pakistan, in 1962.',
      'You died in 1962, before your first birthday.',
    ]);
  });
});
