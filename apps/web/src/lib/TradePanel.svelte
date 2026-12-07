<script lang="ts">
  import { bankRecord, tradeAxes, type DrawnPerson, type TradeBank } from '@marbles/engine';
  import TradeStrip from '#lib/TradeStrip.svelte';
  import { t } from '#lib/i18n.ts';

  let {
    person,
    bank,
    indices,
    onswap,
  }: {
    person: DrawnPerson;
    bank: TradeBank;
    indices: number[];
    onswap: () => void;
  } = $props();

  const mine = $derived(tradeAxes(person));
  const others = $derived(indices.map((i) => bankRecord(bank, i)));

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
  const reached = $derived({
    yes: others.filter((o) => o.reached5 === 'yes').length,
    no: others.filter((o) => o.reached5 === 'no').length,
    notYet: others.filter((o) => o.reached5 === 'notYet').length,
  });
</script>

<section class="trade" aria-labelledby="trade-heading">
  <h2 id="trade-heading">{t('trade.heading')}</h2>
  <p>{t('trade.intro', { birthYear: String(person.birthYear) })}</p>

  <TradeStrip
    label={t('trade.axis.lifespan')}
    note={t('trade.axis.lifespanNote')}
    values={lifespans}
    mine={mine.lifespan}
    min={0}
    max={110}
    caption={t('trade.lifespan', {
      age: mine.lifespan,
      expected: mine.expected ? 'yes' : 'no',
      ...compare(lifespans, mine.lifespan),
    })}
  />
  <TradeStrip
    label={t('trade.axis.wealth')}
    values={wealths}
    mine={mine.wealth}
    min={0}
    max={100}
    caption={t('trade.wealth', { value: mine.wealth, ...compare(wealths, mine.wealth) })}
  />
  <TradeStrip
    label={t('trade.axis.school')}
    values={schools}
    mine={mine.schoolYears}
    min={0}
    max={15}
    caption={t('trade.school', { years: mine.schoolYears, ...compare(schools, mine.schoolYears) })}
  />
  <figure>
    <figcaption><strong>{t('trade.axis.reached5')}</strong></figcaption>
    <p class="caption">
      {t('trade.reached5', {
        ...reached,
        mine: mine.reached5 === 'notYet' ? 'notYet' : mine.reached5,
      })}
    </p>
  </figure>

  <button type="button" onclick={onswap}>{t('trade.swap')}</button>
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
  figure {
    margin: 1.25rem 0;
  }
  .caption {
    margin: 0.3rem 0 0;
    font-size: 0.95rem;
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
