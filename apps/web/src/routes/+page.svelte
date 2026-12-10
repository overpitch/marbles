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
  import PageHead from '#lib/PageHead.svelte';
  import Story from '#lib/Story.svelte';
  import TradePanel from '#lib/TradePanel.svelte';
  import { t } from '#lib/i18n.ts';

  let manifest = $state<Manifest | null>(null);
  let portrait = $state(false);
  let loadError = $state(false);
  let yearInput = $state('');
  let error = $state<string | null>(null);
  let busy = $state(false);
  // The draw lives only in memory: nothing about the user is stored or enters the page's URL. The
  // host sees which data files are fetched: the drawn country's, and the birth year's trade bank.
  let person = $state<DrawnPerson | null>(null);
  let story = $state<StoryBlock[]>([]);
  // The story's first sentence (country and year), shown while the country's shard loads.
  let early = $state<StoryBlock | null>(null);
  const cards = $derived<DataCard[]>(person ? renderCards(person, story, t) : []);
  let resultHeading = $state<HTMLHeadingElement | null>(null);
  let yearField = $state<HTMLInputElement | null>(null);
  // The trade: 100 of the birth year's bank, chosen with the draw's seed; one swap per draw.
  let bank = $state<TradeBank | null>(null);
  let indices = $state<number[]>([]);
  let swapped = $state(false);
  // After the swap: the marble given up, and the new one's place among the 100.
  let gaveUp = $state<DrawnPerson | null>(null);
  let pick = $state(0);

  // From the first draw on, the splash folds away and the result takes the top of the page.
  const started = $derived(busy || person !== null);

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
      await showResult();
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
    await showResult();
  }

  /** From the end of the result: the same year again, whatever the field says by now. */
  async function drawAgain() {
    if (!person) return;
    yearInput = String(person.birthYear);
    await draw();
  }

  /** From the end of the result: back to the field, its year selected for typing over. */
  function changeYear() {
    yearField?.focus();
    yearField?.select();
  }

  /** The result renders once `busy` clears: bring it to the top of the view, and move focus to
   * its heading so screen readers land on it. */
  async function showResult() {
    await tick();
    resultHeading?.focus({ preventScroll: true });
    resultHeading?.scrollIntoView({ block: 'start' });
  }
</script>

<PageHead title={t('app.title')} description={t('share.description')} path="" />
<svelte:head>
  <!-- Fetched in parallel with the scripts: the draw button waits for the manifest, every draw
       needs core.json. -->
  <link rel="preload" href={dataUrl('manifest.json')} as="fetch" crossorigin="anonymous" />
  <link rel="preload" href={dataUrl('core.json')} as="fetch" crossorigin="anonymous" />
</svelte:head>

