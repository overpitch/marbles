#!/usr/bin/env -S npx tsx
// Template harness (plan §6.3): renders the stories of many seeded draws from a data build,
// checks every one (no unresolved placeholders, no judgment words, coherent blocks), records
// which branch of every ICU select and plural each message took, and writes review/samples.md:
// the check results, the branch coverage, and a small set of stories chosen so that together
// they show every branch that turned up, for the user's review before a release.
// Usage: npx tsx tools/review-samples.ts <build dir> [--n 100000] [--out review/samples.md]
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { IntlMessageFormat } from 'intl-messageformat';
import {
  contextFor,
  drawPerson,
  hash32,
  decodeCore,
  decodeCountry,
  memoryDataSource,
  type CoreShard,
  type CountryShard,
  type DrawnPerson,
  type Manifest,
} from '../packages/engine/src/index.ts';
import {
  blockText,
  findBannedWords,
  messages,
  renderCards,
  renderStory,
  type DataCard,
  type StoryBlock,
  type Values,
} from '../packages/content/src/index.ts';

const args = process.argv.slice(2);
const dir = args[0];
if (!dir) throw new Error('usage: review-samples.ts <build dir> [--n N] [--out FILE]');
const opt = (name: string) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
};
const N = Number(opt('--n') ?? 100_000);
const OUT = opt('--out') ?? 'review/samples.md';
const SALT = 0x5a3b_1e01;
const EXAMPLES = 3; // failing draws listed per check

const read = <T>(p: string): T => JSON.parse(readFileSync(join(dir, p), 'utf8')) as T;
const manifest = read<Manifest>('manifest.json');
const core = decodeCore(read<CoreShard>('core.json'));
const shards = readdirSync(join(dir, 'country')).map((f) =>
  decodeCountry(read<CountryShard>(`country/${f}`)),
);
const data = memoryDataSource(manifest, core, shards);
const ref = manifest.referenceYear;
const first = manifest.minBirthYear;

// --- Branch coverage: every select / plural option of every message -----------------------
type Node = {
  type: number;
  value?: string;
  options?: Record<string, { value: Node[] }>;
  children?: Node[];
};
const SELECT = 5;
const PLURAL = 6;
const TAG = 8;
const plural = new Intl.PluralRules('en');
const ordinal = new Intl.PluralRules('en', { type: 'ordinal' });

interface Arg {
  name: string;
  kind: 'select' | 'plural';
  ordinal: boolean;
  options: string[];
}
const argsOf = new Map<string, Arg[]>();
function collect(nodes: Node[], out: Arg[]) {
  for (const n of nodes) {
    if ((n.type === SELECT || n.type === PLURAL) && n.options && n.value) {
      if (!out.some((a) => a.name === n.value)) {
        out.push({
          name: n.value,
          kind: n.type === SELECT ? 'select' : 'plural',
          ordinal: (n as { pluralType?: string }).pluralType === 'ordinal',
          options: Object.keys(n.options),
        });
      }
      for (const o of Object.values(n.options)) collect(o.value, out);
    }
    if (n.type === TAG && n.children) collect(n.children, out);
  }
}
const en = messages.en!;
for (const [key, msg] of Object.entries(en)) {
  const out: Arg[] = [];
  collect(new IntlMessageFormat(msg, 'en').getAst() as unknown as Node[], out);
  argsOf.set(key, out);
}

/** key → option → count; also which keys were called at all. */
const hits = new Map<string, number>();
const called = new Map<string, number>();
const inc = (m: Map<string, number>, k: string) => m.set(k, (m.get(k) ?? 0) + 1);

function branchesOf(key: string, values: Values | undefined): string[] {
  const out: string[] = [];
  for (const a of argsOf.get(key) ?? []) {
    const v = values?.[a.name];
    if (v === undefined) continue;
    let o: string;
    if (a.kind === 'select') o = a.options.includes(String(v)) ? String(v) : 'other';
    else {
      const n = Number(v);
      const exact = `=${n}`;
      o = a.options.includes(exact) ? exact : (a.ordinal ? ordinal : plural).select(n);
      if (!a.options.includes(o)) o = 'other';
    }
    out.push(`${key} · ${a.name}: ${o}`);
  }
  return out;
}

const compiled = new Map<string, IntlMessageFormat>();
let current: Set<string> = new Set();
const t = (key: string, values?: Values): string => {
  let f = compiled.get(key);
  if (!f) {
    const msg = en[key];
    if (msg === undefined) throw new Error(`missing message: ${key}`);
    f = new IntlMessageFormat(msg, 'en');
    compiled.set(key, f);
  }
  inc(called, key);
  for (const b of branchesOf(key, values)) {
    inc(hits, b);
    current.add(b);
  }
  return f.format(values) as string;
};

