<script lang="ts" module>
  // A glass jar packed with marbles: decorative (the text beside it says what it stands for).
  // The layout is fixed, from a seeded generator, so the prerendered page and the browser agree.
  const W = 240;
  const H = 300;
  // The open mouth's top edge, less a margin: the jar has no lid, so nothing sits above it.
  const TOP = 26;
  const R = 9;
  // Inside of the jar's body, where the marbles sit.
  const BODY = { x0: 22, x1: 218, y0: 78, y1: 288 };
  const FILL_TOP = 96;
  const COLOURS = 6;
  const COLOUR_IDS = Array.from({ length: COLOURS }, (_, i) => i);

  function rng(seed: number) {
    let s = seed >>> 0;
    return () => {
      s = (s + 0x6d2b79f5) >>> 0;
      let t = s;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  interface Marble {
    x: number;
    y: number;
    r: number;
    c: number;
  }

  function pack(): Marble[] {
    const rand = rng(0x6a72);
    const out: Marble[] = [];
    const dy = R * Math.sqrt(3);
    let row = 0;
    for (let y = BODY.y1 - R - 1; y > FILL_TOP; y -= dy, row++) {
      const offset = row % 2 ? R : 0;
      for (let x = BODY.x0 + R + 1 + offset; x <= BODY.x1 - R - 1; x += 2 * R) {
        // One decimal is plenty at this size, and keeps the page's markup small.
        const d1 = (v: number) => Math.round(v * 10) / 10;
        out.push({
          x: d1(x + (rand() - 0.5) * 1.6),
          y: d1(y + (rand() - 0.5) * 1.6),
          r: d1(R - 0.4 - rand() * 0.6),
          c: Math.floor(rand() * COLOURS),
        });
      }
    }
    return out;
  }

  const MARBLES = pack();
  // One marble near the top, set apart: the one that will be drawn.
  const CHOSEN = MARBLES.reduce((best, m) =>
    Math.abs(m.x - W / 2) + (m.y - FILL_TOP) * 2 <
    Math.abs(best.x - W / 2) + (best.y - FILL_TOP) * 2
      ? m
      : best,
  );
</script>

<svg
  class="jar"
  viewBox="0 {TOP} {W} {H - TOP}"
  aria-hidden="true"
  focusable="false"
  xmlns="http://www.w3.org/2000/svg"
>
  <defs>
    {#each COLOUR_IDS as i (i)}
      <radialGradient id="jar-m{i}" cx="35%" cy="30%" r="75%">
        <stop offset="0%" stop-color="#fff" stop-opacity="0.9" />
        <stop offset="22%" class="hi c{i}" />
        <stop offset="100%" class="lo c{i}" />
      </radialGradient>
    {/each}
    <clipPath id="jar-inside">
      <rect x={BODY.x0} y={BODY.y0} width={BODY.x1 - BODY.x0} height={BODY.y1 - BODY.y0} rx="26" />
    </clipPath>
  </defs>

  <!-- The glass: body, shoulders and neck. -->
  <path
    class="glass"
    d="M70 40 H170 V58 C170 66 216 70 216 96 V262 C216 280 204 292 186 292 H54 C36 292 24 280 24 262 V96 C24 70 70 66 70 58 Z"
  />
  <g clip-path="url(#jar-inside)">
    {#each MARBLES as m, i (i)}
      {#if m !== CHOSEN}
        <circle cx={m.x} cy={m.y} r={m.r} fill="url(#jar-m{m.c})" />
      {/if}
    {/each}
  </g>
  <circle class="chosen" cx={CHOSEN.x} cy={CHOSEN.y} r={R + 0.5} fill="url(#jar-m0)" />
  <!-- Reflections on the glass, then the open mouth: no lid, so a marble can come out. -->
  <path class="shine" d="M40 110 V250" />
  <path class="shine thin" d="M200 120 V170" />
  <ellipse class="mouth" cx="120" cy="40" rx="52" ry="7" />
</svg>

<style>
  .jar {
    display: block;
    width: min(100%, 21rem);
    height: auto;
    margin: 0 auto;
  }
  .glass {
    fill: color-mix(in srgb, var(--marble-a) 10%, transparent);
    stroke: var(--muted);
    stroke-width: 2.5;
  }
  .shine {
    stroke: #fff;
    stroke-opacity: 0.55;
    stroke-width: 6;
    stroke-linecap: round;
    fill: none;
  }
  .shine.thin {
    stroke-width: 3;
  }
  .mouth {
    fill: color-mix(in srgb, var(--muted) 22%, var(--bg));
    stroke: var(--muted);
    stroke-width: 2.5;
  }
  .chosen {
    stroke: var(--fg);
    stroke-width: 1.5;
    transform-box: fill-box;
    transform-origin: center;
    animation: lift 3.2s ease-in-out infinite;
  }
  @keyframes lift {
    0%,
    100% {
      transform: translateY(0);
    }
    50% {
      transform: translateY(-5px);
    }
  }
  /* Six marble colours, a light and a dark stop each; softer in dark mode. */
  .hi.c0 {
    stop-color: #8fb3d9;
  }
  .lo.c0 {
    stop-color: #2f5d8a;
  }
  .hi.c1 {
    stop-color: #f2b880;
  }
  .lo.c1 {
    stop-color: #b5611f;
  }
  .hi.c2 {
    stop-color: #9fd3a8;
  }
  .lo.c2 {
    stop-color: #2f7a43;
  }
  .hi.c3 {
    stop-color: #e79a9a;
  }
  .lo.c3 {
    stop-color: #a33a3a;
  }
  .hi.c4 {
    stop-color: #c7b4e6;
  }
  .lo.c4 {
    stop-color: #5d4594;
  }
  .hi.c5 {
    stop-color: #f0db7a;
  }
  .lo.c5 {
    stop-color: #a88a12;
  }
  @media (prefers-color-scheme: dark) {
    .shine {
      stroke-opacity: 0.25;
    }
  }
</style>
