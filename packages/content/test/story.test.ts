import { contextFor, drawPerson, type DrawnPerson } from '@marbles/engine';
import { readFileSync, readdirSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { fixtureData, manifest } from '../../engine/test/fixture.ts';
import {
  blockText,
  createTranslator,
  findBannedWords,
  messages,
  renderBirthplace,
  renderStory,
} from '../src/index.ts';

const en = messages.en!;
const t = createTranslator('en', en);
const data = fixtureData();

describe('messages', () => {
  it('contain no judgment words', () => {
    for (const [key, msg] of Object.entries(en)) {
      expect(findBannedWords(msg), key).toEqual([]);
    }
  });

  it('methodology pages contain no judgment words', () => {
    const dir = new URL('../../../docs/methodology/en/', import.meta.url);
    const files = readdirSync(dir).filter((f) => f.endsWith('.md'));
    expect(files.length).toBeGreaterThan(0);
    for (const f of files) {
      expect(findBannedWords(readFileSync(new URL(f, dir), 'utf8')), f).toEqual([]);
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
    for (let seed = 0; seed < 3000; seed++) {
      const birthYear = 1950 + (seed % 77);
      const p = await drawPerson(data, { seed, birthYear });
      const stats = await contextFor(data, p);
      const story = renderStory(p, stats, manifest, t);
      const text = story.map(blockText).join(' ');

      // No unresolved placeholders, ICU syntax or number tokens leaking through.
      // eslint-disable-next-line no-control-regex -- the number-token placeholder
      expect(text).not.toMatch(/[{}#\u0001]/);
      expect(findBannedWords(text)).toEqual([]);
      for (const b of story) {
        for (const s of b.segments) {
          if (typeof s === 'string') continue;
          const all = [s.display, s.range, ...s.details].join(' ');
          // eslint-disable-next-line no-control-regex -- the number-token placeholder
          expect(all).not.toMatch(/[{}#\u0001]|NaN|Infinity|undefined/);
          expect(findBannedWords(all)).toEqual([]);
        }
      }
      // Coherence: birth first, exactly one of death / alive.
      const ids = story.map((b) => b.id);
      expect(ids.slice(0, 2)).toEqual(['birth', 'birthContext']);
      expect(ids.includes('death') !== ids.includes('alive')).toBe(true);
      // A family from the tables: the area and the parents, each followed by how common it was.
      const tables = p.birth.hand.tier === 'tables';
      expect(ids.includes('urbanContext')).toBe(tables);
      expect(ids.includes('parentsContext')).toBe(tables);
      if (tables) {
        const i = ids.indexOf('place');
        expect(ids.slice(i, i + 4)).toEqual(['place', 'urbanContext', 'parents', 'parentsContext']);
        const refs = story.find((b) => b.id === 'parentsContext')!.segments;
        expect(refs.filter((r) => typeof r !== 'string').map((r) => r.key)).toEqual([
          'mother',
          'father',
        ]);
      }
      if (p.life.status === 'dead' || p.life.ageToday > 0) expect(ids).toContain('lifeContext');
      expect(ids.includes('lifespan')).toBe(p.life.status === 'alive');
      const reached = p.life.status === 'dead' ? p.life.ageAtDeath : p.life.ageToday;
      expect(ids.includes('schooling')).toBe(reached >= 25);
      expect(ids.includes('schoolingContext')).toBe(reached >= 25);
      if (p.schooling) seen.add(`school:${p.schooling.level}`);
      expect(ids.includes('adultWealth')).toBe(reached >= 25);
      expect(ids.includes('adultWealthContext')).toBe(reached >= 25);
      // Children: shown from 25 or after a first child, with the cohort's average.
      expect(ids.includes('children')).toBe(p.children !== null);
      expect(ids.includes('childrenContext')).toBe(p.children !== null);
      expect(p.children !== null).toBe(reached >= 25 || (p.children?.count ?? 0) > 0);
      if (p.children) {
        const n = p.children.count;
        const tense = p.life.status === 'dead' ? 'past' : reached < 50 ? 'sofar' : 'now';
        seen.add(`kids:${tense}:${n === 0 ? '0' : n === 1 ? '1' : 'n'}`);
      }

      const age = p.life.status === 'dead' ? p.life.ageAtDeath : p.life.ageToday;
      seen.add(`${p.birth.sex}:${p.life.status}:${age === 0 ? '0' : age === 1 ? '1' : 'n'}`);
    }
    expect([...seen].filter((k) => k.startsWith('kids:')).sort()).toEqual(
      ['now', 'past', 'sofar'].flatMap((te) => ['0', '1', 'n'].map((c) => `kids:${te}:${c}`)),
    );
    expect(
      [...seen].filter((k) => !k.startsWith('school:') && !k.startsWith('kids:')).sort(),
    ).toEqual(
      ['female', 'male'].flatMap((s) =>
        ['alive', 'dead'].flatMap((l) => ['0', '1', 'n'].map((a) => `${s}:${l}:${a}`)),
      ),
    );
    // Every level of schooling turns up across the fixture's four countries.
    expect([...seen].filter((k) => k.startsWith('school:')).length).toBe(6);
  }, 60_000);

  it('reads naturally', async () => {
    const p: DrawnPerson = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 1962,
      birth: {
        iso3: 'NGA',
        countryName: 'Nigeria',
        countryNameIn: 'Nigeria',
        sex: 'female',
        wealth: { rank: 0.5, position: 0.5, globalPercentile: 50, basis: 'survey' },
        hand: { tier: 'none' },
      },
      life: { status: 'dead', deathYear: 2002, ageAtDeath: 40 },
      moves: [],
      residence: { iso3: 'NGA', name: 'Nigeria', nameIn: 'Nigeria' },
      schooling: null,
      children: null,
      adultWealth: null,
      endWealth: { year: 2026, globalPercentile: 50 },
      schoolYears: 0,
      sources: [],
    };
    const story = renderStory(p, await contextFor(data, p), manifest, t);
    const text = story.map(blockText);
    expect(text[0]).toBe('You were born a girl in Nigeria, in 1962.');
    // Shown while the rest loads: the same sentence without the sex.
    expect(blockText(renderBirthplace({ nameIn: 'Nigeria', birthYear: 1962 }, t))).toBe(
      'You were born in Nigeria, in 1962.',
    );
    expect(text[1]).toMatch(
      /^In 1962, about (1 in \d+|\d+ out of 100) babies born in the world were born in Nigeria\.$/,
    );
    expect(text[2]).toMatch(
      /^In 1962, about \d+ out of 100 people in the world lived on less than the household you were born into\.$/,
    );
    const wealth = story[2]!.segments.find((s) => typeof s !== 'string');
    expect(wealth && typeof wealth !== 'string' && wealth.details.join(' ')).toContain(
      'Figures before 1981 are carried back',
    );
    expect(text[3]).toBe('You died in 2002, when you were 40 years old.');
    expect(text[4]).toMatch(
      /^Of the girls born in Nigeria in 1962, about \d+ out of 100 died before their 41st birthday\.$/,
    );
    const num = story[4]!.segments.find((s) => typeof s !== 'string');
    expect(num && typeof num !== 'string' && num.range).toMatch(
      /^Range: \d+ out of 100 to \d+ out of 100\.$/,
    );
    expect(num && typeof num !== 'string' && num.details.join(' ')).toContain(
      'Data for 1962–2002.',
    );
  });

  it('uses ordinals and articles correctly', () => {
    const p: DrawnPerson = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 1990,
      birth: {
        iso3: 'USA',
        countryName: 'United States',
        countryNameIn: 'the United States',
        sex: 'male',
        wealth: { rank: 0.5, position: 0.5, globalPercentile: 50, basis: 'survey' },
        hand: { tier: 'none' },
      },
      life: { status: 'dead', deathYear: 1990, ageAtDeath: 0 },
      moves: [],
      residence: { iso3: 'USA', name: 'United States', nameIn: 'the United States' },
      schooling: null,
      children: null,
      adultWealth: null,
      endWealth: { year: 2026, globalPercentile: 50 },
      schoolYears: 0,
      sources: [],
    };
    expect(blockText(renderStory(p, [], manifest, t)[0]!)).toBe(
      'You were born a boy in the United States, in 1990.',
    );
    for (const [birthday, word] of [
      [1, 'first'],
      [2, '2nd'],
      [3, '3rd'],
      [11, '11th'],
      [22, '22nd'],
    ] as const) {
      const s = t('context.diedBefore', {
        sex: 'female',
        country: 'X',
        birthYear: '1990',
        birthday,
        freq: 'F',
      });
      expect(s).toContain(`before their ${word} birthday`);
    }
  });

  it('tells the place and the parents when a survey hand applies', () => {
    const p: DrawnPerson = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 2010,
      birth: {
        iso3: 'VNM',
        countryName: 'Viet Nam',
        countryNameIn: 'Viet Nam',
        sex: 'female',
        wealth: { rank: 0.15, position: 0.15, globalPercentile: 30, basis: 'survey' },
        hand: {
          tier: 'survey',
          survey: 'VNM2020MICS6',
          surveyYear: 2020,
          place: { name: 'Red River Delta', nameIn: 'the Red River Delta', admin1: null },
          urban: false,
          wealthDecile: 2,
          motherEdu: 'secondary',
          fatherEdu: 'none',
        },
      },
      life: { status: 'alive', ageToday: 16, expectedAgeAtDeath: 74 },
      moves: [],
      residence: { iso3: 'VNM', name: 'Viet Nam', nameIn: 'Viet Nam' },
      schooling: null,
      children: null,
      adultWealth: null,
      endWealth: { year: 2026, globalPercentile: 50 },
      schoolYears: 0,
      sources: [],
    };
    const text = renderStory(p, [], manifest, t).map(blockText);
    expect(text.slice(0, 3)).toEqual([
      'You were born a girl in Viet Nam, in 2010.',
      'You were born in a rural area of the Red River Delta.',
      'Your mother had been to secondary school, and your father had never been to school.',
    ]);
    const urban = {
      ...p,
      birth: { ...p.birth, hand: { ...p.birth.hand, urban: true, motherEdu: 'higher' as const } },
    };
    expect(renderStory(urban, [], manifest, t).map(blockText).slice(1, 3)).toEqual([
      'You were born in a town or city in the Red River Delta.',
      'Your mother had studied beyond secondary school, and your father had never been to school.',
    ]);
  });

  it('tells the area and the parents when the family comes from published tables', async () => {
    const p: DrawnPerson = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 1975,
      birth: {
        iso3: 'NGA',
        countryName: 'Nigeria',
        countryNameIn: 'Nigeria',
        sex: 'male',
        wealth: { rank: 0.3, position: 0.3, globalPercentile: 10, basis: 'survey' },
        hand: {
          tier: 'tables',
          urban: false,
          motherLevel: 'none',
          fatherLevel: 'somePrimary',
          parentsZ: -0.5,
        },
      },
      life: { status: 'alive', ageToday: 51, expectedAgeAtDeath: 70 },
      moves: [],
      residence: { iso3: 'NGA', name: 'Nigeria', nameIn: 'Nigeria' },
      schooling: null,
      children: null,
      adultWealth: null,
      endWealth: { year: 2026, globalPercentile: 10 },
      schoolYears: 0,
      sources: [],
    };
    expect(renderStory(p, [], manifest, t).map(blockText).slice(1, 3)).toEqual([
      'Your family lived in a rural area.',
      'Your mother had never been to school, and your father had been to primary school but had not finished it.',
    ]);
    const town = {
      ...p,
      birth: {
        ...p.birth,
        hand: {
          ...p.birth.hand,
          urban: true,
          motherLevel: 'postSecondary' as const,
          fatherLevel: 'upperSecondary' as const,
        },
      },
    };
    expect(renderStory(town, [], manifest, t).map(blockText).slice(1, 3)).toEqual([
      'Your family lived in a town or city.',
      'Your mother had studied at a college or university after secondary school, and your father had finished secondary school.',
    ]);
    // With the context numbers: how common the area and each parent's schooling were.
    const stats = await contextFor(data, p);
    const text = renderStory(p, stats, manifest, t).map(blockText);
    expect(text[3]).toMatch(/^In 1975, about .+ people in Nigeria lived in rural areas\.$/);
    expect(text[5]).toMatch(
      /^Of the babies born in Nigeria in 1975, about .+ had a mother who had never been to school, and about .+ a father who had gone as far in school as yours or further\.$/,
    );
  });

  it('joins the parents when they reached the same level', () => {
    const p = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 1975,
      birth: {
        iso3: 'NGA',
        countryName: 'Nigeria',
        countryNameIn: 'Nigeria',
        sex: 'female',
        wealth: { rank: 0.3, position: 0.3, globalPercentile: 10, basis: 'survey' },
        hand: {
          tier: 'tables',
          urban: true,
          motherLevel: 'none',
          fatherLevel: 'none',
          parentsZ: -1,
        },
      },
      life: { status: 'alive', ageToday: 51, expectedAgeAtDeath: 70 },
      moves: [],
      residence: { iso3: 'NGA', name: 'Nigeria', nameIn: 'Nigeria' },
      schooling: null,
      children: null,
      adultWealth: null,
      endWealth: { year: 2026, globalPercentile: 10 },
      schoolYears: 0,
      sources: [],
    } satisfies DrawnPerson;
    expect(renderStory(p, [], manifest, t).map(blockText)[2]).toBe(
      'Your mother and your father had both never been to school.',
    );
  });

  it('tells moves, and where the drawn person lives or died', () => {
    const usa = { iso3: 'USA', name: 'United States', nameIn: 'the United States' };
    const ind = { iso3: 'IND', name: 'India', nameIn: 'India' };
    const p: DrawnPerson = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 1980,
      birth: {
        iso3: 'IND',
        countryName: 'India',
        countryNameIn: 'India',
        sex: 'male',
        wealth: { rank: 0.9, position: 0.9, globalPercentile: 70, basis: 'survey' },
        hand: { tier: 'none' },
      },
      life: { status: 'alive', ageToday: 46, expectedAgeAtDeath: 82 },
      moves: [{ year: 2004, age: 24, kind: 'abroad', to: usa }],
      residence: usa,
      schooling: null,
      children: null,
      adultWealth: null,
      endWealth: { year: 2026, globalPercentile: 50 },
      schoolYears: 0,
      sources: [],
    };
    const text = renderStory(p, [], manifest, t).map(blockText);
    expect(text).toContain('In 2004, aged 24, you moved to the United States.');
    expect(text).toContain(
      'In 2026, you are alive and 46 years old. You live in the United States.',
    );

    const back: DrawnPerson = {
      ...p,
      life: { status: 'dead', deathYear: 2020, ageAtDeath: 40 },
      moves: [...p.moves, { year: 2015, age: 35, kind: 'home', to: ind }],
      residence: ind,
    };
    const text2 = renderStory(back, [], manifest, t).map(blockText);
    expect(text2).toContain(
      'In 2004, aged 24, you moved to the United States. In 2015, aged 35, you moved back to India.',
    );
    expect(text2).toContain('You died in 2020, when you were 40 years old.');

    const diedAbroad: DrawnPerson = {
      ...p,
      life: { status: 'dead', deathYear: 2020, ageAtDeath: 40 },
    };
    expect(renderStory(diedAbroad, [], manifest, t).map(blockText)).toContain(
      'You died in the United States in 2020, when you were 40 years old.',
    );
  });

  it('tells the schooling and how common it was', async () => {
    const base: DrawnPerson = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 1960,
      birth: {
        iso3: 'IND',
        countryName: 'India',
        countryNameIn: 'India',
        sex: 'female',
        wealth: { rank: 0.3, position: 0.3, globalPercentile: 20, basis: 'survey' },
        hand: { tier: 'none' },
      },
      life: { status: 'dead', deathYear: 2010, ageAtDeath: 50 },
      moves: [],
      residence: { iso3: 'IND', name: 'India', nameIn: 'India' },
      schooling: { level: 'none' },
      children: null,
      adultWealth: null,
      endWealth: { year: 2026, globalPercentile: 50 },
      schoolYears: 0,
      sources: [],
    };
    const text = renderStory(base, await contextFor(data, base), manifest, t).map(blockText);
    expect(text).toContain('You never went to school.');
    expect(text.find((s) => s.includes('never went to school') && s.startsWith('Of'))).toMatch(
      /^Of the girls born in India in 1960, about \d+ out of 100 never went to school\.$/,
    );
    const more = { ...base, schooling: { level: 'upperSecondary' as const } };
    const story = renderStory(more, await contextFor(data, more), manifest, t);
    const texts = story.map(blockText);
    expect(texts).toContain('You finished secondary school.');
    expect(texts.find((s) => s.includes('as far in school'))).toMatch(
      /^Of the girls born in India in 1960, about (1 in \d+|\d+ out of 100) went as far in school as you or further\.$/,
    );
    const ctx = story.find((b) => b.id === 'schoolingContext')!;
    const num = ctx.segments.find((s) => typeof s !== 'string');
    expect(num && typeof num !== 'string' && num.details.join(' ')).toContain(
      'aged 30 to 34 living in India in 1992, as reconstructed by the Wittgenstein Centre',
    );
    // The share is the cohort's alone: no persistence source, and an assumed range.
    const details = num && typeof num !== 'string' ? num.details.join(' ') : '';
    expect(details).not.toContain('Intergenerational');
    // Read in 1992: the reconstruction, not the projections.
    expect(details).toContain('WIC2023 back-projection');
    expect(details).not.toContain('Projections - 2023');
    const young = {
      ...more,
      birthYear: 1995,
      life: { ...base.life, deathYear: 2025, ageAtDeath: 30 },
    };
    const youngDetails = renderStory(young, await contextFor(data, young), manifest, t)
      .find((b) => b.id === 'schoolingContext')!
      .segments.flatMap((sg) => (typeof sg === 'string' ? [] : sg.details))
      .join(' ');
    // Read in 2027: the projections only.
    expect(youngDetails).toContain('Projections - 2023');
    expect(youngDetails).not.toContain('back-projection');
    expect(details).toContain(t('num.assumed'));
  });

  it('tells the number of children with the cohort average', async () => {
    const base: DrawnPerson = {
      seed: 1,
      replicate: 0,
      build: 'x',
      referenceYear: 2026,
      birthYear: 1960,
      birth: {
        iso3: 'NGA',
        countryName: 'Nigeria',
        countryNameIn: 'Nigeria',
        sex: 'female',
        wealth: { rank: 0.3, position: 0.3, globalPercentile: 20, basis: 'survey' },
        hand: { tier: 'none' },
      },
      life: { status: 'dead', deathYear: 2015, ageAtDeath: 55 },
      moves: [],
      residence: { iso3: 'NGA', name: 'Nigeria', nameIn: 'Nigeria' },
      schooling: { level: 'primary' },
      children: { count: 6 },
      adultWealth: null,
      endWealth: { year: 2026, globalPercentile: 50 },
      schoolYears: 0,
      sources: [],
    };
    const story = renderStory(base, await contextFor(data, base), manifest, t);
    const texts = story.map(blockText);
    expect(texts).toContain('You had 6 children.');
    expect(texts.find((s) => s.startsWith('On average'))).toMatch(
      /^On average, the women born in Nigeria in 1960 had about \d\.\d children\.$/,
    );
    const details = (b: ReturnType<typeof renderStory>) =>
      b
        .find((x) => x.id === 'childrenContext')!
        .segments.flatMap((sg) => (typeof sg === 'string' ? [] : [sg.range, ...sg.details]))
        .join(' ');
    const d = details(story);
    expect(d).toContain('World Population Prospects 2024: Fertility by 5-year age group');
    expect(d).toMatch(/Range: \d\.\d to \d\.\d\./);
    expect(d).not.toContain('same averages stand for men');
    expect(d).not.toContain('STATcompiler');

    // A young man, alive: "so far", projected cohort, and the note on men.
    const young: DrawnPerson = {
      ...base,
      birthYear: 1998,
      birth: { ...base.birth, sex: 'male' },
      life: { status: 'alive', ageToday: 28, expectedAgeAtDeath: 70 },
      children: { count: 1 },
    };
    const ys = renderStory(young, await contextFor(data, young), manifest, t);
    const yt = ys.map(blockText);
    expect(yt).toContain('So far, you have had one child.');
    expect(yt.find((s) => s.startsWith('On average'))).toContain('are expected to have');
    expect(details(ys)).toContain('same averages stand for men');
    expect(details(ys)).toContain('projections');

    const none = { ...young, children: { count: 0 } };
    expect(renderStory(none, await contextFor(data, none), manifest, t).map(blockText)).toContain(
      'You have no children so far.',
    );
  });
});
