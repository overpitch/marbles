<script lang="ts">
  import { onMount } from 'svelte';
  import { resolve } from '$app/paths';
  import type { CoreCountry, Manifest } from '@marbles/engine';
  import FidelityTable from '#lib/FidelityTable.svelte';
  import PageHead from '#lib/PageHead.svelte';
  import { getData } from '#lib/data.ts';
  import { t } from '#lib/i18n.ts';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  let manifest = $state<Manifest | null>(null);
  let countries = $state<CoreCountry[]>([]);
  let contentsBar = $state<HTMLDetailsElement | null>(null);

  // The sources come from the data build, not the markdown: their section follows this one.
  const SOURCES_AFTER = 2;
  const contents = $derived(
    data.sections.flatMap((s, i) =>
      i === SOURCES_AFTER
        ? [...s.headings, { id: 'sources', text: t('methods.sources') }]
        : s.headings,
    ),
  );

  onMount(() => {
    const data = getData();
    data.manifest().then((m: Manifest) => (manifest = m));
    data.core().then((c) => (countries = c.countries));
  });
</script>

<PageHead
  title="{t('methods.title')} · {t('app.title')}"
  description={t('methods.description')}
  path="methodology"
/>

{#snippet contentsList()}
  <ul>
    {#each contents as h (h.id)}
      <li>
        <!-- eslint-disable-next-line svelte/no-at-html-tags -- our own markdown, as below -->
        <a href="#{h.id}" onclick={() => contentsBar?.removeAttribute('open')}>{@html h.text}</a>
      </li>
    {/each}
  </ul>
{/snippet}

<main>
  <p class="back"><a href={resolve('/')}>{t('methods.back')}</a></p>
  <h1>{t('methods.title')}</h1>

  <!-- One of the two shows at a time: a bar that stays at the top on narrow screens, a column
       beside the text on wide ones. -->
  <nav class="contents-bar" aria-label={t('methods.contents')}>
    <details bind:this={contentsBar}>
      <summary>{t('methods.contents')}</summary>
      {@render contentsList()}
    </details>
  </nav>
  <nav class="contents-column" aria-labelledby="contents-heading">
    <p id="contents-heading">{t('methods.contents')}</p>
    {@render contentsList()}
  </nav>

  <div class="prose">
    {#each data.sections as { html }, i (i)}
      <!-- Trusted: our own markdown, converted at build time. -->
      <!-- eslint-disable-next-line svelte/no-at-html-tags -->
      {@html html}
      {#if html.includes('id="fidelity"') && manifest}
        <FidelityTable {manifest} {countries} />
      {/if}
      {#if i === SOURCES_AFTER}
        <h2 id="sources">{t('methods.sources')}</h2>
        {#if manifest}
          <p>{t('methods.sourcesIntro', { build: manifest.build })}</p>
          <ul>
            {#each manifest.sources as s (s.id)}
              <li>
                {s.citation} <a href={s.url} rel="external noopener">{s.title}</a>. {t(
                  'methods.license',
                  { license: s.license },
                )}
                {#if s.projectedFrom}
                  {t('num.projected', { projectedFrom: String(s.projectedFrom) })}
                {/if}
              </li>
            {/each}
          </ul>
        {/if}
      {/if}
    {/each}
  </div>
</main>

<style>
  main {
    max-width: 44rem;
    margin: 0 auto;
    padding: 1.5rem 1.25rem 4rem;
  }
  a {
    color: var(--accent);
  }
  .prose :global(a) {
    color: var(--accent);
  }
  /* Citations hold long web addresses. */
  .prose :global(li) {
    margin: 0.3rem 0;
    overflow-wrap: anywhere;
  }
  .contents-bar {
    position: sticky;
    top: 0;
    z-index: 3;
    margin: 0 -1.25rem;
    padding: 0 1.25rem;
    background: var(--bg);
    border-block: 1px solid var(--line);
  }
  .contents-bar summary {
    box-sizing: border-box;
    min-height: 2.75rem;
    padding: 0.6rem 0;
    cursor: pointer;
    font-weight: 600;
  }
  .contents-bar ul {
    max-height: calc(100vh - 6rem);
    max-height: calc(100dvh - 6rem);
    overflow-y: auto;
  }
  .contents-column {
    display: none;
  }
  .contents-bar ul,
  .contents-column ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .contents-bar a,
  .contents-column a {
    display: block;
    text-decoration: none;
  }
  .contents-bar a {
    padding: 0.6rem 0;
  }
  .contents-column a {
    padding: 0.3rem 0;
    line-height: 1.35;
  }
  .contents-bar a:hover,
  .contents-column a:hover {
    text-decoration: underline;
  }
  /* A heading reached by a link stops clear of the bar. */
  @media (max-width: 61.99rem) {
    :global(html:has(.contents-bar)) {
      scroll-padding-top: 3.5rem;
    }
  }
  /* Wide screens: the contents stay in view beside the text, like the form beside a result. */
  @media (min-width: 62rem) {
    main {
      max-width: none;
      display: grid;
      grid-template-columns: 14rem minmax(0, 44rem);
      grid-template-areas:
        'back title'
        'contents prose';
      grid-template-rows: auto 1fr;
      justify-content: center;
      column-gap: 3rem;
      align-items: baseline;
      padding: 2rem 2rem 4rem;
    }
    .back {
      grid-area: back;
      margin: 0;
    }
    h1 {
      grid-area: title;
      margin: 0;
    }
    .contents-bar {
      display: none;
    }
    .contents-column {
      grid-area: contents;
      display: block;
      position: sticky;
      top: 0;
      align-self: start;
      box-sizing: border-box;
      max-height: 100vh;
      padding: 2rem 0.5rem 1.5rem 0;
      overflow-y: auto;
      font-size: 0.95rem;
    }
    #contents-heading {
      margin: 0 0 0.4rem;
      font-weight: 600;
    }
    .prose {
      grid-area: prose;
      min-width: 0;
    }
    :global(html:has(.contents-column)) {
      scroll-padding-top: 1.5rem;
    }
    /* The wide country table runs past the text, up to the edge of the screen. */
    .prose > :global(details) {
      width: min(60rem, 44rem + (100vw - 65rem) / 2);
    }
  }
  .prose :global(h2) {
    margin-top: 2.25rem;
    font-size: 1.3rem;
  }
  .prose :global(h3) {
    margin-top: 1.5rem;
    font-size: 1.1rem;
  }
  /* Tables written in the markdown scroll on their own; components lay out their own. */
  .prose > :global(table) {
    border-collapse: collapse;
    width: 100%;
    font-size: 0.9rem;
    display: block;
    overflow-x: auto;
  }
  .prose :global(th),
  .prose :global(td) {
    border-bottom: 1px solid var(--line);
    padding: 0.4rem 0.5rem;
    text-align: left;
    vertical-align: top;
  }
</style>
