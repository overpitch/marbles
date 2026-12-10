<script lang="ts" module>
  /** Where the site is published. Link previews need whole addresses; nothing is loaded from it. */
  const SITE_URL = 'https://overpitch.github.io/marbles/';
</script>

<script lang="ts">
  import { t } from '#lib/i18n.ts';

  // `path` is the page's path under the site's address, without a leading slash.
  let { title, description, path }: { title: string; description: string; path: string } = $props();
</script>

<svelte:head>
  <title>{title}</title>
  <meta name="description" content={description} />
  <!-- What messaging apps and social sites show for a shared link. The picture is made by
       tools/build-share-images.ts. -->
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content={t('app.title')} />
  <meta property="og:title" content={title} />
  <meta property="og:description" content={description} />
  <meta property="og:url" content="{SITE_URL}{path}" />
  <meta property="og:image" content="{SITE_URL}img/share.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content={t('share.imageAlt')} />
  <meta name="twitter:card" content="summary_large_image" />
</svelte:head>
