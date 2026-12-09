<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { asset, resolve } from '$app/paths';
  import {
    bankRecord,
    bankSeed,
    contextFor,
    drawBirthplace,
    drawPerson,
    freshSeed,
    tradeAxes,
    tradePick,
    tradeSample,
    UnsupportedBirthYearError,
    type DrawnPerson,
    type Manifest,
    type TradeBank,
  } from '@marbles/engine';
  import {
    renderBirthplace,
    renderCards,
    renderStory,
    type DataCard,
    type StoryBlock,
  } from '@marbles/content';
  import { dataUrl, getData } from '#lib/data.ts';
  import DataCards from '#lib/DataCards.svelte';
  import GlobeCard from '#lib/GlobeCard.svelte';
  import MarbleJar from '#lib/MarbleJar.svelte';
  import Story from '#lib/Story.svelte';
  import TradePanel from '#lib/TradePanel.svelte';
  import { t } from '#lib/i18n.ts';

  let manifest = $state<Manifest | null>(null);
  let portrait = $state(false);
  let loadError = $state(false);
  let yearInput = $state('');
  let error = $state<string | null>(null);
  let busy = $state(false);
  // The draw lives only in memory: nothing about the user leaves the device or enters the URL.
  let person = $state<DrawnPerson | null>(null);
  let story = $state<StoryBlock[]>([]);
  // The story's first sentence (country and year), shown while the country's shard loads.
  let early = $state<StoryBlock | null>(null);
  const cards = $derived<DataCard[]>(person ? renderCards(person, story, t) : []);
  let resultHeading = $state<HTMLHeadingElement | null>(null);
  // The trade: 100 of the birth year's bank, chosen with the draw's seed; one swap per draw.
  let bank = $state<TradeBank | null>(null);
  let indices = $state<number[]>([]);
  let swapped = $state(false);
  // After the swap: the marble given up, and the new one's place among the 100.
  let gaveUp = $state<DrawnPerson | null>(null);
  let pick = $state(0);

  const sources = $derived(
    person && manifest ? manifest.sources.filter((s) => person!.sources.includes(s.id)) : [],
  );

  onMount(() => {
    const data = getData();
    data.manifest().then(
      (m: Manifest) => (manifest = m),
      () => (loadError = true),
    );
    // Every draw needs core.json: start it now (the page preloads both, see <svelte:head>).
    // The portrait waits for it, so its bytes do not slow the first draw on a slow network.
    data.core().then(
      () => (portrait = true),
      () => (portrait = true),
    );
  });

  /** Counts draws, so a trade bank that arrives after a newer draw is dropped. */
  let drawCount = 0;

  function validate(m: Manifest): number | null {
    const trimmed = yearInput.trim();
    if (!/^\d{4}$/.test(trimmed)) {
      error = t('form.error.notAYear');
      return null;
    }
    const year = Number(trimmed);
    if (year < m.minBirthYear) {
      error = t('form.error.notYetSupported', { min: String(m.minBirthYear) });
      return null;
    }
    if (year > m.referenceYear) {
      error = t('form.error.future', { max: String(m.referenceYear) });
      return null;
    }
    error = null;
    return year;
  }

  async function draw(event?: SubmitEvent) {
    event?.preventDefault();
    if (!manifest || busy) return;
    const birthYear = validate(manifest);
    if (birthYear === null) return;
    busy = true;
    let drawn = false;
    const id = ++drawCount;
    try {
      const data = getData();
      const seed = freshSeed();
      // The birthplace needs core.json only; on a slow network the shard takes seconds more.
      drawBirthplace(data, { seed, birthYear }).then(
        (place) => {
          if (busy && id === drawCount) early = renderBirthplace(place, t);
        },
        () => {},
      );
      const p = await drawPerson(data, { seed, birthYear });
      const stats = await contextFor(data, p);
      person = p;
      story = renderStory(p, stats, manifest, t);
      bank = null;
      indices = [];
      swapped = false;
      gaveUp = null;
      drawn = true;
      // The trade's bank is not needed for the story: fetch it once the story is shown.
      if (data.trade && `trade/${birthYear}.json` in manifest.shards) {
        data.trade(birthYear).then(
          (b) => {
            if (id !== drawCount) return;
            bank = b;
            indices = tradeSample(p.seed, b.n);
          },
          () => {},
        );
      }
    } catch (e) {
      if (e instanceof UnsupportedBirthYearError) {
        error = t('form.error.notYetSupported', { min: String(e.minBirthYear) });
      } else {
        loadError = true;
        throw e;
      }
    } finally {
      busy = false;
      early = null;
    }
    if (drawn) {
      // The result renders once `busy` clears; move focus there so screen readers land on it.
      await tick();
      resultHeading?.focus();
    }
  }

  async function swap() {
    if (!manifest || !person || !bank || swapped || busy) return;
    const k = tradePick(person.seed, indices.length);
    const i = indices[k]!;
    busy = true;
    try {
      const data = getData();
      const p = await drawPerson(data, {
        seed: bankSeed(bank.birthYear, i),
        birthYear: bank.birthYear,
      });
      // The replay must reproduce the bank exactly (plan §5.6); a mismatch is a bug.
      const want = bankRecord(bank, i);
      const got = tradeAxes(p);
      if (JSON.stringify(want) !== JSON.stringify(got)) {
        console.error('trade replay mismatch', { seed: p.seed, want, got });
      }
      const stats = await contextFor(data, p);
      gaveUp = person;
      pick = k;
      person = p;
      story = renderStory(p, stats, manifest, t);
      swapped = true;
    } finally {
      busy = false;
    }
    await tick();
    resultHeading?.focus();
  }
