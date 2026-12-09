<script lang="ts">
  import type { LayoutProps } from './$types';
  import { t } from '#lib/i18n.ts';

  let { children }: LayoutProps = $props();
</script>

<svelte:head>
  <title>{t('app.title')}</title>
</svelte:head>

{@render children()}

<style>
  :global(:root) {
    --bg: #fbfaf7;
    --fg: #1d1c1a;
    --muted: #5c5a55;
    --line: #d9d5cc;
    --accent: #2f5d8a;
    --error: #a12c2c;
    --marble-a: #8fb3d9;
    --dot: #4a7fb5;
    --marble-b: #2f5d8a;
    color-scheme: light dark;
    font-family:
      system-ui,
      -apple-system,
      'Segoe UI',
      Roboto,
      sans-serif;
    line-height: 1.55;
    -webkit-text-size-adjust: 100%;
  }
  @media (prefers-color-scheme: dark) {
    :global(:root) {
      --bg: #161616;
      --fg: #eeece7;
      --muted: #b0ada6;
      --line: #3a3936;
      --accent: #9cc2ea;
      --error: #f08c8c;
      --marble-a: #9cc2ea;
      --dot: #9cc2ea;
      --marble-b: #3c6e9e;
    }
  }
  /* Large displays: the type grows with the screen (in percent, so the reader's own font
     size still counts), so the page fills it instead of floating small in the middle. */
  @media (min-width: 100rem) {
    :global(:root) {
      font-size: 112.5%;
    }
  }
  @media (min-width: 125rem) {
    :global(:root) {
      font-size: 125%;
    }
  }
  :global(body) {
    margin: 0;
    background: var(--bg);
    color: var(--fg);
  }
  :global(:focus-visible) {
    outline: 3px solid var(--accent);
    outline-offset: 2px;
  }
  @media (prefers-reduced-motion: reduce) {
    :global(*) {
      animation: none !important;
      transition: none !important;
    }
  }
</style>
