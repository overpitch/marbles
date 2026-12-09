/**
 * Story: an ordered list of sentence blocks rendered from a drawn person and its context numbers.
 *
 * Blocks are made of segments: plain text, or a number reference the app renders as a tappable
 * number with its range and source (requirements §9).
 */

import type { ContextStat, DrawnPerson, Manifest } from '@marbles/engine';
import { boundLike, toFrequency, type Freq } from './frequency.ts';
import type { Translate } from './translator.ts';

export interface NumberRef {
  key: string;
  /** Hedged display, e.g. "about 1 in 7". */
  display: string;
  /** Range sentence, e.g. "Range: 1 in 9 to 1 in 6." (empty when there is no range). */
  range: string;
  /** Further popover lines: basis, source, data years, uncertainty note. */
  details: string[];
  stat: ContextStat;
}

export type Segment = string | NumberRef;

export type BlockId =
  | 'birth'
  | 'place'
  | 'urbanContext'
  | 'parents'
  | 'parentsContext'
  | 'birthContext'
  | 'wealthContext'
  | 'schooling'
  | 'schoolingContext'
  | 'children'
  | 'childrenContext'
  | 'adultWealth'
  | 'adultWealthContext'
  | 'death'
  | 'alive'
  | 'lifeContext'
  | 'lifespan'
  | 'moves'
  | 'migrationContext';

export interface StoryBlock {
  id: BlockId;
  segments: Segment[];
}

const TOKEN = '\u0001';
/** Before this age, a living person's children are counted "so far". */
export const CHILDBEARING_END = 50;

export function formatFreq(f: Freq, t: Translate, bound = false): string {
  switch (f.kind) {
    case 'none':
    case 'all':
    case 'nearlyAll':
      return t(`freq.${f.kind}`);
    case 'oneIn':
      return t(bound ? 'freq.bound.oneIn' : 'freq.oneIn', { n: f.n });
    case 'outOf':
      return t(bound ? 'freq.bound.outOf' : 'freq.outOf', { k: f.k, of: f.of });
  }
}

/** The number's hedged display and its range sentence ('' when there is no range). */
function displayAndRange(stat: ContextStat, t: Translate): [string, string] {
  const { p, lo, hi } = stat.estimate;
  if (stat.kind === 'children') {
    const [a, l, h] = [p, lo, hi].map((x) => Math.round(x * 10) / 10) as [number, number, number];
    return [t('num.children', { n: a }), l === h ? '' : t('num.childrenRange', { lo: l, hi: h })];
  }
  if (stat.kind === 'expectedAge') {
    const [a, l, h] = [p, lo, hi].map(Math.round) as [number, number, number];
    return [t('num.age', { age: a }), l === h ? '' : t('num.ageRange', { lo: l, hi: h })];
  }
  const point = toFrequency(p, lo, hi);
  const loF = formatFreq(boundLike(point, lo), t, true);
  const hiF = formatFreq(boundLike(point, hi), t, true);
  return [
    formatFreq(point, t),
    lo === hi || loF === hiF ? '' : t('num.range', { lo: loF, hi: hiF }),
  ];
}

