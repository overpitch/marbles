<script lang="ts">
  import { onMount } from 'svelte';
  import { resolve } from '$app/paths';
  import type { CoreCountry, Manifest } from '@marbles/engine';
  import FidelityTable from '#lib/FidelityTable.svelte';
  import { getData } from '#lib/data.ts';
  import { t } from '#lib/i18n.ts';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  let manifest = $state<Manifest | null>(null);
  let countries = $state<CoreCountry[]>([]);

  onMount(() => {
    const data = getData();
    data.manifest().then((m: Manifest) => (manifest = m));
    data.core().then((c) => (countries = c.countries));
  });
</script>

<svelte:head>
  <title>{t('methods.title')} · {t('app.title')}</title>
</svelte:head>

<main>
  <p><a href={resolve('/')}>{t('methods.back')}</a></p>
  <h1>{t('methods.title')}</h1>

  <div class="prose">
    {#each data.sections as html, i (i)}
      <!-- Trusted: our own markdown, converted at build time. -->
      <!-- eslint-disable-next-line svelte/no-at-html-tags -->
      {@html html}
      {#if html.includes('id="fidelity"') && manifest}
        <FidelityTable {manifest} {countries} />
      {/if}
      {#if i === 2}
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
  .prose :global(li) {
    margin: 0.3rem 0;
  }
</style>
