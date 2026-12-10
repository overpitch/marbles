import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('the trade shows 100 marbles on four measures and swaps once', async ({ page }) => {
  const errors: string[] = [];
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });
  await page.goto('/');
  await page.getByLabel('Your birth year').fill('1962');
  await page.getByRole('button', { name: 'Draw a marble' }).click();
  await expect(page.getByRole('heading', { name: 'Your marble', exact: true })).toBeFocused();

  const trade = page.getByRole('region', { name: 'The 100-marble trade' });
  await expect(trade).toBeVisible();
  await expect(trade).toContainText('100 other people born in 1962');
  await expect(trade.locator('.caption')).toHaveCount(4);
  await expect(trade.locator('.caption').nth(0)).toHaveText(/^Yours: \d+\.\d years/);
  await expect(trade.locator('.caption').nth(3)).toHaveText(/^Of the 100, \d+ reached 5/);
  // Each picture holds the 100.
  // Each on a plot of the same height.
  const plots = trade.locator('.plot svg');
  await expect(plots).toHaveCount(4);
  for (const plot of await plots.all()) await expect(plot.locator('circle.dot')).toHaveCount(100);
  const heights = await plots.evaluateAll((els) =>
    els.map((el) => Math.round(el.getBoundingClientRect().height)),
  );
  expect(new Set(heights).size).toBe(1);
  const { violations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze();
  expect(violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);

  await trade.getByRole('button', { name: 'Swap for one of these 100, at random' }).click();
  await expect(page.getByRole('heading', { name: 'Your new marble', exact: true })).toBeFocused();
  await expect(page.locator('[data-block="birth"]')).toContainText('in 1962.');
  await expect(page.getByText('You have used your swap.')).toBeVisible();
  await expect(trade).toHaveCount(0);

  // The same four measures for the new marble, with a ring for the one given up.
  const after = page.getByRole('region', { name: 'Your new marble among the 100' });
  await expect(after).toBeVisible();
  await expect(after.locator('.caption')).toHaveCount(4);
  await expect(after.locator('.caption').nth(0)).toHaveText(
    /^Yours: \d+\.\d years.*Of the other 99, .*The marble you gave up: \d+\.\d years/,
  );
  await expect(after.locator('.caption').nth(3)).toHaveText(
    /^Of the other 99, \d+ reached 5.*The marble you gave up (reached 5|did not reach 5|is not yet 5)\.$/,
  );
  await expect(after.locator('svg').first().locator('circle.dot')).toHaveCount(100);
  // The ring is wider than the marker, so it shows even where both have the same value.
  for (const plot of await after.locator('.plot svg').all()) {
    const radius = async (c: string) => Number(await plot.locator(c).getAttribute('r'));
    expect(await radius('circle.before')).toBeGreaterThan((await radius('circle.mine')) + 2);
  }
  await expect(after.getByRole('button')).toHaveCount(0);
  const { violations: afterViolations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze();
  expect(afterViolations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
  expect(errors).toEqual([]);

  // The result ends with the next step: the same year again, whatever the field holds by then.
  const field = page.getByLabel('Your birth year');
  await field.fill('19');
  await page.getByRole('button', { name: 'Draw another marble from 1962' }).click();
  await expect(page.getByRole('heading', { name: 'Your marble', exact: true })).toBeFocused();
  await expect(page.locator('[data-block="birth"]')).toContainText('in 1962.');
  await expect(field).toHaveValue('1962');
  await page.getByRole('button', { name: 'Change the birth year' }).click();
  await expect(field).toBeFocused();
  await expect(field).toBeInViewport();
});
