<script lang="ts">
  // The globe card (plan §6.2): an orthographic globe turned to the country of birth, and to the
  // country lived in last when the drawn person moved. The picture is decorative (aria-hidden);
  // the caption says the same in words. d3-geo and the outlines load only after a draw, so
  // they stay out of the first page load.
  import { onMount, untrack } from 'svelte';
  import type { DrawnPerson } from '@marbles/engine';
  import { t } from '#lib/i18n.ts';
  import { loadWorld, type GeoModule, type WorldShape } from '#lib/world.ts';

  let { person }: { person: DrawnPerson } = $props();

  const SIZE = 240;
  const DURATION = 900;

  let geo = $state<GeoModule | null>(null);
  let world = $state<WorldShape | null>(null);
  let failed = $state(false);
  // Current centre of the view, [lon, lat]; animated towards the target.
  let centre = $state<[number, number]>([0, 20]);

  const birth = $derived(person.birth.iso3);
  const residence = $derived(person.residence.iso3);
  const moved = $derived(residence !== birth);

  const target = $derived.by((): [number, number] | null => {
    if (!world || !geo) return null;
    const a = world.points.get(birth);
    const b = world.points.get(residence);
    if (!a) return null;
    const mid = moved && b ? (geo.geoInterpolate(a, b)(0.5) as [number, number]) : a;
    // Keep the poles from filling the view.
    return [mid[0], Math.max(-55, Math.min(55, mid[1]))];
  });

  onMount(() => {
    loadWorld().then(
      (w) => {
        geo = w.geo;
        world = w.shape;
      },
      () => (failed = true),
    );
  });

  // Turn the globe to the target: smoothly, or at once with reduced motion.
  $effect(() => {
    const to = target;
    if (!to || !geo) return;
    // Read the current centre without depending on it: this effect writes it.
    const from = untrack(() => $state.snapshot(centre)) as [number, number];
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduce || (from[0] === to[0] && from[1] === to[1])) {
      centre = to;
      return;
    }
    const step = geo.geoInterpolate(from, to);
    const start = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const k = Math.min(1, (now - start) / DURATION);
      const e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
      centre = step(e) as [number, number];
      if (k < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  });

  const paths = $derived.by(() => {
    if (!geo || !world) return null;
    const projection = geo
      .geoOrthographic()
      .scale(SIZE / 2 - 2)
      .translate([SIZE / 2, SIZE / 2])
      .rotate([-centre[0], -centre[1]])
      .clipAngle(90);
    const path = geo.geoPath(projection);
    const visible = (p: [number, number]) => geo!.geoDistance(p, centre) < Math.PI / 2 - 0.05;
    const pin = (iso3: string) => {
      const p = world!.points.get(iso3);
      if (!p || !visible(p)) return null;
      const xy = projection(p);
      return xy ? { x: xy[0], y: xy[1] } : null;
    };
    return {
      sphere: path({ type: 'Sphere' }) ?? '',
      land: world.features
        .filter((f) => f.iso3 !== birth && f.iso3 !== residence)
        .map((f) => path(f.geometry) ?? '')
        .join(''),
      birth:
        path(world.byIso3.get(birth)?.geometry ?? { type: 'MultiPolygon', coordinates: [] }) ?? '',
      residence: moved
        ? (path(
            world.byIso3.get(residence)?.geometry ?? { type: 'MultiPolygon', coordinates: [] },
          ) ?? '')
        : '',
      birthPin: pin(birth),
      residencePin: moved ? pin(residence) : null,
    };
  });

  const caption = $derived(
    t('globe.caption', {
      moved: moved ? 'yes' : 'no',
      birth: person.birth.countryNameIn,
      residence: person.residence.nameIn,
      status: person.life.status,
    }),
  );
</script>

{#if !failed}
  <figure class="globe">
    <svg
      viewBox="0 0 {SIZE} {SIZE}"
      width={SIZE}
      height={SIZE}
      aria-hidden="true"
      focusable="false"
    >
      {#if paths}
        <path d={paths.sphere} class="sea" />
        <path d={paths.land} class="land" />
        <path d={paths.residence} class="residence" />
        <path d={paths.birth} class="birth" />
        {#if paths.residencePin}
          <circle cx={paths.residencePin.x} cy={paths.residencePin.y} r="4" class="pin-residence" />
        {/if}
        {#if paths.birthPin}
          <circle cx={paths.birthPin.x} cy={paths.birthPin.y} r="4" class="pin-birth" />
        {/if}
      {:else}
        <circle cx={SIZE / 2} cy={SIZE / 2} r={SIZE / 2 - 2} class="sea" />
      {/if}
    </svg>
    <figcaption>{caption}</figcaption>
  </figure>
{/if}

<style>
  /* Land stands out from the sea, and the country from the land, in both schemes. */
  figure {
    --sea: color-mix(in srgb, var(--marble-a) 34%, var(--bg));
    --land: color-mix(in srgb, var(--fg) 42%, var(--bg));
    margin: 1rem 0 1.25rem;
  }
  @media (prefers-color-scheme: dark) {
    figure {
      --sea: color-mix(in srgb, var(--marble-a) 16%, var(--bg));
      --land: color-mix(in srgb, var(--fg) 42%, var(--bg));
    }
  }
  svg {
    display: block;
    /* In rem, so it grows with the type on large displays. */
    width: 15rem;
    max-width: 100%;
    height: auto;
  }
  .sea {
    fill: var(--sea);
    stroke: var(--line);
  }
  .land {
    fill: var(--land);
    stroke: var(--bg);
    stroke-width: 0.4;
  }
  .birth {
    fill: var(--accent);
    stroke: var(--fg);
    stroke-width: 0.6;
  }
  .residence {
    fill: var(--marble-a);
    stroke: var(--fg);
    stroke-width: 0.6;
  }
  .pin-birth,
  .pin-residence {
    stroke: var(--bg);
    stroke-width: 1.5;
  }
  .pin-birth {
    fill: var(--fg);
  }
  .pin-residence {
    fill: var(--marble-b);
  }
  figcaption {
    color: var(--muted);
    font-size: 0.9rem;
    margin-top: 0.4rem;
  }
</style>
