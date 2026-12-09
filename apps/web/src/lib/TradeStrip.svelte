<script lang="ts">
  // One axis of the trade: 100 dots stacked by value, the user's marble marked. The picture is
  // decorative (aria-hidden); the caption carries the same information as text.
  let {
    label,
    note,
    values,
    mine,
    min,
    max,
    caption,
    before,
  }: {
    label: string;
    note?: string;
    values: number[];
    mine: number;
    min: number;
    max: number;
    caption: string;
    /** After a swap: the marble given up, drawn as a ring. */
    before?: number;
  } = $props();

  const W = 320;
  const R = 3;
  const BINS = 40;
  const x = (v: number) => 8 + ((Math.min(max, Math.max(min, v)) - min) / (max - min)) * (W - 16);
  const dots = $derived.by(() => {
    const height = new Array<number>(BINS).fill(0);
    return [...values]
      .sort((a, b) => a - b)
      .map((v) => {
        const b = Math.min(BINS - 1, Math.floor(((v - min) / (max - min)) * BINS));
        const level = height[b]!++;
        return { cx: x(v), level };
      });
  });
  const top = $derived(Math.max(4, ...dots.map((d) => d.level + 1)));
  const H = $derived(top * (2 * R + 1) + 22);
</script>

<figure>
  <figcaption>
    <strong>{label}</strong>
    {#if note}<span class="note">{note}</span>{/if}
  </figcaption>
  <svg viewBox="0 0 {W} {H}" width="100%" aria-hidden="true" focusable="false">
    <line x1="8" x2={W - 8} y1={H - 14} y2={H - 14} class="axis" />
    {#each dots as d, i (i)}
      <circle cx={d.cx} cy={H - 14 - R - 1 - d.level * (2 * R + 1)} r={R} class="dot" />
    {/each}
    {#if before !== undefined}
      <circle cx={x(before)} cy={H - 14} r={R + 2.5} class="before" />
    {/if}
    <line x1={x(mine)} x2={x(mine)} y1="2" y2={H - 10} class="mine-line" />
    <circle cx={x(mine)} cy={H - 14} r={R + 2.5} class="mine" />
    <text x="8" y={H - 1} class="tick">{min}</text>
    <text x={W - 8} y={H - 1} class="tick" text-anchor="end">{max}</text>
  </svg>
  <p class="caption">{caption}</p>
</figure>

<style>
  figure {
    margin: 1.25rem 0;
  }
  figcaption .note {
    display: block;
    color: var(--muted);
    font-size: 0.85rem;
  }
  svg {
    display: block;
    max-width: 30rem;
    margin: 0.4rem 0;
  }
  .axis {
    stroke: var(--line);
  }
  .dot {
    fill: var(--marble-a);
  }
  .mine-line {
    stroke: var(--fg);
    stroke-dasharray: 2 2;
  }
  .mine {
    fill: var(--fg);
  }
  .before {
    fill: var(--bg);
    stroke: var(--fg);
    stroke-width: 1.5;
  }
  .tick {
    fill: var(--muted);
    font-size: 10px;
  }
  .caption {
    margin: 0;
    font-size: 0.95rem;
  }
</style>
