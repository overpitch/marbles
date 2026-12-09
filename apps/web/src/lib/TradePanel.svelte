<script lang="ts">
  import { bankRecord, tradeAxes, type DrawnPerson, type TradeBank } from '@marbles/engine';
  import TradeStrip from '#lib/TradeStrip.svelte';
  import { t } from '#lib/i18n.ts';

  let {
    person,
    bank,
    indices,
    onswap,
    gaveUp,
    pick,
  }: {
    person: DrawnPerson;
    bank: TradeBank;
    indices: number[];
    /** Before the swap: offer it. */
    onswap?: () => void;
    /** After the swap: the marble given up, and where the new one sits among the 100. */
    gaveUp?: DrawnPerson;
    pick?: number;
  } = $props();

  const mine = $derived(tradeAxes(person));
  const before = $derived(gaveUp ? tradeAxes(gaveUp) : null);
  const all = $derived(indices.map((i) => bankRecord(bank, i)));
  // The pictures show all 100; after a swap the counts leave out the new marble itself.
  const others = $derived(pick === undefined ? all : all.filter((_, k) => k !== pick));
  const group = $derived(pick === undefined ? 'all' : 'rest');

  /** How many of `values` are above, below and equal to `x`. */
  function compare(values: number[], x: number) {
    let above = 0;
    let below = 0;
    for (const v of values) {
      if (v > x) above++;
      else if (v < x) below++;
    }
    return { above, below, same: values.length - above - below };
  }

  const lifespans = $derived(others.map((o) => o.lifespan));
  const wealths = $derived(others.map((o) => o.wealth));
  const schools = $derived(others.map((o) => o.schoolYears));

  /** A caption, and after a swap the marble given up. */
  const both = (now: string, then: string | null) => (then ? `${now} ${then}` : now);
  /** Ticks in years, the unit on the last. */
  const years = (at: number[]) =>
    at.map((n, i) => ({
      at: n,
      text: i === at.length - 1 ? t('trade.tick.years', { n: String(n) }) : String(n),
    }));
  /** The outcomes at age 5 to show; "not yet" only when someone is that young. */
  const groups = $derived(
    (['no', 'yes', 'notYet'] as const).filter(
      (g) =>
        g !== 'notYet' ||
        mine.reached5 === g ||
        before?.reached5 === g ||
        all.some((o) => o.reached5 === g),
    ),
  );
  const reached = $derived({
    yes: others.filter((o) => o.reached5 === 'yes').length,
    no: others.filter((o) => o.reached5 === 'no').length,
    notYet: others.filter((o) => o.reached5 === 'notYet').length,
  });
</script>

<section class="trade" aria-labelledby="trade-heading">
  {#if before}
    <h2 id="trade-heading">{t('trade.after.heading')}</h2>
    <p>{t('trade.after.intro', { birthYear: String(person.birthYear) })}</p>
  {:else}
    <h2 id="trade-heading">{t('trade.heading')}</h2>
    <p>{t('trade.intro', { birthYear: String(person.birthYear) })}</p>
  {/if}

  <div class="measures">
    <TradeStrip
      label={t('trade.axis.lifespan')}
      note={t('trade.axis.lifespanNote')}
      values={all.map((o) => o.lifespan)}
      mine={mine.lifespan}
      before={before?.lifespan}
      min={0}
      max={110}
      ticks={years([0, 20, 40, 60, 80, 100])}
      caption={both(
        t('trade.lifespan', {
          age: mine.lifespan,
          expected: mine.expected ? 'yes' : 'no',
          others: group,
          ...compare(lifespans, mine.lifespan),
        }),
        before &&
          t('trade.after.lifespan', {
            age: before.lifespan,
            expected: before.expected ? 'yes' : 'no',
          }),
      )}
    />
    <TradeStrip
      label={t('trade.axis.wealth')}
      values={all.map((o) => o.wealth)}
      mine={mine.wealth}
      before={before?.wealth}
      min={0}
      max={100}
      ticks={[0, 25, 50, 75, 100].map((at) => ({ at, text: String(at) }))}
      caption={both(
        t('trade.wealth', { value: mine.wealth, others: group, ...compare(wealths, mine.wealth) }),
        before && t('trade.after.wealth', { value: before.wealth }),
      )}
    />
    <TradeStrip
      label={t('trade.axis.school')}
      values={all.map((o) => o.schoolYears)}
      mine={mine.schoolYears}
      before={before?.schoolYears}
      min={0}
      max={15}
      ticks={years([0, 5, 10, 15])}
      whole
      caption={both(
        t('trade.school', {
          years: mine.schoolYears,
          others: group,
          ...compare(schools, mine.schoolYears),
        }),
        before && t('trade.after.school', { years: before.schoolYears }),
      )}
    />
    <TradeStrip
      label={t('trade.axis.reached5')}
      values={all.map((o) => groups.indexOf(o.reached5))}
      mine={groups.indexOf(mine.reached5)}
      before={before ? groups.indexOf(before.reached5) : undefined}
      min={-0.5}
      max={groups.length - 0.5}
      ticks={groups.map((g, at) => ({ at, text: t(`trade.tick.${g}`) }))}
      whole
      caption={both(
        t('trade.reached5', { ...reached, others: group, mine: mine.reached5 }),
        before && t('trade.after.reached5', { mine: before.reached5 }),
      )}
    />
  </div>

  {#if onswap}
    <button type="button" onclick={onswap}>{t('trade.swap')}</button>
  {/if}
</section>

<style>
  .trade {
    margin-top: 2.5rem;
    padding-top: 1.5rem;
    border-top: 1px solid var(--line);
  }
  h2 {
    font-size: 1.25rem;
  }
  /* The four measures: two by two where there is room, else one under the other. */
  .trade {
    container-type: inline-size;
  }
  .measures {
    display: grid;
    gap: 0 3rem;
    margin-top: 1.5rem;
  }
  @container (min-width: 44rem) {
    .measures {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  button {
    font: inherit;
    font-weight: 600;
    padding: 0.6rem 1rem;
    min-height: 2.75rem;
    border: 0;
    border-radius: 0.4rem;
    background: var(--accent);
    color: var(--bg);
    cursor: pointer;
  }
</style>
