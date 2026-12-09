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
  await expect(trade.locator('svg').first().locator('circle.dot')).toHaveCount(100);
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
  await expect(after.locator('svg').first().locator('circle.before')).toHaveCount(1);
  await expect(after.getByRole('button')).toHaveCount(0);
  const { violations: afterViolations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze();
  expect(afterViolations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
  expect(errors).toEqual([]);
});