<main class:started>
  <div class="side">
    <header class="brand">
      <h1>{t('app.title')}</h1>
      <p class="tagline">{t('app.tagline')}</p>
      <MarbleJar />
    </header>

    {#snippet portraitImage()}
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
    {/snippet}
    {#snippet lotteryText()}
      <p>{t('app.lottery.body1')}</p>
      <p>{t('app.lottery.body2')}</p>
      <p class="note">
        {t('app.lottery.source')}
        {t('app.lottery.noConnection')}
      </p>
    {/snippet}
    {#if started}
      <details class="lottery folded">
        <summary>{t('app.lottery.heading')}</summary>
        <div class="told">
          {@render portraitImage()}
          <div class="opening"><p>{t('app.lottery.lead')}</p></div>
          <div class="words">{@render lotteryText()}</div>
        </div>
      </details>
    {:else}
      <section class="lottery" aria-labelledby="lottery-heading">
        <div class="told">
          {@render portraitImage()}
          <div class="opening">
            <h2 id="lottery-heading">{t('app.lottery.heading')}</h2>
            <p>{t('app.lottery.lead')}</p>
          </div>
          <div class="words">{@render lotteryText()}</div>
        </div>
      </section>
    {/if}

    <div class="start">
      {#if !started}
        <p class="try">{t('app.lottery.marbles')}</p>
        <p class="intro">{t('app.intro')}</p>
      {/if}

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
            bind:this={yearField}
            aria-describedby="birth-year-hint birth-year-privacy{error ? ' birth-year-error' : ''}"
            aria-invalid={error ? 'true' : undefined}
          />
          <!-- One filled button at a time: after a draw, the next step is at the end of the result. -->
          <button type="submit" class:quiet={person !== null} disabled={!manifest || busy}>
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
        <p class="hint privacy">
          <!-- Read out with the field; the rest is there to read on. -->
          <span id="birth-year-privacy">{t('form.privacy')}</span>
          {#if !started}{t('form.privacyHost')}{/if}
          <a href="{resolve('/methodology')}#privacy">{t('form.privacyLink')}</a>
        </p>
        {#if error}
          <p id="birth-year-error" class="error" role="alert">{error}</p>
        {/if}
        {#if loadError}
          <p class="error" role="alert">{t('draw.loadError')}</p>
        {/if}
      </form>
    </div>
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
        <div class="globe-cell"><GlobeCard {person} /></div>
        <div class="story-cell"><Story blocks={story} /></div>
        <div class="cards-cell"><DataCards {cards} /></div>
        <div class="trade-cell">
          {#if bank && !swapped}
            <TradePanel {person} {bank} {indices} onswap={swap} />
          {:else if swapped}
            {#if bank && gaveUp}
              <TradePanel {person} {bank} {indices} {gaveUp} {pick} />
            {/if}
            <p class="hint">{t('trade.used')}</p>
          {/if}
        </div>
        <p class="again">
          <button type="button" class:quiet={!swapped} onclick={drawAgain}>
            {t('draw.again', { birthYear: String(person.birthYear) })}
          </button>
          <button type="button" class="link" onclick={changeYear}>{t('draw.changeYear')}</button>
        </p>
        <details class="sources">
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
  /* Only a box of its own beside a result on wide screens (below). */
  .side {
    display: contents;
  }
  /* Phones and tablets: a small jar beside the title, then the form, so the first screen says what
     to do. Buffett's test follows, and the invitation that refers back to it closes the page.
     Only text moves: the keyboard order is the same as in the markup. */
  @media (max-width: 61.99rem) {
    .brand {
      display: grid;
      grid-template-columns: clamp(6rem, 30vw, 13rem) 1fr;
      grid-template-rows: auto auto;
      column-gap: clamp(1rem, 4vw, 2rem);
      align-items: center;
    }
    .brand :global(.jar) {
      grid-column: 1;
      grid-row: 1 / 3;
    }
    .brand h1 {
      grid-column: 2;
      grid-row: 1;
      align-self: end;
      margin: 0;
      line-height: 1.2;
    }
    .brand .tagline {
      grid-column: 2;
      grid-row: 2;
      align-self: start;
      margin-bottom: 0;
    }
    .brand h1,
    .brand .tagline {
      text-align: left;
    }
    main:not(.started) {
      display: flex;
      flex-direction: column;
    }
    main:not(.started) .start {
      display: contents;
    }
    main:not(.started) .lottery,
    .try {
      order: 1;
    }
    main:not(.started) .result,
    main:not(.started) footer {
      order: 2;
    }
    .intro {
      margin: 1.25rem 0 0;
    }
    main:not(.started) form {
      margin: 0;
      padding-top: 1.25rem;
      border-top: 0;
    }
    .try {
      margin: 0;
    }
  }
  @media (max-width: 39.99rem) {
    .brand .tagline {
      font-size: 1.05rem;
      line-height: 1.4;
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
    /* After a draw: the title, a smaller jar, Buffett's test folded to a line and the form stay
       in view on the left; the result starts at the top beside them. */
    main.started {
      grid-template-columns: minmax(14rem, 18rem) minmax(0, 44rem);
      grid-template-areas:
        'side result'
        'side footer';
      grid-template-rows: auto 1fr;
    }
    .started .side {
      grid-area: side;
      display: block;
      position: sticky;
      top: 1.5rem;
      align-self: start;
      /* Room for focus rings inside the scrolling box. */
      box-sizing: border-box;
      max-height: calc(100vh - 3rem);
      margin: -0.5rem;
      padding: 0.5rem;
      overflow-y: auto;
    }
    .started .brand {
      position: static;
    }
    .started .brand :global(.jar) {
      width: min(60%, 12rem);
    }
    main.started .lottery {
      margin-top: 1.25rem;
    }
    .started form {
      margin-top: 1.5rem;
      border-bottom: 0;
    }
  }
  /* Two columns have no room for the form beside Buffett's test: it goes above, as on phones. */
  @media (min-width: 62rem) and (max-width: 74.99rem) {
    main:not(.started) {
      grid-template-areas:
        'brand intro'
        'brand form'
        'brand lottery'
        'brand try'
        'brand result'
        'brand footer';
      grid-template-rows: auto auto auto auto auto 1fr;
    }
    main:not(.started) .start {
      display: contents;
    }
    main:not(.started) .intro {
      grid-area: intro;
      margin-top: 0;
    }
    main:not(.started) form {
      grid-area: form;
      margin: 0 0 1.75rem;
      padding-top: 0.5rem;
      border-top: 0;
    }
    .try {
      grid-area: try;
      margin: 1.25rem 0 0;
    }
  }
  @media (min-width: 75rem) {
    main {
      grid-template-columns: minmax(14rem, 21rem) minmax(28rem, 32rem) minmax(16rem, 26rem);
      grid-template-areas:
        'brand lottery start'
        'brand result result'
        'brand footer footer';
      grid-template-rows: auto auto 1fr;
      column-gap: clamp(2rem, 3vw, 3rem);
    }
    /* Its own height, also when the form's column is taller. */
    main .lottery {
      align-self: start;
    }
    /* Its first line is level with the heading of Buffett's test. */
    main:not(.started) .start {
      align-self: start;
      padding-top: 1rem;
    }
    .start > p:first-child {
      margin-top: 0;
    }
    .start form {
      margin-bottom: 0;
      border-bottom: 0;
    }
    footer .note {
      max-width: 44rem;
    }
    /* The story with the globe and the data cards beside it, then the trade across both. */
    main.started {
      grid-template-columns: minmax(14rem, 19rem) minmax(0, 63rem);
      grid-template-areas:
        'side result'
        'side footer';
      grid-template-rows: auto 1fr;
    }
    article {
      display: grid;
      grid-template-columns: minmax(0, 33fr) minmax(0, 26fr);
      grid-template-areas:
        'heading heading'
        'swapped swapped'
        'story globe'
        'story cards'
        'trade trade'
        'again again'
        'sources sources';
      grid-template-rows: auto auto auto 1fr auto auto auto;
      column-gap: clamp(2rem, 3vw, 3rem);
    }
    article > h2 {
      grid-area: heading;
      margin-bottom: 0.75rem;
    }
    article > .hint {
      grid-area: swapped;
      margin: -0.25rem 0 0.75rem;
    }
    .story-cell :global([data-block='birth']) {
      margin-top: 0;
    }
    .globe-cell :global(figure) {
      margin-top: 0.25rem;
    }
    .globe-cell {
      grid-area: globe;
    }
    .story-cell {
      grid-area: story;
    }
    .cards-cell {
      grid-area: cards;
    }
    .trade-cell {
      grid-area: trade;
    }
    .again {
      grid-area: again;
    }
    .sources {
      grid-area: sources;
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
    container-type: inline-size;
  }
  /* The heading and first sentence beside the portrait, then the text at its full measure; where there is room, the
     portrait has a column of its own. Either way every line of text is equally long. */
  .told {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas:
      'opening portrait'
      'words words';
    column-gap: 1.25rem;
  }
  .opening {
    grid-area: opening;
  }
  .opening p {
    margin: 0.5rem 0 0;
  }
  .words {
    grid-area: words;
  }
  .words > p:first-child {
    margin-top: 1rem;
  }
  @container (min-width: 34rem) {
    .told {
      grid-template-areas:
        'opening portrait'
        'words portrait';
      grid-template-rows: auto 1fr;
    }
  }
  /* The painting on its white paper, shown whole, like a print. */
  .portrait {
    grid-area: portrait;
    width: 6.5rem;
    aspect-ratio: 288 / 383;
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
  @container (min-width: 34rem) {
    .portrait {
      width: 9rem;
    }
  }
  /* On a dark page the white paper is bright enough: an edge in place of the shadow. */
  @media (prefers-color-scheme: dark) {
    .portrait {
      box-shadow: 0 0 0 1px var(--line);
    }
  }
  .lottery h2 {
    margin: 0;
    font-size: 1.25rem;
    line-height: 1.3;
  }
  .lottery p:last-child {
    margin-bottom: 0;
  }
  .lottery.folded {
    font-size: 1rem;
    padding-block: 0;
  }
  .folded summary {
    min-height: 2.75rem;
    box-sizing: border-box;
    padding: 0.6rem 0;
    font-weight: 600;
  }
  .folded[open] {
    padding-bottom: 1rem;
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
  button.quiet {
    background: transparent;
    color: var(--accent);
    box-shadow: inset 0 0 0 1.5px var(--accent);
  }
  button.link {
    padding-inline: 0;
    background: none;
    color: var(--accent);
    font-weight: 400;
    text-decoration: underline;
  }
  .again {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem 1.25rem;
    margin: 1.5rem 0 0;
  }
  .error {
    color: var(--error);
    font-weight: 600;
  }
  .result h2 {
    margin-top: 0;
    font-size: 1.5rem;
    line-height: 1.3;
    scroll-margin-top: 2rem;
  }
  /* It takes focus from the script after a draw and is not in the tab order: no ring needed. */
  .result h2:focus-visible {
    outline: none;
  }
  footer {
    margin-top: 3rem;
    padding-top: 1rem;
    border-top: 1px solid var(--line);
    font-size: 0.9rem;
  }
  /* The promise about the birth year sits where the user decides whether to enter it. */
  #birth-year-hint,
  .privacy {
    margin: 0.6rem 0 0;
  }
  /* Like the data cards. */
  .sources {
    margin-top: 2rem;
    padding: 0 1rem;
    border: 1px solid var(--line);
    border-radius: 0.5rem;
  }
  .sources[open] {
    padding-bottom: 0.75rem;
  }
  .sources ul {
    margin-top: 0;
    padding-left: 1.2rem;
    font-size: 0.9rem;
  }
  summary {
    cursor: pointer;
  }
  .sources summary {
    min-height: 2.75rem;
    box-sizing: border-box;
    padding: 0.75rem 0;
    font-weight: 600;
  }
  a {
    color: var(--accent);
  }
  .sources li {
    overflow-wrap: anywhere;
  }
  /* Fingers need taller targets than a mouse. */
  @media (pointer: coarse) {
    footer a {
      display: inline-block;
      padding-block: 0.7rem;
    }
  }
</style>
