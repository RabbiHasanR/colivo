import { expect, test, type Page } from '@playwright/test';
import { addMember, logIn, randomPhone, signUp, type Phone } from './helpers';

/**
 * Phase 5's journey (specs/testing.md → Test levels): a payment in, and a
 * bill from added to paid, with the real web app, the real backend and
 * MinIO from `docker compose up`. No mocks.
 */

// A tiny real PNG (one pixel), as a receipt.
const PNG = Buffer.from(
  '89504e470d0a1a0a0000000d4948445200000001000000010806000000' +
    '1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082',
  'hex',
);

/** A member's first log-in: past the welcome check, to Home. */
async function firstLogIn(page: Page, phone: Phone) {
  await logIn(page, phone);
  await expect(page).toHaveURL(/\/welcome$/);
  await page.locator('[data-test-go-to-my-home]').click();
  await expect(page).toHaveURL(/\/$/);
}

/** Upload the receipt; the picker names the file once it is uploaded. */
async function addReceipt(page: Page, picker: string) {
  await page
    .locator(`${picker} input`)
    .setInputFiles({ name: 'receipt.png', mimeType: 'image/png', buffer: PNG });
  await expect(page.locator(picker)).toContainText('receipt.png');
}

/** Press `button` and wait for the API to answer its POST with a success. */
async function save(page: Page, button: string, path: string) {
  const answer = page.waitForResponse(
    (each) =>
      each.url().includes(`/api/v1/${path}`) &&
      each.request().method() === 'POST',
  );
  await page.locator(button).click();
  expect((await answer).ok()).toBe(true);
}

/** On Home's Needs you, confirm the waiting entry that reads `words`. */
async function confirmOnHome(page: Page, words: string) {
  await page.goto('/');
  const row = page.locator('[data-test-waiting-entry]', { hasText: words });
  await expect(row).toBeVisible();
  await row.locator('[data-test-confirm-entry]').click();
  await expect(row).toHaveCount(0);
}

test('a member pays rent, and pays the cook with money given and their pocket', async ({
  browser,
}) => {
  // GIVEN Rabbi signs up and creates "Bills Flat", with Maruf (a member)
  //       living there from today
  // WHEN  Maruf pays ৳3,000 of rent to Rabbi, who confirms it; Rabbi adds
  //       a Cook bill to the home and ৳2,500 owed for it, and gives Maruf
  //       ৳1,500 for it, which he confirms; Maruf pays the cook ৳2,500,
  //       ৳1,000 of it from his pocket; Rabbi confirms it
  // THEN  Expenses → To pay owed the cook ৳2,500; now it owes nothing and
  //       Expenses lists Cook, paid by Maruf
  test.setTimeout(120_000);
  const marufPhone = randomPhone('0181');
  const rabbi = await (await browser.newContext()).newPage();
  await signUp(rabbi, randomPhone('0171'), { home: 'Bills Flat' });
  await addMember(rabbi, { name: 'Maruf', phone: marufPhone });
  const maruf = await (await browser.newContext()).newPage();
  await firstLogIn(maruf, marufPhone);

  // Maruf pays ৳3,000 of rent to Rabbi, who confirms it.
  await maruf.locator('[data-test-nav-i-paid]').click();
  await maruf.locator('[data-test-purpose="rent"]').click();
  await maruf.locator('[data-test-payment-amount]').fill('3000');
  await maruf.locator('[data-test-who-got-it]', { hasText: 'Rabbi' }).click();
  await addReceipt(maruf, '[data-test-payment-receipt]');
  await save(maruf, '[data-test-save-payment]', 'entries/fund-in');
  await confirmOnHome(rabbi, 'Maruf paid you ৳3,000 · Rent');

  // The home pays a cook, and Rabbi adds the bill, not paid yet: it is on
  // To pay.
  await rabbi.goto('/settings/bills');
  await rabbi.locator('[data-test-add-bill]').click();
  await rabbi.locator('[data-test-bill-name]').fill('Cook');
  await rabbi.locator('[data-test-bill-class]').selectOption('postpaid');
  await save(rabbi, '[data-test-bill-submit]', 'bill-categories');
  await rabbi.goto('/expenses');
  await rabbi.locator('[data-test-add-expense]').click();
  await rabbi.locator('[data-test-expense-for="bill"]').click();
  await rabbi
    .locator('[data-test-expense-bill]')
    .selectOption({ label: 'Cook' });
  await rabbi.locator('[data-test-expense-paid="no"]').click();
  await rabbi.locator('[data-test-expense-amount]').fill('2500');
  await save(rabbi, '[data-test-save-expense]', 'bills');
  await expect(rabbi.locator('[data-test-to-pay-line="Cook"]')).toContainText(
    '৳2,500',
  );

  // Rabbi gives Maruf ৳1,500 for it, who confirms it.
  await rabbi.goto('/expenses/give');
  const give = rabbi.locator('[data-test-give-for-bill]');
  // The first is "Choose the bill"; the cook's is the only one owed.
  await give.locator('[data-test-give-bill]').selectOption({ index: 1 });
  await give
    .locator('[data-test-give-bill-member]')
    .selectOption({ label: 'Maruf' });
  await give.locator('[data-test-give-bill-amount]').fill('1500');
  await save(rabbi, '[data-test-save-give-bill]', 'entries/give');
  await confirmOnHome(maruf, 'Rabbi Hasan gave you ৳1,500 · Cook');

  // Maruf pays the cook with it and ৳1,000 of his own; Rabbi confirms it.
  await maruf.goto('/');
  await maruf.locator('[data-test-pay-given]').click();
  await expect(maruf.locator('[data-test-expense-paid-from]')).toHaveValue(
    'given',
  );
  await expect(maruf.locator('[data-test-expense-amount]')).toHaveValue('2500');
  await addReceipt(maruf, '[data-test-receipt]');
  await save(maruf, '[data-test-save-expense]', 'entries/bills');
  await confirmOnHome(rabbi, 'Maruf paid ৳2,500 · Cook');

  await rabbi.goto('/expenses');
  await expect(
    rabbi.locator('[data-test-entry]', { hasText: 'Cook' }),
  ).toContainText('Maruf');
  await rabbi.locator('[data-test-expenses-tab="to-pay"]').click();
  await expect(rabbi.locator('[data-test-free-to-spend]')).toBeVisible();
  await expect(rabbi.locator('[data-test-to-pay-line]')).toHaveCount(0);
});
