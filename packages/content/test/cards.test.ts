import { contextFor, drawPerson, type DrawnPerson } from '@marbles/engine';
import { describe, expect, it } from 'vitest';
import { fixtureData, manifest } from '../../engine/test/fixture.ts';
import {
  cardText,
  createTranslator,
  findBannedWords,
  messages,
  renderCards,
  renderStory,
} from '../src/index.ts';

const t = createTranslator('en', messages.en!);
const data = fixtureData();

describe('data cards', () => {
  it('render cleanly and carry every story number across many draws', async () => {
    const seenCards = new Set<string>();
    for (let seed = 0; seed < 1500; seed++) {
      const birthYear = 1950 + (seed % 77);
      const p = await drawPerson(data, { seed, birthYear });
      const stats = await contextFor(data, p);
      const story = renderStory(p, stats, manifest, t);
      const cards = renderCards(p, story, t);
      const text = cards.map(cardText).join('\n');

      // eslint-disable-next-line no-control-regex -- the number-token placeholder
      expect(text).not.toMatch(/[{}#\u0001]|NaN|Infinity|undefined/);
      expect(findBannedWords(text)).toEqual([]);
      for (const c of cards) {
        seenCards.add(c.id);
        expect(c.title).not.toBe('');
        expect(c.rows.length).toBeGreaterThan(0);
        for (const r of c.rows) {
          if (r.kind === 'fact') {
            expect(r.label, c.id).not.toBe('');
            expect(r.value, `${c.id}: ${r.label}`).not.toBe('');
          }
        }
      }

      // Every number in the story appears in exactly one card.
      const storyKeys = story
        .flatMap((b) => b.segments)
        .filter((s) => typeof s !== 'string')
        .map((s) => s.key)
        .sort();
      const cardKeys = cards
        .flatMap((c) => c.rows)
        .flatMap((r) => (r.kind === 'context' ? r.refs.map((ref) => ref.key) : []))
        .sort();
      expect(cardKeys).toEqual(storyKeys);

      // Birth, family and life always; the rest when the story has them.
      const ids = cards.map((c) => c.id);
      expect(ids.slice(0, 2)).toEqual(['birth', 'family']);
      expect(ids.at(-1)).toBe('life');
      expect(ids.includes('schooling')).toBe(p.schooling !== null);
      expect(ids.includes('children')).toBe(p.children !== null);
      expect(ids.includes('moves')).toBe(p.moves.length > 0);
      expect(ids.includes('adult')).toBe(p.adultWealth !== null);
    }
    expect([...seenCards].sort()).toEqual(
      ['adult', 'birth', 'children', 'family', 'life', 'moves', 'schooling'].sort(),
    );
  }, 60_000);

  it('lists the profile in plain words', () => {
    const p: DrawnPerson = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 1962,
      birth: {
        iso3: 'MEX',
        countryName: 'Mexico',
        countryNameIn: 'Mexico',
        sex: 'female',
        wealth: { rank: 0.234, position: 0.234, globalPercentile: 40, basis: 'survey' },
        hand: {
          tier: 'tables',
          urban: false,
          motherLevel: 'somePrimary',
          fatherLevel: 'primary',
          parentsZ: 0,
        },
      },
      life: { status: 'alive', ageToday: 64, expectedAgeAtDeath: 82 },
      moves: [
        {
          year: 1985,
          age: 23,
          kind: 'abroad',
          to: { iso3: 'USA', name: 'United States', nameIn: 'the United States' },
        },
      ],
      residence: { iso3: 'USA', name: 'United States', nameIn: 'the United States' },
      schooling: { level: 'lowerSecondary' },
      children: { count: 3 },
      adultWealth: { rank: 0.31, year: 2026, iso3: 'USA', globalPercentile: 80 },
      endWealth: { year: 2026, globalPercentile: 80 },
      schoolYears: 9.2,
      sources: [],
    };
    const cards = renderCards(p, [], t);
    expect(cards.map((c) => c.id)).toEqual([
      'birth',
      'family',
      'schooling',
      'children',
      'moves',
      'adult',
      'life',
    ]);
    expect(cards.map(cardText).join('\n\n')).toBe(
      [
        'Birth',
        'Year: 1962',
        'Country: Mexico',
        'Sex: Female',
        'Area: Rural area',
        '',
        'The household you were born into',
        'Households in Mexico living on less than yours, at your birth: about 23 out of 100',
        "Your mother's schooling: Some primary school",
        "Your father's schooling: Primary school",
        'Drawn from: Published tables',
        '',
        'Schooling',
        'Highest level completed: Lower secondary school',
        'Years of schooling: About 9',
        '',
        'Children',
        'Children: 3',
        '',
        'Moves between countries',
        '1985: Moved to United States, aged 23',
        'Country you live in: United States',
        '',
        'Your household as an adult',
        'Country you live in: United States',
        'Households in the United States living on less than yours: about 31 out of 100',
        '',
        'Lifespan',
        'Age in 2026: 64',
      ].join('\n'),
    );
  });

  it('records a death abroad and a death before one', () => {
    const base: DrawnPerson = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 1990,
      birth: {
        iso3: 'NGA',
        countryName: 'Nigeria',
        countryNameIn: 'Nigeria',
        sex: 'male',
        wealth: { rank: 0.001, position: 0.001, globalPercentile: 5, basis: 'modeled' },
        hand: { tier: 'none' },
      },
      life: { status: 'dead', deathYear: 1990, ageAtDeath: 0 },
      moves: [],
      residence: { iso3: 'NGA', name: 'Nigeria', nameIn: 'Nigeria' },
      schooling: null,
      children: null,
      adultWealth: null,
      endWealth: { year: 1990, globalPercentile: 5 },
      schoolYears: 0,
      sources: [],
    };
    const text = renderCards(base, [], t).map(cardText).join('\n');
    expect(text).toContain('at your birth: about 1 out of 100');
    expect(text).toContain('Age at death: Under one');
    expect(text).not.toContain('Country of death');
    expect(text).not.toContain('Area');

    const abroad: DrawnPerson = {
      ...base,
      life: { status: 'dead', deathYear: 2020, ageAtDeath: 30 },
      moves: [
        {
          year: 2010,
          age: 20,
          kind: 'abroad',
          to: { iso3: 'GBR', name: 'United Kingdom', nameIn: 'the United Kingdom' },
        },
      ],
      residence: { iso3: 'GBR', name: 'United Kingdom', nameIn: 'the United Kingdom' },
    };
    const t2 = renderCards(abroad, [], t).map(cardText).join('\n');
    expect(t2).toContain('Country you lived in last: United Kingdom');
    expect(t2).toContain('Country of death: United Kingdom');
    expect(t2).toContain('Age at death: 30');
  });
});