function numberRef(key: string, stat: ContextStat, manifest: Manifest, t: Translate): NumberRef {
  const [display, range] = displayAndRange(stat, t);

  const details: string[] = [];
  const birthYear = String(stat.birthYear);
  const country = stat.place.nameIn;
  switch (stat.kind) {
    case 'birthShare':
      details.push(t('num.basedOn.birthShare', { birthYear }));
      break;
    case 'livedOnLess':
      details.push(
        t('num.basedOn.livedOnLess', {
          birthYear,
          country,
          tier: stat.rankFrom.tier,
          surveyYear: stat.rankFrom.tier === 'survey' ? String(stat.rankFrom.surveyYear) : '',
        }),
      );
      details.push(t('num.wealthBasis', { basis: stat.basis, country }));
      break;
    case 'expectedAge':
      details.push(
        t('num.basedOn.expectedAge', {
          sex: stat.sex,
          country: stat.residence.nameIn,
          birthCountry: country,
          fifth: stat.fifth,
        }),
      );
      break;
    case 'livedAbroad':
      details.push(t('num.basedOn.livedAbroad', { country }));
      break;
    case 'urban':
      details.push(t('num.basedOn.urban', { country, birthYear }));
      if (stat.basis === 'region') details.push(t('num.familyRegion', { country }));
      break;
    case 'parentSchooling':
      details.push(t('num.basedOn.parentSchooling', { parent: stat.parent, country, birthYear }));
      if (stat.basis === 'region') details.push(t('num.familyRegion', { country }));
      break;
    case 'schooling':
      details.push(
        t('num.basedOn.schooling', {
          sex: stat.sex,
          country,
          year: String(stat.dataYears[0]),
          projected: stat.projected ? 'yes' : 'no',
          readAtBase: stat.readAtBase ? 'yes' : 'no',
          birthYear,
        }),
      );
      if (stat.basis === 'region' || stat.readAtBase) {
        details.push(t('num.schoolingBasis', { basis: stat.basis, country }));
      }
      break;
    case 'adultLivedOnLess':
      details.push(
        t('num.basedOn.adultLivedOnLess', {
          year: String(stat.year),
          country: stat.residence.nameIn,
        }),
      );
      if (stat.persistence !== 'country') {
        details.push(t('num.adultPersistence', { basis: stat.persistence, country }));
      }
      details.push(t('num.wealthBasis', { basis: stat.basis, country: stat.residence.nameIn }));
      break;
    case 'children':
      details.push(
        t('num.basedOn.children', { country, birthYear, projected: stat.projected ? 'yes' : 'no' }),
      );
      if (stat.sex === 'male') details.push(t('num.childrenMen'));
      break;
    default:
      details.push(t('num.basedOn.byCountrySex', { sex: stat.sex, country, birthYear }));
  }
  const [from, to] = stat.dataYears;
  details.push(
    t('num.dataYears', { same: from === to ? 'yes' : 'no', from: String(from), to: String(to) }),
  );
  const sources = manifest.sources.filter((s) => stat.sources.includes(s.id));
  for (const s of sources) {
    details.push(t('num.source', { title: s.title, publisher: s.publisher }));
  }
  const projectedFrom = Math.min(...sources.map((s) => s.projectedFrom ?? Infinity));
  if (to >= projectedFrom)
    details.push(t('num.projected', { projectedFrom: String(projectedFrom) }));
  if (range) {
    details.push(
      t('num.rangeNote', { interval: stat.interval, replicates: stat.replicates }),
      t(`num.${stat.uncertainty.kind}`),
    );
  } else {
    details.push(t('num.pointOnly'));
  }

  return { key, display, range, details, stat };
}

/** Formats a message whose {freq} placeholder becomes a number segment. */
function withNumber(
  t: Translate,
  messageKey: string,
  values: Record<string, string | number>,
  ref: NumberRef,
): Segment[] {
  return withNumbers(t, messageKey, values, { freq: ref });
}

/** Formats a message whose placeholders named in `refs` become number segments. */
function withNumbers(
  t: Translate,
  messageKey: string,
  values: Record<string, string | number>,
  refs: Record<string, NumberRef>,
): Segment[] {
  const names = Object.keys(refs);
  const tokens = Object.fromEntries(names.map((n, i) => [n, `${TOKEN}${i}${TOKEN}`]));
  const parts = t(messageKey, { ...values, ...tokens }).split(TOKEN);
  // parts alternate text, token index, text, ...
  const out: Segment[] = [];
  parts.forEach((part, i) => {
    if (i % 2 === 0) {
      if (part !== '') out.push(part);
    } else {
      out.push(refs[names[Number(part)]!]!);
    }
  });
  return out;
}

/**
 * The story's first sentence from the birthplace alone (drawBirthplace), shown while the rest
 * of the draw loads: the country and year, without the sex, which needs the country's shard.
 */
export function renderBirthplace(
  place: { nameIn: string; birthYear: number },
  t: Translate,
): StoryBlock {
  return {
    id: 'birth',
    segments: [
      t('story.birth', {
        sex: 'unknown',
        country: place.nameIn,
        birthYear: String(place.birthYear),
      }),
    ],
  };
}