// --- Checks -------------------------------------------------------------------------------
const failures = new Map<string, string[]>();
const fail = (check: string, what: string) => {
  const list = failures.get(check) ?? [];
  list.push(what);
  failures.set(check, list);
};

function check(p: DrawnPerson, story: StoryBlock[], cards: DataCard[], label: string) {
  const texts: string[] = story.map(blockText);
  for (const c of cards) {
    texts.push(c.title);
    for (const r of c.rows) if (r.kind === 'fact') texts.push(r.label, r.value);
  }
  for (const b of story) {
    for (const s of b.segments) {
      if (typeof s !== 'string') texts.push(s.display, s.range, ...s.details);
    }
  }
  const all = texts.join(' ');
  // eslint-disable-next-line no-control-regex -- the number-token placeholder
  if (/[{}#\u0001]|NaN|Infinity|undefined|null/.test(all)) fail('unresolved placeholders', label);
  const banned = findBannedWords(all);
  if (banned.length) fail(`judgment words (${banned.join(', ')})`, label);
  if (/\s{2,}|\s[.,]|\.\./.test(story.map(blockText).join(' ')))
    fail('spacing or punctuation', label);

  const ids = story.map((b) => b.id);
  const reached = p.life.status === 'dead' ? p.life.ageAtDeath : p.life.ageToday;
  if (ids[0] !== 'birth') fail('story starts with the birth', label);
  if (ids.includes('death') === ids.includes('alive')) fail('exactly one of death / alive', label);
  if (p.life.status === 'dead' && ids.includes('lifespan')) fail('no lifespan after death', label);
  if (ids.includes('schooling') !== reached >= 25) fail('schooling shown from 25', label);
  if (ids.includes('adultWealth') !== reached >= 25) fail('adult income shown from 25', label);
  if (ids.includes('children') !== (p.children !== null)) fail('children block', label);
  if (ids.includes('moves') !== p.moves.length > 0) fail('moves block when moved', label);
  if (new Set(ids).size !== ids.length) fail('no repeated block', label);

  // Data cards: every story number in exactly one card; no empty labels or values.
  const storyKeys = story.flatMap((b) =>
    b.segments.flatMap((x) => (typeof x === 'string' ? [] : [x.key])),
  );
  const cardKeys = cards.flatMap((c) =>
    c.rows.flatMap((r) => (r.kind === 'context' ? r.refs.map((x) => x.key) : [])),
  );
  if (storyKeys.sort().join() !== cardKeys.sort().join()) fail('cards carry every number', label);
  if (
    cards.some((c) => !c.title || c.rows.some((r) => r.kind === 'fact' && (!r.label || !r.value)))
  )
    fail('cards have no empty fields', label);
}

// --- Strata and sample selection ----------------------------------------------------------
const ageBand = (a: number) =>
  a === 0 ? '0' : a < 5 ? '1–4' : a < 25 ? '5–24' : a < 50 ? '25–49' : a < 75 ? '50–74' : '75+';

interface Sample {
  label: string;
  stratum: string;
  branches: Set<string>;
  story: StoryBlock[];
  cards: DataCard[];
}
const byStratum = new Map<string, Sample>();
const candidates: Sample[] = [];
const strata = new Map<string, number>();

const t0 = Date.now();
for (let i = 0; i < N; i++) {
  const seed = hash32(SALT, i);
  const birthYear = first + (hash32(SALT, i, 1) % (ref - first + 1));
  const p = await drawPerson(data, { seed, birthYear });
  current = new Set();
  const story = renderStory(p, await contextFor(data, p), manifest, t);
  const cards = renderCards(p, story, t);
  const label = `seed ${seed}, born ${birthYear}`;
  check(p, story, cards, label);

  const reached = p.life.status === 'dead' ? p.life.ageAtDeath : p.life.ageToday;
  const stratum = [
    p.life.status,
    `age ${ageBand(reached)}`,
    p.moves.length ? 'moved' : 'stayed',
    p.birth.hand.tier === 'survey' ? 'survey' : p.birth.hand.tier === 'tables' ? 'tables' : 'none',
  ].join(', ');
  inc(strata, stratum);
  const s: Sample = { label, stratum, branches: current, story, cards };
  if (!byStratum.has(stratum)) byStratum.set(stratum, s);
  // Keep a draw as a candidate if it shows a branch seen fewer than 3 times so far.
  if ([...current].some((b) => (hits.get(b) ?? 0) <= 3)) candidates.push(s);
  if ((i + 1) % 10_000 === 0) {
    console.log(`${i + 1} drawn persons, ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  }
}

// Greedy cover: one story per stratum, then stories that add branches not yet shown.
const chosen: Sample[] = [...byStratum.values()];
const shown = new Set(chosen.flatMap((s) => [...s.branches]));
for (;;) {
  let best: Sample | undefined;
  let gain = 0;
  for (const c of candidates) {
    if (chosen.includes(c)) continue;
    const g = [...c.branches].filter((b) => !shown.has(b)).length;
    if (g > gain) [best, gain] = [c, g];
  }
  if (!best) break;
  chosen.push(best);
  for (const b of best.branches) shown.add(b);
}

// --- Report -------------------------------------------------------------------------------
// Branches of the messages the story calls. A select's `other` is ICU's required fallback, so
// it counts only where the message has no other option.
const allBranches: string[] = [];
for (const [key, list] of argsOf) {
  if (!called.has(key)) continue;
  for (const a of list) {
    for (const o of a.options) {
      if (a.kind === 'select' && o === 'other' && a.options.length > 1) continue;
      allBranches.push(`${key} · ${a.name}: ${o}`);
    }
  }
}
const missed = allBranches.filter((b) => !hits.has(b));
const unusedKeys = Object.keys(en).filter((k) => !called.has(k));

const md: string[] = [
  '# Story samples for review',
  '',
  `Data build \`${manifest.build}\`, reference year ${ref}. ${N.toLocaleString('en')} drawn ` +
    `people, birth years ${first}–${ref} spread evenly. Generated by ` +
    '`npx tsx tools/review-samples.ts <build dir>` (plan §6.3).',
  '',
  '## Checks',
  '',
];
if (failures.size === 0) md.push('Every story passed every check:', '');
const CHECKS = [
  'unresolved placeholders',
  'spacing or punctuation',
  'story starts with the birth',
  'exactly one of death / alive',
  'no lifespan after death',
  'schooling shown from 25',
  'adult income shown from 25',
  'children block',
  'moves block when moved',
  'no repeated block',
  'cards carry every number',
  'cards have no empty fields',
];
for (const c of CHECKS) {
  const f = failures.get(c);
  md.push(
    `- ${c}: ${f ? `**${f.length} failed** (${f.slice(0, EXAMPLES).join('; ')})` : 'passed'}`,
  );
}
for (const [c, f] of failures) {
  if (!CHECKS.includes(c))
    md.push(`- ${c}: **${f.length} failed** (${f.slice(0, EXAMPLES).join('; ')})`);
}
md.push(
  `- judgment words: ${[...failures.keys()].some((k) => k.startsWith('judgment')) ? 'see above' : 'passed'}`,
);

md.push(
  '',
  '## Branch coverage',
  '',
  `${allBranches.length - missed.length} of the ${allBranches.length} branches (select and ` +
    'plural options) in the messages the story and data cards use turned up. Branches never taken:',
  '',
  ...(missed.length ? missed.map((b) => `- \`${b}\``) : ['- none']),
  '',
  'Messages the story and data cards never use (shown elsewhere in the app, or not yet):',
  '',
  unusedKeys.map((k) => `\`${k}\``).join(', '),
  '',
  '## Draws by stratum',
  '',
  '| Stratum | Drawn people |',
  '| --- | --- |',
  ...[...strata.entries()].sort().map(([s, n]) => `| ${s} | ${n.toLocaleString('en')} |`),
  '',
  `## Stories (${chosen.length})`,
  '',
  'One story per stratum, then stories that show branches the earlier ones did not. Numbers ' +
    'are in bold; their ranges and notes, as the app shows them when a number is tapped, ' +
    'follow each story.',
  '',
);
chosen.forEach((s, k) => {
  md.push(`### ${k + 1}. ${s.stratum}`, '', `<sub>${s.label}</sub>`, '');
  const notes: string[] = [];
  for (const b of s.story) {
    md.push(
      b.segments
        .map((seg) => {
          if (typeof seg === 'string') return seg;
          notes.push(
            `- **${seg.display}**: ${[seg.range, ...seg.details].filter(Boolean).join(' ')}`,
          );
          return `**${seg.display}**`;
        })
        .join(''),
      '',
    );
  }
  if (notes.length)
    md.push('<details><summary>Number details</summary>', '', ...notes, '', '</details>', '');
  const facts = s.cards.flatMap((c) => [
    `- **${c.title}**`,
    ...c.rows.flatMap((r) => (r.kind === 'fact' ? [`  - ${r.label}: ${r.value}`] : [])),
  ]);
  md.push('<details><summary>Data cards</summary>', '', ...facts, '', '</details>', '');
});

mkdirSync(dirname(OUT), { recursive: true });
writeFileSync(OUT, md.join('\n'));
console.log(
  `review-samples: ${OUT} (${chosen.length} stories, ${failures.size} failing checks, ${missed.length} branches never taken)`,
);
if (failures.size) process.exitCode = 1;
