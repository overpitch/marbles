/**
 * Data cards (requirements §8, third layer): the drawn person's full profile, grouped by topic,
 * with each topic's context numbers and their ranges and sources written out.
 *
 * Facts come from the drawn person; context rows reuse the story's context blocks, so a card
 * says nothing the story's numbers do not.
 */

import type { DrawnPerson } from '@marbles/engine';
import {
  blockText,
  CHILDBEARING_END,
  type BlockId,
  type NumberRef,
  type StoryBlock,
} from './story.ts';
import type { Translate } from './translator.ts';

export type CardId = 'birth' | 'family' | 'schooling' | 'children' | 'moves' | 'adult' | 'life';

export interface CardFact {
  kind: 'fact';
  label: string;
  value: string;
}

export interface CardContext {
  kind: 'context';
  /** The context sentence, with the number as its hedged display. */
  text: string;
  /** The sentence's numbers, with range and source lines. */
  refs: NumberRef[];
}

export type CardRow = CardFact | CardContext;

export interface DataCard {
  id: CardId;
  title: string;
  rows: CardRow[];
}

/** Which card each context block belongs to. */
const CONTEXT_CARD: Partial<Record<BlockId, CardId>> = {
  birthContext: 'birth',
  urbanContext: 'birth',
  parentsContext: 'family',
  wealthContext: 'family',
  schoolingContext: 'schooling',
  childrenContext: 'children',
  migrationContext: 'moves',
  adultWealthContext: 'adult',
  lifeContext: 'life',
  lifespan: 'life',
};

const ORDER: CardId[] = ['birth', 'family', 'schooling', 'children', 'moves', 'adult', 'life'];

/** A rank (0–1) as "k out of 100" households living on less, k clamped to 1–99. */
function rankOutOf(rank: number, t: Translate): string {
  const k = Math.min(99, Math.max(1, Math.round(rank * 100)));
  return t('freq.outOf', { k, of: 100 });
}

function facts(p: DrawnPerson, t: Translate): Record<CardId, CardFact[]> {
  const fact = (label: string, value: string): CardFact => ({ kind: 'fact', label, value });
  const out: Record<CardId, CardFact[]> = {
    birth: [],
    family: [],
    schooling: [],
    children: [],
    moves: [],
    adult: [],
    life: [],
  };
  const { birth } = p;
  const { hand } = birth;

  out.birth.push(
    fact(t('card.label.year'), String(p.birthYear)),
    fact(t('card.label.country'), birth.countryName),
    fact(t('card.label.sex'), t('card.value.sex', { sex: birth.sex })),
  );
  if (hand.tier === 'survey') {
    out.birth.push(fact(t('card.label.region'), hand.place.name));
  }
  if (hand.tier !== 'none') {
    out.birth.push(
      fact(t('card.label.area'), t('card.value.area', { urban: hand.urban ? 'yes' : 'no' })),
    );
  }

  out.family.push(
    fact(
      t('card.label.birthRank', { country: birth.countryNameIn }),
      rankOutOf(birth.wealth.rank, t),
    ),
  );
  if (hand.tier === 'survey') {
    out.family.push(
      fact(t('card.label.mother'), t('card.value.edu', { level: hand.motherEdu })),
      fact(t('card.label.father'), t('card.value.edu', { level: hand.fatherEdu })),
      fact(t('card.label.handFrom'), t('card.value.handSurvey', { year: String(hand.surveyYear) })),
    );
  } else if (hand.tier === 'tables') {
    out.family.push(
      fact(t('card.label.mother'), t('card.value.level', { level: hand.motherLevel })),
      fact(t('card.label.father'), t('card.value.level', { level: hand.fatherLevel })),
      fact(t('card.label.handFrom'), t('card.value.handTables')),
    );
  }

  if (p.schooling) {
    out.schooling.push(
      fact(t('card.label.level'), t('card.value.level', { level: p.schooling.level })),
      fact(t('card.label.schoolYears'), t('card.value.years', { n: Math.round(p.schoolYears) })),
    );
  }

  if (p.children) {
    const { life } = p;
    const tense =
      life.status === 'dead' ? 'past' : life.ageToday < CHILDBEARING_END ? 'sofar' : 'now';
    out.children.push(fact(t('card.label.children', { tense }), String(p.children.count)));
  }

  for (const m of p.moves) {
    out.moves.push(
      fact(String(m.year), t('card.value.move', { kind: m.kind, age: m.age, country: m.to.name })),
    );
  }
  if (p.moves.length > 0) {
    const dead = p.life.status === 'dead' ? 'yes' : 'no';
    out.moves.push(fact(t('card.label.residence', { dead }), p.residence.name));
  }

  if (p.adultWealth) {
    const dead = p.life.status === 'dead' ? 'yes' : 'no';
    out.adult.push(
      fact(t('card.label.adultCountry', { dead }), p.residence.name),
      fact(
        t('card.label.adultRank', { country: p.residence.nameIn }),
        rankOutOf(p.adultWealth.rank, t),
      ),
    );
  }

  if (p.life.status === 'dead') {
    out.life.push(
      fact(t('card.label.deathYear'), String(p.life.deathYear)),
      fact(t('card.label.ageAtDeath'), t('card.value.age', { age: p.life.ageAtDeath })),
    );
    if (p.residence.iso3 !== birth.iso3) {
      out.life.push(fact(t('card.label.deathCountry'), p.residence.name));
    }
  } else {
    out.life.push(
      fact(
        t('card.label.ageIn', { year: String(p.referenceYear) }),
        t('card.value.age', { age: p.life.ageToday }),
      ),
    );
  }
  return out;
}

/** The drawn person's data cards, in reading order; topics with nothing to show are left out. */
export function renderCards(p: DrawnPerson, story: StoryBlock[], t: Translate): DataCard[] {
  const rows: Record<CardId, CardRow[]> = facts(p, t);
  for (const b of story) {
    const card = CONTEXT_CARD[b.id];
    if (!card) continue;
    const refs = b.segments.filter((s): s is NumberRef => typeof s !== 'string');
    rows[card].push({ kind: 'context', text: blockText(b), refs });
  }
  return ORDER.filter((id) => rows[id].length > 0).map((id) => ({
    id,
    title: t('card.title', { card: id }),
    rows: rows[id],
  }));
}

/** Plain text of a card (facts as "label: value"; numbers with their range and source lines). */
export function cardText(c: DataCard): string {
  const lines = [c.title];
  for (const r of c.rows) {
    if (r.kind === 'fact') lines.push(`${r.label}: ${r.value}`);
    else {
      lines.push(r.text);
      for (const ref of r.refs) lines.push(...[ref.range, ...ref.details].filter(Boolean));
    }
  }
  return lines.join('\n');
}
