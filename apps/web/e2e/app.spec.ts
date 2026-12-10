import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(
    violations.map((v) => `${v.id}: ${v.help} (${v.nodes.map((n) => n.target).join(', ')})`),
  ).toEqual([]);
}

/** Records any request that leaves the site's own origin. */
function watchThirdParty(page: Page): string[] {
  const offsite: string[] = [];
  page.on('request', (req) => {
    const url = new URL(req.url());
    if (url.hostname !== 'localhost' && url.protocol !== 'data:') offsite.push(req.url());
  });
  return offsite;
}

async function drawFor(page: Page, year: string) {
  await page.getByLabel('Your birth year').fill(year);
  await page.locator('form').getByRole('button').click();
  await expect(page.getByRole('heading', { name: 'Your marble', exact: true })).toBeFocused();
}

test('a draw shows a story with context numbers, accessibly and privately', async ({ page }) => {
  const offsite = watchThirdParty(page);
  await page.goto('/');
  await expect(page.getByText('Supported years: 1950–2026')).toBeVisible();
  await expectAccessible(page);

  await drawFor(page, '1962');
  await expect(page.locator('[data-block="birth"]')).toHaveText(
    /^You were born an? (girl|boy) in .+, in 1962\.$/,
  );
  await expect(page.locator('[data-block="birthContext"]')).toContainText(
    'babies born in the world',
  );
  // The globe: a decorative picture with its caption in words.
  await expect(page.locator('figure.globe figcaption')).toHaveText(
    /^Globe: .+, where you were born(, and .+, where you (live|lived when you died))?\.$/,
  );
  await expect(page.locator('figure.globe svg')).toHaveAttribute('aria-hidden', 'true');
  await expect(page.locator('figure.globe svg path.birth')).toHaveAttribute('d', /^M/);

  const num = page.locator('button.num').first();
  await expect(num).toHaveText(/^about /);
  await expect(num).toHaveAttribute('aria-expanded', 'false');
  await num.click();
  await expect(num).toHaveAttribute('aria-expanded', 'true');
  const panel = page.locator(`#${await num.getAttribute('aria-controls')}`);
  await expect(panel).toContainText('Source: World Population Prospects 2024');
  await expect(panel).toContainText('Based on:');
  await expect(panel.getByRole('link', { name: 'How this is estimated' })).toBeVisible();
  await expectAccessible(page);

  // The form says nothing is stored, and nothing is.
  await expect(page.locator('form')).toContainText(
    'Marbles does not store the birth year you enter',
  );
  expect(await page.context().storageState()).toEqual({ cookies: [], origins: [] });
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);

  await page.keyboard.press('Escape');
  await expect(panel).toHaveCount(0);
  await expect(num).toBeFocused();
  await expect(num).toHaveAttribute('aria-expanded', 'false');

  expect(offsite).toEqual([]);
});

test('the story starts in view after a draw and after a swap', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('region', { name: "Buffett's test" })).toBeVisible();
  await drawFor(page, '1962');
  const first = page.locator('article [data-block="birth"]');
  await expect(first).toBeInViewport({ ratio: 1 });
  // The splash is folded to a line, and opens again.
  const fold = page.locator('details.lottery');
  await expect(fold).not.toHaveAttribute('open');
  await fold.locator('summary').click();
  await expect(fold).toContainText('ovarian lottery');
  await expectAccessible(page);

  await page.getByRole('button', { name: 'Swap for one of these 100, at random' }).click();
  await expect(page.getByRole('heading', { name: 'Your new marble', exact: true })).toBeFocused();
  await expect(first).toBeInViewport({ ratio: 1 });
});

test('the form is on the first screen, also on small phones and landscape tablets', async ({
  page,
}) => {
  for (const [width, height] of [
    [320, 568],
    [375, 667],
    [768, 1024],
    [1024, 768],
    [1280, 800],
  ] as const) {
    await page.setViewportSize({ width, height });
    await page.goto('/');
    await expect(page.getByRole('button', { name: 'Draw a marble' })).toBeInViewport({ ratio: 1 });
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `sideways scroll at ${width}`).toBe(0);
  }
});

