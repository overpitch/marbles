<script lang="ts">
  import { resolve } from '$app/paths';
  import type { NumberRef, StoryBlock } from '@marbles/content';
  import { tick } from 'svelte';
  import { t } from '#lib/i18n.ts';

  let { blocks }: { blocks: StoryBlock[] } = $props();

  // One number's details are open at a time; they appear below its sentence.
  let openKey = $state<string | null>(null);
  const buttons: Record<string, HTMLButtonElement> = {};

  const panelId = (key: string) => `num-panel-${key}`;

  function toggle(ref: NumberRef) {
    openKey = openKey === ref.key ? null : ref.key;
  }

  async function close() {
    const key = openKey;
    openKey = null;
    await tick();
    if (key) buttons[key]?.focus();
  }

  function onKeydown(e: KeyboardEvent) {
    if (e.key === 'Escape' && openKey) {
      e.preventDefault();
      void close();
    }
  }

  const openRef = (block: StoryBlock): NumberRef | undefined =>
    block.segments.find((s): s is NumberRef => typeof s !== 'string' && s.key === openKey);
</script>

<svelte:window onkeydown={onKeydown} />

<span id="num-hint" class="visually-hidden">{t('num.show')}</span>

{#each blocks as block (block.id)}
  <p class="story" class:context={block.id.endsWith('Context')} data-block={block.id}>
    {#each block.segments as seg, i (i)}
      {#if typeof seg === 'string'}{seg}{:else}<button
          type="button"
          class="num"
          aria-expanded={openKey === seg.key}
          aria-controls={panelId(seg.key)}
          aria-describedby="num-hint"
          bind:this={buttons[seg.key]}
          onclick={() => toggle(seg)}
        >
          {seg.display}
        </button>{/if}
    {/each}
  </p>
  {@const ref = openRef(block)}
  {#if ref}
    <div class="num-panel" id={panelId(ref.key)} role="region" aria-label={ref.display}>
      {#if ref.range}<p class="range">{ref.range}</p>{/if}
      {#each ref.details as line, i (i)}<p>{line}</p>{/each}
      <p class="actions">
        <a href="{resolve('/methodology')}#uncertainty">{t('num.methods')}</a>
        <button type="button" class="close" onclick={close}>{t('num.close')}</button>
      </p>
    </div>
  {/if}
{/each}

<style>
  .story {
    font-size: 1.2rem;
    line-height: 1.6;
  }
  .story.context {
    font-size: 1.05rem;
    color: var(--muted);
  }
  .num {
    font: inherit;
    color: var(--accent);
    background: none;
    border: 0;
    padding: 0;
    text-decoration: underline dotted;
    text-underline-offset: 0.2em;
    cursor: pointer;
  }
  .num[aria-expanded='true'] {
    text-decoration-style: solid;
  }
  .num-panel {
    margin: -0.25rem 0 1rem;
    padding: 0.75rem 1rem;
    border-left: 3px solid var(--accent);
    background: color-mix(in srgb, var(--accent) 7%, transparent);
    font-size: 0.9rem;
  }
  .num-panel p {
    margin: 0.3rem 0;
  }
  .range {
    font-weight: 600;
  }
  .actions {
    display: flex;
    gap: 1rem;
    align-items: center;
    flex-wrap: wrap;
  }
  .actions a {
    color: var(--accent);
  }
  .close {
    font: inherit;
    font-size: 0.85rem;
    padding: 0.3rem 0.7rem;
    min-height: 2rem;
    border: 1px solid var(--muted);
    border-radius: 0.3rem;
    background: transparent;
    color: inherit;
    cursor: pointer;
  }
  /* Fingers need taller targets than a mouse: the padding grows the button, the equal negative
     margin keeps the lines where they are. */
  @media (pointer: coarse) {
    .story.context {
      line-height: 1.8;
    }
    .num {
      padding-block: 0.35em;
      margin-block: -0.35em;
    }
    .actions a {
      padding-block: 0.7rem;
    }
    .close {
      min-height: 2.75rem;
    }
  }
  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
</style>
