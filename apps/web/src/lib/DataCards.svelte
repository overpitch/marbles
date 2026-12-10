<script lang="ts">
  import { resolve } from '$app/paths';
  import type { DataCard } from '@marbles/content';
  import { t } from '#lib/i18n.ts';

  let { cards }: { cards: DataCard[] } = $props();
</script>

<section class="cards" aria-labelledby="cards-heading">
  <h3 id="cards-heading">{t('cards.heading')}</h3>
  <p class="intro">{t('cards.intro')}</p>
  {#each cards as card (card.id)}
    {@const facts = card.rows.filter((r) => r.kind === 'fact')}
    <details class="card" data-card={card.id}>
      <summary>{card.title}</summary>
      {#if facts.length}
        <dl>
          {#each facts as f, i (i)}
            <div>
              <dt>{f.label}</dt>
              <dd>{f.value}</dd>
            </div>
          {/each}
        </dl>
      {/if}
      {#each card.rows as r, i (i)}
        {#if r.kind === 'context'}
          <div class="context">
            <p>{r.text}</p>
            {#each r.refs as ref (ref.key)}
              <div class="source">
                {#if ref.range}<p class="range">{ref.range}</p>{/if}
                {#each ref.details as line, j (j)}<p>{line}</p>{/each}
              </div>
            {/each}
          </div>
        {/if}
      {/each}
    </details>
  {/each}
  <p class="methods"><a href={resolve('/methodology')}>{t('cards.methods')}</a></p>
</section>

<style>
  .cards {
    margin-top: 2rem;
  }
  h3 {
    font-size: 1.25rem;
    margin-bottom: 0.25rem;
  }
  .intro {
    color: var(--muted);
    font-size: 0.9rem;
    margin-top: 0;
  }
  .card {
    border: 1px solid var(--line);
    border-radius: 0.5rem;
    margin: 0.5rem 0;
    padding: 0 1rem;
  }
  .card[open] {
    padding-bottom: 0.75rem;
  }
  summary {
    cursor: pointer;
    font-weight: 600;
    padding: 0.75rem 0;
    min-height: 2.75rem;
    box-sizing: border-box;
  }
  dl {
    margin: 0 0 0.5rem;
  }
  dl div {
    display: grid;
    /* The value stays near its label in a wide card, and keeps its share of a narrow one. */
    grid-template-columns: minmax(0, 14rem) minmax(40%, 1fr);
    gap: 0 1rem;
    padding: 0.4rem 0;
    border-top: 1px solid var(--line);
  }
  dt {
    color: var(--muted);
  }
  dd {
    margin: 0;
    font-weight: 500;
  }
  .context {
    border-top: 1px solid var(--line);
    padding-top: 0.5rem;
  }
  .context > p {
    margin: 0.25rem 0;
  }
  .source {
    margin: 0.25rem 0 0.5rem;
    padding-left: 0.75rem;
    border-left: 3px solid var(--accent);
    font-size: 0.9rem;
    color: var(--muted);
  }
  .source p {
    margin: 0.2rem 0;
  }
  .range {
    font-weight: 600;
    color: var(--fg);
  }
  .methods {
    font-size: 0.9rem;
  }
  a {
    color: var(--accent);
  }
  @media (pointer: coarse) {
    .methods a {
      display: inline-block;
      padding-block: 0.7rem;
    }
  }
</style>
