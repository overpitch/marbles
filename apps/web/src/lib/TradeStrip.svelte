<script lang="ts">
  // One measure of the trade: 100 dots stacked by value, the user's marble marked. The picture is
  // decorative (aria-hidden); the caption carries the same information as text.
  // Every picture has the same plot height, and within one picture every stack has the same
  // width, so a stack's height is in proportion to its count.
  import { t } from '#lib/i18n.ts';

  let {
    label,
    note,
    values,
    mine,
    min,
    max,
    ticks,
    whole = false,
    caption,
    before,
  }: {
    label: string;
    note?: string;
    values: number[];
    mine: number;
    min: number;
    max: number;
    ticks: { at: number; text: string }[];
    /** The values are whole numbers: one stack for each, centred on it. */
    whole?: boolean;
    caption: string;
    /** After a swap: the marble given up, drawn as a ring. */
    before?: number;
  } = $props();

  const W = 320;
  const PAD = 24;
  const INNER = W - 2 * PAD;
  const PLOT = 84;
  const TOP = 4;
  /** The marker's radius, and the ring's: wider, so it shows around a marker at the same value. */
  const MARK = 4.5;
  const RING = 7.5;
  // The dots stand clear of the axis, so neither the marker nor the ring covers any.
  const FLOOR = TOP + PLOT;
  const AXIS = FLOOR + RING + 2;
  const H = AXIS + RING + 2;
  /** The widest a dot and its gap may be. */
  const PITCH = 5.6;

  const clamp = (v: number) => Math.min(max, Math.max(min, v));
  const x = (v: number) => PAD + ((clamp(v) - min) / (max - min)) * INNER;

  /** Counts per stack, for stacks `columns` dots wide. */
  function stacks(columns: number) {
    const count = whole ? 0 : Math.floor(INNER / (PITCH * columns));
    const pitch = whole
      ? Math.min(PITCH, ((INNER / (max - min)) * 0.92) / columns)
      : INNER / count / columns;
    const centres: Record<string, { cx: number; n: number }> = {};
    for (const v of values) {
      const bin = whole
        ? Math.round(clamp(v))
        : Math.min(count - 1, Math.floor(((clamp(v) - min) / (max - min)) * count));
      const cx = whole ? x(bin) : PAD + ((bin + 0.5) * INNER) / count;
      (centres[bin] ??= { cx, n: 0 }).n++;
    }
    return { pitch, stacks: Object.values(centres) };
  }

  const picture = $derived.by(() => {
    for (let columns = 1; ; columns++) {
      const s = stacks(columns);
      const tallest = Math.max(0, ...s.stacks.map((b) => Math.ceil(b.n / columns)));
      if (tallest * s.pitch > PLOT && columns < 12) continue;
      const dots = s.stacks.flatMap((b) =>
        Array.from({ length: b.n }, (_, i) => ({
          cx: b.cx + ((i % columns) - (columns - 1) / 2) * s.pitch,
          cy: FLOOR - (Math.floor(i / columns) + 0.5) * s.pitch,
        })),
      );
      return { dots, r: s.pitch * 0.43 };
    }
  });
  const percent = (v: number) => `${(x(v) / W) * 100}%`;
</script>

<figure>
  <figcaption>
    <strong>{label}</strong>
    {#if note}<span class="note">{note}</span>{/if}
  </figcaption>
  <div class="plot" aria-hidden="true">
    <span class="yours" style:left={percent(mine)}>{t('trade.yours')}</span>
    <svg viewBox="0 0 {W} {H}" width="100%" aria-hidden="true" focusable="false">
      <line x1={PAD / 2} x2={W - PAD / 2} y1={AXIS} y2={AXIS} class="axis" />
      {#each ticks as tick (tick.at)}
        <line x1={x(tick.at)} x2={x(tick.at)} y1={AXIS} y2={AXIS + 4} class="axis" />
      {/each}
      {#each picture.dots as d, i (i)}
        <circle cx={d.cx} cy={d.cy} r={picture.r} class="dot" />
      {/each}
      <line x1={x(mine)} x2={x(mine)} y1="0" y2={AXIS} class="mine-line" />
      {#if before !== undefined}
        <circle cx={x(before)} cy={AXIS} r={RING} class="before" />
      {/if}
      <circle cx={x(mine)} cy={AXIS} r={MARK} class="mine" />
    </svg>
    <div class="ticks">
      {#each ticks as tick (tick.at)}
        <span style:left={percent(tick.at)}>{tick.text}</span>
      {/each}
    </div>
  </div>
  <p class="caption">{caption}</p>
</figure>

<style>
  figure {
    margin: 0;
    padding-bottom: 2rem;
    /* Heading, picture and caption share rows with the figure beside, so the pictures line up. */
    display: grid;
    grid-row: span 3;
    grid-template-rows: subgrid;
    grid-template-columns: minmax(0, 1fr);
  }
  figcaption .note {
    display: block;
    color: var(--muted);
    font-size: 0.9rem;
  }
  .plot {
    position: relative;
    width: 100%;
    max-width: 34rem;
    align-self: end;
    padding-top: 1.75rem;
  }
  svg {
    display: block;
  }
  .yours {
    position: absolute;
    top: 0.4rem;
    transform: translateX(-50%);
    font-size: 0.8rem;
    font-weight: 600;
    line-height: 1.35rem;
  }
  .ticks {
    position: relative;
    height: 1.4rem;
    margin-bottom: 0.4rem;
    color: var(--muted);
    font-size: 0.8rem;
    line-height: 1.4rem;
  }
  .ticks span {
    position: absolute;
    transform: translateX(-50%);
    white-space: nowrap;
  }
  .axis {
    stroke: var(--muted);
    stroke-width: 0.75;
  }
  .dot {
    fill: var(--dot);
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
  .caption {
    margin: 0;
    font-size: 0.95rem;
  }
</style>