export function renderStory(
  p: DrawnPerson,
  stats: ContextStat[],
  manifest: Manifest,
  t: Translate,
): StoryBlock[] {
  const blocks: StoryBlock[] = [
    {
      id: 'birth',
      segments: [
        t('story.birth', {
          sex: p.birth.sex,
          country: p.birth.countryNameIn,
          birthYear: String(p.birthYear),
        }),
      ],
    },
  ];

  const share = stats.find((s) => s.kind === 'birthShare');
  if (share) {
    blocks.push({
      id: 'birthContext',
      segments: withNumber(
        t,
        'context.birthShare',
        { birthYear: String(share.birthYear), country: share.place.nameIn },
        numberRef('birthShare', share, manifest, t),
      ),
    });
  }

  // The family the drawn person was born into, after the birth's place among the year's births.
  const { hand } = p.birth;
  if (hand.tier === 'survey') {
    blocks.push(
      {
        id: 'place',
        segments: [
          t('story.place', { urban: hand.urban ? 'yes' : 'no', place: hand.place.nameIn }),
        ],
      },
      {
        id: 'parents',
        segments: [
          t('story.parents', {
            mother: hand.motherEdu,
            father: hand.fatherEdu,
            same: hand.motherEdu === hand.fatherEdu ? 'yes' : 'no',
          }),
        ],
      },
    );
  } else if (hand.tier === 'tables') {
    blocks.push({
      id: 'place',
      segments: [t('story.area', { urban: hand.urban ? 'yes' : 'no' })],
    });
    const area = stats.find((s) => s.kind === 'urban');
    if (area) {
      blocks.push({
        id: 'urbanContext',
        segments: withNumber(
          t,
          'context.urban',
          {
            birthYear: String(area.birthYear),
            country: area.place.nameIn,
            urban: area.urban ? 'yes' : 'no',
          },
          numberRef('urban', area, manifest, t),
        ),
      });
    }
    blocks.push({
      id: 'parents',
      segments: [
        t('story.parentsCompleted', {
          mother: hand.motherLevel,
          father: hand.fatherLevel,
          same: hand.motherLevel === hand.fatherLevel ? 'yes' : 'no',
        }),
      ],
    });
    const mother = stats.find((s) => s.kind === 'parentSchooling' && s.parent === 'mother');
    const father = stats.find((s) => s.kind === 'parentSchooling' && s.parent === 'father');
    if (mother && father) {
      blocks.push({
        id: 'parentsContext',
        segments: withNumbers(
          t,
          'context.parents',
          {
            country: mother.place.nameIn,
            birthYear: String(mother.birthYear),
            mother: hand.motherLevel === 'none' ? 'none' : 'other',
            father: hand.fatherLevel === 'none' ? 'none' : 'other',
          },
          {
            freqMother: numberRef('mother', mother, manifest, t),
            freqFather: numberRef('father', father, manifest, t),
          },
        ),
      });
    }
  }

  const wealth = stats.find((s) => s.kind === 'livedOnLess');
  if (wealth) {
    blocks.push({
      id: 'wealthContext',
      segments: withNumber(
        t,
        'context.livedOnLess',
        { birthYear: String(wealth.birthYear) },
        numberRef('livedOnLess', wealth, manifest, t),
      ),
    });
  }

  if (p.schooling) {
    blocks.push({
      id: 'schooling',
      segments: [t('story.schooling', { level: p.schooling.level })],
    });
  }
  const school = stats.find((s) => s.kind === 'schooling');
  if (school) {
    blocks.push({
      id: 'schoolingContext',
      segments: withNumber(
        t,
        'context.schooling',
        {
          sex: school.sex,
          country: school.place.nameIn,
          birthYear: String(school.birthYear),
          level: school.level === 'none' ? 'none' : 'other',
        },
        numberRef('schooling', school, manifest, t),
      ),
    });
  }

  if (p.moves.length > 0) {
    blocks.push({
      id: 'moves',
      segments: p.moves.map(
        (m, i) =>
          (i > 0 ? ' ' : '') +
          t('story.move', { kind: m.kind, year: String(m.year), age: m.age, country: m.to.nameIn }),
      ),
    });
  }
  const abroadStat = stats.find((s) => s.kind === 'livedAbroad');
  if (abroadStat) {
    blocks.push({
      id: 'migrationContext',
      segments: withNumber(
        t,
        'context.livedAbroad',
        {
          sex: abroadStat.sex,
          country: abroadStat.place.nameIn,
          birthYear: String(abroadStat.birthYear),
          year: String(abroadStat.year),
          tense: abroadStat.year === p.referenceYear ? 'now' : 'past',
        },
        numberRef('livedAbroad', abroadStat, manifest, t),
      ),
    });
  }

  if (p.children) {
    const { life } = p;
    const tense =
      life.status === 'dead' ? 'past' : life.ageToday < CHILDBEARING_END ? 'sofar' : 'now';
    blocks.push({
      id: 'children',
      segments: [t('story.children', { count: p.children.count, tense })],
    });
  }
  const kids = stats.find((s) => s.kind === 'children');
  if (kids) {
    blocks.push({
      id: 'childrenContext',
      segments: withNumber(
        t,
        'context.children',
        {
          country: kids.place.nameIn,
          birthYear: String(kids.birthYear),
          projected: kids.projected ? 'yes' : 'no',
        },
        numberRef('children', kids, manifest, t),
      ),
    });
  }

  if (p.adultWealth) {
    const k = Math.min(99, Math.max(1, Math.round(p.adultWealth.rank * 100)));
    blocks.push({
      id: 'adultWealth',
      segments: [
        t('story.adultRank', {
          dead: p.life.status === 'dead' ? 'yes' : 'no',
          country: p.residence.nameIn,
          freq: t('freq.outOf', { k, of: 100 }),
        }),
      ],
    });
  }
  const adult = stats.find((s) => s.kind === 'adultLivedOnLess');
  if (adult) {
    blocks.push({
      id: 'adultWealthContext',
      segments: withNumber(
        t,
        'context.adultLivedOnLess',
        { dead: adult.dead ? 'yes' : 'no', year: String(adult.year) },
        numberRef('adultLivedOnLess', adult, manifest, t),
      ),
    });
  }

  const abroad = p.residence.iso3 !== p.birth.iso3;
  if (p.life.status === 'dead') {
    const values = { age: p.life.ageAtDeath, deathYear: String(p.life.deathYear) };
    blocks.push({
      id: 'death',
      segments: [
        abroad
          ? t('story.deathAbroad', { ...values, country: p.residence.nameIn })
          : t('story.death', values),
      ],
    });
  } else {
    const alive = t('story.alive', {
      age: p.life.ageToday,
      referenceYear: String(p.referenceYear),
    });
    blocks.push({
      id: 'alive',
      segments: [
        abroad ? `${alive} ${t('story.livesIn', { country: p.residence.nameIn })}` : alive,
      ],
    });
  }

  for (const s of stats) {
    if (s.kind === 'diedBefore') {
      blocks.push({
        id: 'lifeContext',
        segments: withNumber(
          t,
          'context.diedBefore',
          {
            sex: s.sex,
            country: s.place.nameIn,
            birthYear: String(s.birthYear),
            birthday: s.birthday,
          },
          numberRef('diedBefore', s, manifest, t),
        ),
      });
    } else if (s.kind === 'aliveIn') {
      blocks.push({
        id: 'lifeContext',
        segments: withNumber(
          t,
          'context.aliveIn',
          {
            sex: s.sex,
            country: s.place.nameIn,
            birthYear: String(s.birthYear),
            referenceYear: String(s.referenceYear),
          },
          numberRef('aliveIn', s, manifest, t),
        ),
      });
    }
  }

  const lifespan = stats.find((s) => s.kind === 'expectedAge');
  if (lifespan) {
    blocks.push({
      id: 'lifespan',
      segments: withNumber(
        t,
        'context.expectedAge',
        { country: lifespan.residence.nameIn },
        numberRef('expectedAge', lifespan, manifest, t),
      ),
    });
  }
  return blocks;
}

/** Plain text of a block (numbers shown as their hedged display). */
export function blockText(b: StoryBlock): string {
  return b.segments.map((s) => (typeof s === 'string' ? s : s.display)).join('');
}
