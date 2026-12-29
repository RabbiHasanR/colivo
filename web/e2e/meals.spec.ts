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

/** Press ✓ I'm eating on a session of My meals today, and wait for the plan. */
async function sayEating(page: Page, session: string) {
  const planned = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/meal-entries/plan') &&
      response.request().method() === 'POST',
  );
  await page.locator(`[data-test-sure="${session}"]`).click();
  expect((await planned).ok()).toBe(true);
  await expect(page.locator(`[data-test-sure="${session}"]`)).toHaveAttribute(
    'aria-pressed',
    'true',
  );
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
  //       Breakfast and Lunch closing at 11:59 pm; Maruf says ✓ I'm eating
  //       at breakfast and lunch on Home (1 each, the starting default),
  //       and adds 1 guest at lunch on Meals; Hijam adds 1 home guest at
  //       lunch and confirms breakfast and lunch
  // THEN  lunch's Cook for is 5 (Rabbi 1, Hijam 1, Maruf 1 + 1 guest, 1
  //       home guest); Maruf can no longer change lunch on Home; and Meals
  //       shows Maruf's 2.5 billable meals ((1 + 1) × 1 at lunch + 1 × 0.5
  //       at breakfast), and 5.5 for the home (Rabbi's and Hijam's
  //       defaults add 1.5 each)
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
  await sayEating(maruf, breakfast);
  await sayEating(maruf, lunch);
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
  const marufsLunch = maruf.locator(
    `[data-test-cell="${marufId}:${lunch}:${today}"]`,
  );
  await expect(marufsLunch).toContainText('1+1');
  // His ✓ I'm eating shows on the grid too (B58).
  await expect(marufsLunch.locator('[data-test-sure-mark]')).toBeVisible();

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
  ).toContainText('cook for 5');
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
  await expect(hijam.locator('[data-test-billable-all]')).toHaveText('5.5');
});

test("a manager sets the home's default lunch, a member asks to change a confirmed lunch, the manager approves and confirms today's meals", async ({
  browser,
}) => {
  // GIVEN Rabbi signs up and creates "Defaults Flat", with Hijam (manager)
  //       and Maruf (member) living there from today
  // WHEN  Hijam sets Lunch to close at 11:59 pm and its default for
  //       everyone to 2 on Home rules (from the starting 1), then confirms
  //       today's lunch; Maruf, whose lunch is 2 by default, asks to change
  //       it to 1; Hijam approves, then confirms today's meals
  // THEN  Maruf sees "2 · default" before, and "Approved" after; Meals
  //       shows Maruf's 2 billable meals (lunch 1, and dinner's starting
  //       default of 1, written when today's meals are confirmed)
  test.setTimeout(120_000);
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
  ).toHaveText('2');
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
  await maruf.locator('[data-test-ask-dialog] [data-test-less="own"]').click();
  await maruf.locator('[data-test-ask-dialog] [data-test-less="own"]').click();
  await maruf.locator('[data-test-ask-send]').click();
  await expect(maruf.locator(`[data-test-my-request="${lunch}"]`)).toHaveText(
    'Asked · waiting',
  );

  await hijam.goto('/meals');
  await hijam.locator('[data-test-approve]').click();
  const confirmed = hijam.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/meal-days/confirm') &&
      response.request().method() === 'POST',
  );
  await hijam.locator('[data-test-confirm-all]').click();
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

/** A date `days` after `date` (YYYY-MM-DD), as YYYY-MM-DD. */
function daysAfter(date: string, days: number): string {
  return daysBefore(date, -days);
}

test('a member is not eating today, plans three days away, and the manager sees ✗ on the grid', async ({
  browser,
}) => {
  // GIVEN Rabbi signs up and creates "Plans Flat", with Hijam (manager)
  //       and Maruf (member) living there from today; Rabbi sets Lunch
  //       and Dinner to close at 11:59 pm
  // WHEN  Maruf presses Not eating today on Home; then in Plan days…
  //       he chooses Not eating, from tomorrow (today on the month's last
  //       day), for the next 3 days
  // THEN  the plan saves lunch and dinner of each, up to the month's end
  //       (6 meals, fewer in its last days), and skips none; Hijam's meal grid shows
  //       ✗ on Maruf's lunch and dinner today
  test.setTimeout(120_000);
  const today = todayInDhaka();
  // Meals are planned only up to the month's end (Phase 3, B74).
  const ahead = [1, 2, 3]
    .map((days) => daysAfter(today, days))
    .filter((day) => day.slice(0, 7) === today.slice(0, 7));
  const from = ahead[0] ?? today;
  const days = Math.max(1, ahead.length);
  const hijamPhone = randomPhone('0161');
  const marufPhone = randomPhone('0181');
  const rabbi = await (await browser.newContext()).newPage();
  await signUp(rabbi, randomPhone('0171'), { home: 'Plans Flat' });
  await addMember(rabbi, {
    name: 'Hijam Shusil',
    phone: hijamPhone,
    role: 'manager',
  });
  await addMember(rabbi, { name: 'Maruf', phone: marufPhone });
  const { Lunch: lunch, Dinner: dinner } = await rulesWithSessionIds(rabbi);
  // Open all day, so the journey passes at any time of day (B36).
  await rabbi.locator(`[data-test-closes-at="${lunch}"]`).fill('23:59');
  await rabbi.locator(`[data-test-closes-at="${dinner}"]`).fill('23:59');
  await rabbi.locator('[data-test-save-sessions]').click();
  await expect(rabbi.locator('[data-test-save-sessions]')).toBeDisabled();

  const maruf = await (await browser.newContext()).newPage();
  await firstLogIn(maruf, marufPhone);
  const notEatingToday = maruf.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/meal-entries/plan') &&
      response.request().method() === 'POST',
  );
  await maruf.locator('[data-test-not-eating-today]').click();
  expect((await notEatingToday).ok()).toBe(true);
  await maruf.locator('[data-test-plan-days]').click();
  await maruf.locator('[data-test-plan-not-eating]').click();
  await maruf.locator('[data-test-plan-from]').fill(from);
  await maruf.locator('[data-test-plan-for="days"]').click();
  const planned = maruf.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/meal-entries/plan') &&
      response.request().method() === 'POST',
  );
  await maruf.locator('[data-test-plan-save]').click();
  const answer = (await (await planned).json()) as {
    data: { saved: number; skipped: unknown[] };
  };
  expect([answer.data.saved, answer.data.skipped]).toEqual([2 * days, []]);
  await expect(maruf.locator('[data-test-plan-dialog]')).toHaveCount(0);

  const hijam = await (await browser.newContext()).newPage();
  await firstLogIn(hijam, hijamPhone);
  await hijam.locator('[data-test-nav-meals]').click();
  const marufId = await hijam
    .locator('[data-test-billable-name]', { hasText: 'Maruf' })
    .getAttribute('data-test-billable-name');
  for (const session of [lunch, dinner]) {
    await expect(
      hijam.locator(
        `[data-test-cell="${marufId}:${session}:${today}"] [data-test-not-eating-mark]`,
      ),
    ).toBeVisible();
  }
});
