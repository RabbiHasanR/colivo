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

/**
 * Home rules, with each session's id by its name: the pages key a session
 * by its id, which the journey only learns from the page.
 */
async function rulesWithSessionIds(
  page: Page,
): Promise<Record<string, string>> {
  await page.goto('/settings/rules');
  const names = page.locator('[data-test-session-name]');
  await expect(names).toHaveCount(3);
  return Object.fromEntries(
    await names.evaluateAll((inputs) =>
      inputs.map((input) => [
        (input as HTMLInputElement).value,
        input.getAttribute('data-test-session-name')!,
      ]),
    ),
  );
}

/** A date `days` before `date` (YYYY-MM-DD), as YYYY-MM-DD. */
function daysBefore(date: string, days: number): string {
  const day = new Date(`${date}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() - days);
  return day.toISOString().slice(0, 10);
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

  const { Breakfast: breakfast, Lunch: lunch } =
    await rulesWithSessionIds(rabbi);
  await rabbi.locator(`[data-test-session="${breakfast}"]`).click();
  // Open all day, so the journey passes at any time of day (B36).
  await rabbi.locator(`[data-test-closes-at="${breakfast}"]`).fill('23:59');
  await rabbi.locator(`[data-test-closes-at="${lunch}"]`).fill('23:59');
  await rabbi.locator('[data-test-save-sessions]').click();
  await expect(rabbi.locator('[data-test-save-sessions]')).toBeDisabled();
  await expect(
    rabbi.locator(`[data-test-session="${breakfast}"]`),
  ).toHaveAttribute('aria-pressed', 'true');

  const maruf = await (await browser.newContext()).newPage();
  await firstLogIn(maruf, marufPhone);
  await stepTo(maruf, '[data-test-my-meals]', breakfast, '1');
  await stepTo(maruf, '[data-test-my-meals]', lunch, '1');
  await maruf.locator('[data-test-nav-meals]').click();
  const marufId = await maruf
    .locator('[data-test-billable-name]', { hasText: 'Maruf' })
    .getAttribute('data-test-billable-name');
  await maruf
    .locator(`[data-test-cell="${marufId}:${lunch}:${today}"]`)
    .click();
  await maruf
    .locator('[data-test-meal-dialog] [data-test-more="guests"]')
    .click();
  await maruf
    .locator('[data-test-meal-dialog] [data-test-more="guests"]')
    .click();
  await maruf.locator('[data-test-meal-save]').click();
  await expect(
    maruf.locator(`[data-test-cell="${marufId}:${lunch}:${today}"]`),
  ).toHaveText('1+1');

  const hijam = await (await browser.newContext()).newPage();
  await firstLogIn(hijam, hijamPhone);
  await hijam.locator('[data-test-nav-meals]').click();
  await hijam.locator('[data-test-add-home-guest]').click();
  await hijam
    .locator(`[data-test-home-guests-dialog] [data-test-more="${lunch}"]`)
    .click();
  await hijam.locator('[data-test-home-guests-save]').click();
  await expect(
    hijam.locator(`[data-test-today-session="${lunch}"]`),
  ).toContainText('cook for 3');
  await hijam.locator(`[data-test-today-confirm="${breakfast}"]`).click();
  await hijam.locator(`[data-test-today-confirm="${lunch}"]`).click();
  await expect(
    hijam.locator(`[data-test-today-status="${lunch}"]`),
  ).toContainText('Confirmed by Hijam');

  await maruf.goto('/');
  await expect(
    maruf.locator(`[data-test-my-meals] [data-test-more="${lunch}"]`),
  ).toBeDisabled();
  await expect(hijam.locator(`[data-test-billable="${marufId}"]`)).toHaveText(
    '2.5',
  );
  await expect(hijam.locator('[data-test-billable-all]')).toHaveText('2.5');
});

test("a manager sets the home's default lunch, a member asks to change a confirmed lunch, the manager approves and confirms the week", async ({
  browser,
}) => {
  // GIVEN Rabbi signs up and creates "Defaults Flat", with Hijam (manager)
  //       and Maruf (member) living there from today
  // WHEN  Hijam sets Lunch to close at 11:59 pm and its default for
  //       everyone to 1 on Home rules, then confirms today's lunch; Maruf,
  //       whose lunch is 1 by default, asks to change it to 2; Hijam
  //       approves, then confirms the week up to today
  // THEN  Maruf sees "1 · default" before, and "Approved" after; Meals
  //       shows Maruf's 2 billable meals
  test.setTimeout(120_000);
  const today = todayInDhaka();
  const hijamPhone = randomPhone('0161');
  const marufPhone = randomPhone('0181');
  const rabbi = await (await browser.newContext()).newPage();
  await signUp(rabbi, randomPhone('0171'), { home: 'Defaults Flat' });
  await addMember(rabbi, {
    name: 'Hijam Shusil',
    phone: hijamPhone,
    role: 'manager',
  });
  await addMember(rabbi, { name: 'Maruf', phone: marufPhone });

  const hijam = await (await browser.newContext()).newPage();
  await firstLogIn(hijam, hijamPhone);
  const { Lunch: lunch } = await rulesWithSessionIds(hijam);
  // Open all day, so the journey passes at any time of day (B36).
  await hijam.locator(`[data-test-closes-at="${lunch}"]`).fill('23:59');
  await hijam.locator(`[data-test-more="${lunch}"]`).click();
  await hijam.locator(`[data-test-more="${lunch}"]`).click();
  await hijam.locator('[data-test-save-sessions]').click();
  await expect(hijam.locator('[data-test-save-sessions]')).toBeDisabled();

  const maruf = await (await browser.newContext()).newPage();
  await firstLogIn(maruf, marufPhone);
  await expect(
    maruf.locator(`[data-test-my-meals] [data-test-count="${lunch}"]`),
  ).toHaveText('1');
  await expect(maruf.locator(`[data-test-my-default="${lunch}"]`)).toHaveText(
    '· default',
  );

  await hijam.locator('[data-test-nav-meals]').click();
  await hijam.locator(`[data-test-today-confirm="${lunch}"]`).click();
  await expect(
    hijam.locator(`[data-test-today-status="${lunch}"]`),
  ).toContainText('Confirmed by Hijam');

  await maruf.goto('/');
  await maruf.locator(`[data-test-ask-change="${lunch}"]`).click();
  await maruf.locator('[data-test-ask-dialog] [data-test-more="own"]').click();
  await maruf.locator('[data-test-ask-dialog] [data-test-more="own"]').click();
  await maruf.locator('[data-test-ask-send]').click();
  await expect(maruf.locator(`[data-test-my-request="${lunch}"]`)).toHaveText(
    'Asked · waiting',
  );

  await hijam.goto('/meals');
  await hijam.locator('[data-test-approve]').click();
  await hijam.locator('[data-test-confirm-range]').click();
  await hijam.locator('[data-test-confirm-choice="range"]').click();
  await hijam.locator('[data-test-confirm-from]').fill(daysBefore(today, 6));
  await hijam.locator('[data-test-confirm-to]').fill(today);
  const confirmed = hijam.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/meal-days/confirm') &&
      response.request().method() === 'POST',
  );
  await hijam.locator('[data-test-confirm-range-submit]').click();
  expect((await confirmed).ok()).toBe(true);

  const marufId = await hijam
    .locator('[data-test-billable-name]', { hasText: 'Maruf' })
    .getAttribute('data-test-billable-name');
  await expect(hijam.locator(`[data-test-billable="${marufId}"]`)).toHaveText(
    '2',
  );
  await maruf.goto('/');
  await expect(maruf.locator(`[data-test-my-request="${lunch}"]`)).toHaveText(
    'Approved',
  );
});