test('data cards list the profile and the figures behind the story', async ({ page }) => {
  await page.goto('/');
  await drawFor(page, '1962');
  const cards = page.locator('section.cards');
  await expect(cards.getByRole('heading', { name: 'The data behind your marble' })).toBeVisible();
  const birth = cards.locator('details[data-card="birth"]');
  await expect(birth).not.toHaveAttribute('open');
  await birth.locator('summary').click();
  await expect(birth).toHaveAttribute('open');
  await expect(birth.locator('dt').first()).toHaveText('Year');
  await expect(birth.locator('dd').first()).toHaveText('1962');
  await expect(birth).toContainText('babies born in the world');
  await expect(birth).toContainText('Source: World Population Prospects 2024');
  // Every card opens; the last is always the lifespan.
  await expect(cards.locator('details.card').last()).toHaveAttribute('data-card', 'life');
  const closed = cards.locator('details.card:not([open]) > summary');
  while ((await closed.count()) > 0) await closed.first().click();
  await expect(cards.locator('details.card:not([open])')).toHaveCount(0);
  await expectAccessible(page);
});

test('the birth sentence shows while the country data loads', async ({ page }) => {
  // Hold the country shards back, as a slow network would.
  let release = () => {};
  const held = new Promise<void>((r) => (release = r));
  await page.route('**/country/*.json', async (route) => {
    await held;
    await route.continue();
  });
  await page.goto('/');
  await page.getByLabel('Your birth year').fill('1990');
  await page.getByRole('button', { name: 'Draw a marble' }).click();
  const early = page.locator('[data-early] [data-block="birth"]');
  await expect(early).toHaveText(/^You were born in .+, in 1990\.$/);
  await expect(page.getByText('Loading the rest of this life…')).toBeVisible();
  const country = (await early.textContent())!.match(/born in (.+), in 1990/)![1]!;
  await expectAccessible(page);

  release();
  await expect(page.getByRole('heading', { name: 'Your marble', exact: true })).toBeFocused();
  await expect(page.locator('[data-early]')).toHaveCount(0);
  // The same country, now with the sex.
  const full = await page.locator('[data-block="birth"]').textContent();
  expect(full).toMatch(/^You were born an? (girl|boy) in .+, in 1990\.$/);
  expect(full).toContain(`in ${country}, in 1990.`);
});

test('invalid birth years get plain messages', async ({ page }) => {
  await page.goto('/');
  const input = page.getByLabel('Your birth year');
  const submit = page.getByRole('button', { name: 'Draw a marble' });
  await expect(submit).toBeEnabled();

  for (const [value, message] of [
    ['1949', 'Birth years before 1950 are not yet supported.'],
    ['2030', 'Please enter a year no later than 2026.'],
    ['19x2', 'Please enter a year, for example 1962.'],
  ] as const) {
    await input.fill(value);
    await submit.click();
    await expect(page.getByRole('alert')).toContainText(message);
    await expect(input).toHaveAttribute('aria-invalid', 'true');
  }
  await expectAccessible(page);
});

test('the methodology page explains uncertainty and lists sources', async ({ page }) => {
  const offsite = watchThirdParty(page);
  await page.goto('/methodology');
  await expect(page.getByRole('heading', { level: 1, name: 'How Marbles works' })).toBeVisible();
  for (const id of [
    'uncertainty',
    'assumed-wpp-v1',
    'numbers',
    'wealth',
    'assumed-wealth-v1',
    'birth-hand',
    'survey-sampling-v1',
    'family-tables',
    'family-v1',
    'fidelity',
    'survival',
    'survival-calibration',
    'lifespan',
    'mortality-gradients-v1',
    'migration',
    'assumed-migration-v2',
    'schooling',
    'schooling-parents',
    'schooling-v1',
    'children',
    'children-number',
    'fertility-v1',
    'adult-wealth',
    'adult-wealth-v1',
    'trade',
    'checks',
    'sources',
    'privacy',
  ]) {
    await expect(page.locator(`#${id}`)).toBeVisible();
  }
  await expect(page.locator('#sources + p + ul > li')).toHaveCount(22);
  // The table of what each country's figures rest on, from the build's manifest.
  await page.getByText(/^What each country.s figures rest on/).click();
  const brazil = page.getByRole('row', { name: /^Brazil/ });
  await expect(brazil).toContainText('Published tables');
  await expect(brazil).toContainText('Surveys, 1981–2024');
  await expect(brazil).toContainText('1960–2024');
  await expect(page.getByRole('row', { name: /^United States/ })).toContainText('Assumed');
  await expectAccessible(page);
  expect(offsite).toEqual([]);
});