</script>

<svelte:head>
  <!-- Fetched in parallel with the scripts: the draw button waits for the manifest, every draw
       needs core.json. -->
  <link rel="preload" href={dataUrl('manifest.json')} as="fetch" crossorigin="anonymous" />
  <link rel="preload" href={dataUrl('core.json')} as="fetch" crossorigin="anonymous" />
</svelte:head>

<main>
  <header class="brand">
    <h1>{t('app.title')}</h1>
    <p class="tagline">{t('app.tagline')}</p>
    <MarbleJar />
  </header>

  <section class="lottery" aria-labelledby="lottery-heading">
    <div class="portrait">
      {#if portrait}
        <img
          src={asset('img/buffett-portrait.webp')}
          alt="Warren Buffett, in a watercolor portrait"
          width="288"
          height="383"
          decoding="async"
        />
      {/if}
    </div>
    <h2 id="lottery-heading">{t('app.lottery.heading')}</h2>
    <p>{t('app.lottery.body1')}</p>
    <p>{t('app.lottery.body2')}</p>
    <p class="note">
      {t('app.lottery.source')}
      {t('app.lottery.noConnection')}
    </p>
  </section>

  <div class="start">
    <p>{t('app.lottery.marbles')}</p>
    <p>{t('app.intro')}</p>

    <form onsubmit={draw} novalidate>
      <label for="birth-year">{t('form.label')}</label>
      <div class="row">
        <input
          id="birth-year"
          name="birth-year"
          type="text"
          inputmode="numeric"
          autocomplete="bday-year"
          maxlength="4"
          placeholder="1962"
          bind:value={yearInput}
          aria-describedby="birth-year-hint{error ? ' birth-year-error' : ''}"
          aria-invalid={error ? 'true' : undefined}
        />
        <button type="submit" disabled={!manifest || busy}>
          {person ? t('form.drawAgain') : t('form.submit')}
        </button>
      </div>
      <p id="birth-year-hint" class="hint">
        {#if manifest}
          {t('form.hint', {
            min: String(manifest.minBirthYear),
            max: String(manifest.referenceYear),
          })}
        {/if}
      </p>
      {#if error}
        <p id="birth-year-error" class="error" role="alert">{error}</p>
      {/if}
      {#if loadError}
        <p class="error" role="alert">{t('draw.loadError')}</p>
      {/if}
    </form>
  </div>

  <section class="result" aria-live="polite" aria-busy={busy}>
    {#if busy}
      {#if early}
        <div data-early><Story blocks={[early]} /></div>
      {/if}
      <p class="hint">{early ? t('draw.loadingRest') : t('draw.loading')}</p>
    {:else if person}
      <article>
        <h2 tabindex="-1" bind:this={resultHeading}>
          {swapped ? t('trade.newHeading') : t('draw.heading')}
        </h2>
        {#if swapped}<p class="hint">{t('trade.swapped')}</p>{/if}
        <GlobeCard {person} />
        <Story blocks={story} />
        <DataCards {cards} />
        {#if bank && !swapped}
          <TradePanel {person} {bank} {indices} onswap={swap} />
        {:else if swapped}
          {#if bank && gaveUp}
            <TradePanel {person} {bank} {indices} {gaveUp} {pick} />
          {/if}
          <p class="hint">{t('trade.used')}</p>
        {/if}
        <details>
          <summary>{t('draw.sourcesHeading')}</summary>
          <ul>
            {#each sources as s (s.id)}
              <li>
                {s.citation} <a href={s.url} rel="external noopener">{s.title}</a>. {s.license}.
              </li>
            {/each}
          </ul>
          <p class="hint">{t('draw.seed', { seed: String(person.seed), build: person.build })}</p>
        </details>
      </article>
    {/if}
  </section>

  <footer>
    <p class="note">{t('app.earlyBuild')}</p>
    <a href={resolve('/methodology')}>{t('app.methodologyLink')}</a>
  </footer>
</main>

<style>
  main {
    max-width: 40rem;
    margin: 0 auto;
    padding: 1.5rem 1.25rem 4rem;
  }
  /* Phones: a smaller jar, so the title and the start of Buffett's test show on the first screen. */
  @media (max-width: 39.99rem) {
    .brand :global(.jar) {
      width: min(60%, 13rem);
    }
  }
  /* Tablets: the jar sits beside the title, so Buffett's test starts higher up. */
  @media (min-width: 40rem) and (max-width: 61.99rem) {
    .brand {
      display: grid;
      grid-template-columns: 13rem 1fr;
      grid-template-rows: auto auto;
      column-gap: 2rem;
      align-items: center;
    }
    .brand :global(.jar) {
      grid-column: 1;
      grid-row: 1 / 3;
    }
    .brand h1 {
      grid-column: 2;
      grid-row: 1;
    }
    .brand .tagline {
      grid-column: 2;
      grid-row: 2;
    }
    .brand h1,
    .brand .tagline {
      text-align: left;
    }
    .brand h1 {
      align-self: end;
      margin: 0;
    }
    .brand .tagline {
      align-self: start;
    }
  }
  /* Wider screens put the splash side by side, so it fits without scrolling: the jar and title
     stay in view on the left; Buffett's test, the start and the story run beside them. */
  @media (min-width: 62rem) {
    main {
      max-width: none;
      display: grid;
      grid-template-columns: minmax(17rem, 22rem) minmax(0, 40rem);
      grid-template-areas:
        'brand lottery'
        'brand start'
        'brand result'
        'brand footer';
      grid-template-rows: auto auto auto 1fr;
      justify-content: center;
      column-gap: 3.5rem;
      padding: 2rem 2rem 4rem;
    }
    .brand {
      grid-area: brand;
      position: sticky;
      top: 2rem;
      align-self: start;
    }
    main .lottery {
      grid-area: lottery;
      margin: 0;
    }
    /* The title's top lines up with the top of Buffett's test. */
    .brand h1 {
      margin-top: 0;
      line-height: 1.1;
    }
    .start {
      grid-area: start;
    }
    .result {
      grid-area: result;
    }
    footer {
      grid-area: footer;
    }
  }
  @media (min-width: 75rem) {
    main {
      grid-template-columns: minmax(14rem, 21rem) minmax(0, 32rem) minmax(16rem, 26rem);
      grid-template-areas:
        'brand lottery start'
        'brand result result'
        'brand footer footer';
      grid-template-rows: auto auto 1fr;
      column-gap: clamp(2rem, 3vw, 3rem);
    }
    /* Centred in the row, so its middle lines up with the jar's and Buffett's test. */
    .start {
      align-self: center;
    }
    .start > p:first-child {
      margin-top: 0;
    }
    .start form {
      margin-bottom: 0;
    }
    .result,
    footer {
      max-width: 44rem;
    }
  }
  h1 {
    font-size: 2.4rem;
    margin: 0.75rem 0 0.25rem;
    letter-spacing: -0.01em;
    text-align: center;
  }
  .tagline {
    font-size: 1.2rem;
    margin-top: 0;
    text-align: center;
  }
  .lottery {
    margin: 1.75rem 0;
    padding: 1rem 1.25rem;
    border-left: 4px solid var(--marble-a);
    background: color-mix(in srgb, var(--marble-a) 8%, transparent);
    border-radius: 0 0.5rem 0.5rem 0;
  }
  .lottery::after {
    content: '';
    display: block;
    clear: both;
  }
  /* The painting on its white paper, shown whole, like a print. */
  .portrait {
    float: right;
    width: 9rem;
    aspect-ratio: 288 / 383;
    margin: 0 0 0.75rem 1.25rem;
    background: #fff;
    border-radius: 0.25rem;
    box-shadow: 0 1px 4px rgb(0 0 0 / 0.18);
    overflow: hidden;
  }
  .portrait img {
    display: block;
    width: 100%;
    height: 100%;
  }
  @media (max-width: 30rem) {
    .portrait {
      width: 6.5rem;
      margin-left: 0.9rem;
    }
  }
  .lottery h2 {
    margin-top: 0;
    font-size: 1.15rem;
  }
  .lottery p:last-child {
    margin-bottom: 0;
  }
  .note,
  .hint {
    color: var(--muted);
    font-size: 0.9rem;
  }
  form {
    margin: 2rem 0;
    padding: 1.25rem 0;
    border-top: 1px solid var(--line);
    border-bottom: 1px solid var(--line);
  }
  label {
    display: block;
    font-weight: 600;
    margin-bottom: 0.4rem;
  }
  .row {
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
  }
  input {
    font: inherit;
    font-size: 1.1rem;
    width: 6.5rem;
    padding: 0.6rem 0.7rem;
    border: 1px solid var(--muted);
    border-radius: 0.4rem;
    background: transparent;
    color: inherit;
  }
  /* A suggestion, not a value: clearly lighter than typed text and the hint below. */
  input::placeholder {
    color: color-mix(in srgb, var(--fg) 30%, var(--bg));
    font-style: italic;
    opacity: 1;
  }
  input[aria-invalid='true'] {
    border-color: var(--error);
  }
  button {
    font: inherit;
    font-weight: 600;
    padding: 0.6rem 1rem;
    min-height: 2.75rem;
    border: 0;
    border-radius: 0.4rem;
    background: var(--accent);
    color: var(--bg);
    cursor: pointer;
  }
  button:disabled {
    opacity: 0.6;
    cursor: default;
  }
  .error {
    color: var(--error);
    font-weight: 600;
  }
  h2 {
    font-size: 1.25rem;
  }
  footer {
    margin-top: 3rem;
    padding-top: 1rem;
    border-top: 1px solid var(--line);
    font-size: 0.9rem;
  }
  details {
    margin-top: 2rem;
    font-size: 0.9rem;
  }
  summary {
    cursor: pointer;
    color: var(--muted);
  }
  a {
    color: var(--accent);
  }
</style>
