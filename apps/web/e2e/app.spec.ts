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
  await page.getByRole('button', { name: /Draw (a|another) marble/ }).click();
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
    /^Map: .+, where you were born(, and .+, where you (live|lived when you died))?\.$/,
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

test('the number details link reaches the methodology section', async ({ page }) => {
  await page.goto('/');
  await drawFor(page, '1985');
  await page.locator('button.num').first().click();
  await page.getByRole('link', { name: 'How this is estimated' }).click();
  await expect(page).toHaveURL(/\/methodology#uncertainty$/);
  await expect(page.locator('#uncertainty')).toBeInViewport();
});