test('the methodology contents list reaches every section', async ({ page, isMobile }) => {
  await page.goto('/methodology');
  const bar = page.locator('nav.contents-bar');
  if (isMobile) await bar.locator('summary').click();
  const nav = page.getByRole('navigation', { name: 'Contents' });
  // Every section heading is listed, in page order.
  const headings = page.locator('.prose > h2');
  await expect(page.locator('#sources + p')).toBeVisible();
  await expect(nav.getByRole('link')).toHaveText(await headings.allTextContents());
  await expectAccessible(page);

  await nav.getByRole('link', { name: 'The 100-marble trade' }).click();
  const target = page.locator('#trade');
  await expect(target).toBeInViewport({ ratio: 1 });
  await expect(nav).toBeInViewport();
  if (isMobile) {
    // The bar closes again, and the heading stops clear of it.
    await expect(bar.locator('details')).not.toHaveAttribute('open');
    const barBox = (await bar.boundingBox())!;
    expect((await target.boundingBox())!.y).toBeGreaterThanOrEqual(barBox.y + barBox.height);
  }
});

test('the country table keeps its header row and country names in view', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto('/methodology');
  await page.getByText(/^What each country.s figures rest on/).click();
  const box = page.locator('.scroll');
  // The fixture has few countries: a low box makes it scroll both ways, as the full table does.
  await box.evaluate((el) => {
    el.style.maxHeight = '9rem';
    el.scrollTop = 80;
    el.scrollLeft = 200;
  });
  const offsets = await box.evaluate((el) => {
    const outer = el.getBoundingClientRect();
    const corner = el.querySelector('thead th')!.getBoundingClientRect();
    return {
      scrolled: [el.scrollTop > 0, el.scrollLeft > 0],
      top: corner.top - outer.top,
      left: corner.left - outer.left,
    };
  });
  expect(offsets).toEqual({ scrolled: [true, true], top: 1, left: 1 });
});

test('the country table finds a country by name', async ({ page }) => {
  await page.goto('/methodology');
  await page.getByText(/What each country's figures rest on/).click();
  const rows = page.locator('.scroll tbody tr');
  const all = await rows.count();
  const find = page.getByLabel('Find a country');
  await find.fill('bràz');
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText('Brazil');
  await expect(page.getByText('1 country matches')).toBeVisible();
  await find.fill('zzz');
  await expect(page.getByText('No country matches')).toBeVisible();
  await find.fill('');
  await expect(rows).toHaveCount(all);
});

test('shared links have a preview, and the tab an icon', async ({ page, request }) => {
  const site = 'https://overpitch.github.io/marbles/';
  const descriptions = new Set<string>();
  for (const path of ['', 'methodology']) {
    await page.goto(`/${path}`);
    const meta = async (key: string) =>
      (await page
        .locator(`meta[property="${key}"], meta[name="${key}"]`)
        .getAttribute('content')) ?? '';
    expect(await meta('og:title')).toBe(await page.title());
    expect(await meta('og:description')).toBe(await meta('description'));
    descriptions.add(await meta('description'));
    expect(await meta('og:url')).toBe(site + path);
    // The picture and the icons are files of this site.
    const image = await meta('og:image');
    expect(image.startsWith(site)).toBe(true);
    const icons = await page
      .locator('link[rel="icon"], link[rel="apple-touch-icon"]')
      .evaluateAll((links) => links.map((l) => (l as HTMLLinkElement).href));
    expect(icons).toHaveLength(3);
    for (const url of [`/${image.slice(site.length)}`, ...icons]) {
      expect((await request.get(url)).status(), url).toBe(200);
    }
  }
  expect(descriptions.size).toBe(2);
});

test('the number details link reaches the methodology section', async ({ page }) => {
  await page.goto('/');
  await drawFor(page, '1985');
  await page.locator('button.num').first().click();
  await page.getByRole('link', { name: 'How this is estimated' }).click();
  await expect(page).toHaveURL(/\/methodology#uncertainty$/);
  await expect(page.locator('#uncertainty')).toBeInViewport();
});
