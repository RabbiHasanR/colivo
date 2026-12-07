import { expect, test, type Page } from '@playwright/test';
import {
  addMember,
  logIn,
  randomPhone,
  signUp,
  todayInDhaka,
  type Phone,
} from './helpers';

/**
 * Phase 3's journey (specs/testing.md → Test levels): meals, with the real
 * web app and the real backend from `docker compose up`. No mocks.
 */

/** A member's first log-in: past the welcome check, to Home. */
async function firstLogIn(page: Page, phone: Phone) {
  await logIn(page, phone);
  await expect(page).toHaveURL(/\/welcome$/);
  await page.locator('[data-test-go-to-my-home]').click();
  await expect(page).toHaveURL(/\/$/);
}

/** Press + on a stepper until it shows `count`, then wait for the save. */
async function stepTo(page: Page, scope: string, name: string, count: string) {
  const saved = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/meal-entries') &&
      response.request().method() === 'PUT',
  );
  const steps = Number(count) * 2;
  for (let step = 0; step < steps; step += 1) {
    await page.locator(`${scope} [data-test-more="${name}"]`).click();
  }
  await expect(page.locator(`${scope} [data-test-count="${name}"]`)).toHaveText(
    count,
  );
  expect((await saved).ok()).toBe(true);
}

test('the owner turns breakfast on, a member logs meals, a manager confirms today and billable meals add up', async ({
  browser,
}) => {
  // GIVEN Rabbi signs up and creates "Meals Flat", with Hijam (manager)
  //       and Maruf (member) living there from today
  // WHEN  Rabbi turns Breakfast on (half a meal) on Home rules, with
  //       Breakfast and Lunch closing at 11:59 pm; Maruf logs
  //       1 breakfast and 1 lunch on Home, and 1 guest at lunch on Meals;
  //       Hijam adds 1 home guest at lunch and confirms breakfast and lunch
  // THEN  lunch's Cook for is 3; Maruf can no longer change lunch on Home;
  //       and Meals shows Maruf's 2.5 billable meals ((1 + 1) × 1 at lunch
  //       + 1 × 0.5 at breakfast), and 2.5 for the home
  test.setTimeout(120_000);
  const today = todayInDhaka();
  const hijamPhone = randomPhone('0161');
  const marufPhone = randomPhone('0181');
  const rabbi = await (await browser.newContext()).newPage();
  await signUp(rabbi, randomPhone('0171'), { home: 'Meals Flat' });
  await addMember(rabbi, {
    name: 'Hijam Shusil',
    phone: hijamPhone,
    role: 'manager',
  });
  await addMember(rabbi, { name: 'Maruf', phone: marufPhone });

  await rabbi.goto('/settings/rules');
  await rabbi.locator('[data-test-session="breakfast"]').click();
  // Open all day, so the journey passes at any time of day (B36).
  await rabbi.locator('[data-test-closes-at="breakfast"]').fill('23:59');
  await rabbi.locator('[data-test-closes-at="lunch"]').fill('23:59');
  await rabbi.locator('[data-test-save-sessions]').click();
  await expect(rabbi.locator('[data-test-save-sessions]')).toBeDisabled();
  await expect(
    rabbi.locator('[data-test-session="breakfast"]'),
  ).toHaveAttribute('aria-pressed', 'true');

  const maruf = await (await browser.newContext()).newPage();
  await firstLogIn(maruf, marufPhone);
  await stepTo(maruf, '[data-test-my-meals]', 'breakfast', '1');
  await stepTo(maruf, '[data-test-my-meals]', 'lunch', '1');
  await maruf.locator('[data-test-nav-meals]').click();
  const marufId = await maruf
    .locator('[data-test-billable-name]', { hasText: 'Maruf' })
    .getAttribute('data-test-billable-name');
  await maruf.locator(`[data-test-cell="${marufId}:lunch:${today}"]`).click();
  await maruf
    .locator('[data-test-meal-dialog] [data-test-more="guests"]')
    .click();
  await maruf
    .locator('[data-test-meal-dialog] [data-test-more="guests"]')
    .click();
  await maruf.locator('[data-test-meal-save]').click();
  await expect(
    maruf.locator(`[data-test-cell="${marufId}:lunch:${today}"]`),
  ).toHaveText('1+1');

  const hijam = await (await browser.newContext()).newPage();
  await firstLogIn(hijam, hijamPhone);
  await hijam.locator('[data-test-nav-meals]').click();
  await hijam.locator('[data-test-add-home-guest]').click();
  await hijam
    .locator('[data-test-home-guests-dialog] [data-test-more="lunch"]')
    .click();
  await hijam.locator('[data-test-home-guests-save]').click();
  await expect(
    hijam.locator('[data-test-today-session="lunch"]'),
  ).toContainText('cook for 3');
  await hijam.locator('[data-test-today-confirm="breakfast"]').click();
  await hijam.locator('[data-test-today-confirm="lunch"]').click();
  await expect(hijam.locator('[data-test-today-status="lunch"]')).toContainText(
    'Confirmed by Hijam',
  );

  await maruf.goto('/');
  await expect(
    maruf.locator('[data-test-my-meals] [data-test-more="lunch"]'),
  ).toBeDisabled();
  await expect(hijam.locator(`[data-test-billable="${marufId}"]`)).toHaveText(
    '2.5',
  );
  await expect(hijam.locator('[data-test-billable-all]')).toHaveText('2.5');
});
