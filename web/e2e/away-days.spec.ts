import { expect, test, type Page } from '@playwright/test';
import {
  logIn,
  randomPhone,
  signUp,
  todayInDhaka,
  type Phone,
} from './helpers';

/**
 * Phase 3c's journey (specs/testing.md → Test levels): away days, with the
 * real web app and the real backend from `docker compose up`. No mocks.
 */

/** A date `days` after `date` (YYYY-MM-DD); before it when negative. */
function daysAfter(date: string, days: number): string {
  const day = new Date(`${date}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() + days);
  return day.toISOString().slice(0, 10);
}

/** Lunch and dinner open all day, so the journey passes at any hour (B36). */
async function openAllDay(page: Page): Promise<Record<string, string>> {
  await page.goto('/settings/rules');
  const names = page.locator('[data-test-session-name]');
  await expect(names).toHaveCount(3);
  const ids: Record<string, string> = Object.fromEntries(
    await names.evaluateAll((inputs) =>
      inputs.map((input) => [
        (input as HTMLInputElement).value,
        input.getAttribute('data-test-session-name')!,
      ]),
    ),
  );
  await page.locator(`[data-test-closes-at="${ids.Lunch}"]`).fill('23:59');
  await page.locator(`[data-test-closes-at="${ids.Dinner}"]`).fill('23:59');
  await page.locator('[data-test-save-sessions]').click();
  await expect(page.locator('[data-test-save-sessions]')).toBeDisabled();
  return ids;
}

/** The owner on `page` adds Maruf (`phone`), who joined 3 days ago. */
async function addMaruf(page: Page, phone: Phone, today: string) {
  await page.locator('[data-test-nav-members]').click();
  await page.locator('[data-test-add-member]').click();
  await page.locator('[data-test-add-member-name]').fill('Maruf');
  await page.locator('[data-test-add-member-contact]').fill(phone.local);
  await page
    .locator('[data-test-add-member-joined-on]')
    .fill(daysAfter(today, -3));
  await page.locator('[data-test-add-member-submit]').click();
  await expect(page.locator('[data-test-member-row="Maruf"]')).toBeVisible();
}

test('a member is away, everyone sees it, the owner adds a past day, and cancelling brings the meals back', async ({
  browser,
}) => {
  // GIVEN Rabbi's "Away Flat", lunch and dinner on and open all day, and
  //       Maruf, who joined 3 days ago and eats the starting default
  // WHEN  Maruf says he is away from today for three days; Rabbi confirms
  //       yesterday's lunch, then changes Maruf's away days to start
  //       yesterday; Maruf cancels them
  // THEN  Rabbi sees "Away today: Maruf, until …" on Home and the tag on
  //       Members; the grid shows Maruf's lunch yesterday 0, shaded, read
  //       "away"; after the cancel Maruf isn't away and his lunch today
  //       counts the default 1 again
  test.setTimeout(120_000);
  const today = todayInDhaka();
  const yesterday = daysAfter(today, -1);
  const month = `${yesterday.slice(0, 8)}01`;
  const marufPhone = randomPhone('0181');
  const rabbi = await (await browser.newContext()).newPage();
  await signUp(rabbi, randomPhone('0171'), { home: 'Away Flat' });
  const { Lunch: lunch } = await openAllDay(rabbi);
  await addMaruf(rabbi, marufPhone, today);

  const maruf = await (await browser.newContext()).newPage();
  await logIn(maruf, marufPhone);
  await maruf.locator('[data-test-go-to-my-home]').click();
  await maruf.locator('[data-test-away-days]').click();
  await maruf.locator('[data-test-away-to]').fill(daysAfter(today, 2));
  await maruf.locator('[data-test-away-save]').click();
  await expect(maruf.locator('[data-test-away-dialog]')).toBeHidden();

  await rabbi.goto('/');
  await expect(rabbi.locator('[data-test-away-today]')).toContainText(
    'Away today: Maruf, until',
  );
  await rabbi.locator('[data-test-nav-members]').click();
  await expect(
    rabbi.locator('[data-test-member-row="Maruf"] [data-test-away-until]'),
  ).toContainText('Away until');

  await rabbi.goto(`/meals?month=${month}`);
  await rabbi.locator(`[data-test-confirm="${lunch}:${yesterday}"]`).click();
  await expect(
    rabbi.locator(`[data-test-confirmed="${yesterday}"]`),
  ).toContainText('✓ Lunch');
  const marufId = await rabbi
    .locator('[data-test-billable-name]', { hasText: 'Maruf' })
    .getAttribute('data-test-billable-name');

  await rabbi.goto(`/members/${marufId}`);
  await rabbi.locator('[data-test-away-change]').first().click();
  await rabbi.locator('[data-test-away-from]').fill(yesterday);
  await rabbi.locator('[data-test-away-save]').click();
  await expect(rabbi.locator('[data-test-away-form-dialog]')).toBeHidden();

  await rabbi.goto(`/meals?month=${month}`);
  const marufsLunch = rabbi.locator(
    `[data-test-cell="${marufId}:${lunch}:${yesterday}"]`,
  );
  await expect(marufsLunch).toContainText('0');
  await expect(marufsLunch.locator('[data-test-away]')).toHaveText('away');
  await expect(
    rabbi.locator(`[data-test-away-cell="${marufId}:${lunch}:${yesterday}"]`),
  ).toBeVisible();

  await maruf.goto('/');
  await maruf.locator('[data-test-away-days]').click();
  await maruf.locator('[data-test-away-cancel]').first().click();
  await maruf
    .locator('[data-test-away-cancel-dialog] [data-test-confirm]')
    .click();
  await expect(maruf.locator('[data-test-away-cancel-dialog]')).toBeHidden();
  await maruf.goto('/');
  await expect(maruf.locator('[data-test-my-away]')).toBeHidden();
  await expect(
    maruf.locator(`[data-test-meal="${marufId}:${lunch}"]`),
  ).toHaveText('1, default');
});
