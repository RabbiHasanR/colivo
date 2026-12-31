import { expect, test, type Page } from '@playwright/test';
import { addMember, logIn, randomPhone, signUp, type Phone } from './helpers';

/**
 * Phase 4's journey (specs/testing.md → Test levels): groceries and the
 * funds, with the real web app, the real backend and MinIO from `docker
 * compose up`. No mocks: the receipts really go to the bucket.
 */

// A tiny real PNG (one pixel), as a receipt.
const PNG = Buffer.from(
  '89504e470d0a1a0a0000000d4948445200000001000000010806000000' +
    '1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082',
  'hex',
);

/** A receipt photo to upload. */
const receipt = { name: 'receipt.png', mimeType: 'image/png', buffer: PNG };

/** A member's first log-in: past the welcome check, to Home. */
async function firstLogIn(page: Page, phone: Phone) {
  await logIn(page, phone);
  await expect(page).toHaveURL(/\/welcome$/);
  await page.locator('[data-test-go-to-my-home]').click();
  await expect(page).toHaveURL(/\/$/);
}

/** Wait for the API to answer `method path` with a success. */
async function answered(page: Page, method: string, path: string) {
  const response = await page.waitForResponse(
    (each) =>
      each.url().includes(`/api/v1/${path}`) &&
      each.request().method() === method,
  );
  expect(response.ok()).toBe(true);
}

/** On Home's Needs you, confirm the waiting entry that reads `words`. */
async function confirmOnHome(page: Page, words: string) {
  await page.goto('/');
  const row = page.locator('[data-test-waiting-entry]', { hasText: words });
  await expect(row).toBeVisible();
  const confirmed = answered(page, 'POST', 'entries/');
  await row.locator('[data-test-confirm-entry]').click();
  await confirmed;
  await expect(row).toHaveCount(0);
}

test('money goes into the grocery fund, out to a shopper and back, a keeper is removed once they hold nothing, and groceries are edited, rejected and deleted', async ({
  browser,
}) => {
  // GIVEN Rabbi signs up and creates "Funds Flat", with Shusil and Maruf
  //       (members) living there from today
  // WHEN  Rabbi makes Shusil a grocery fund keeper; Maruf puts ৳2,000 in
  //       to Shusil, who confirms; Shusil gives Maruf ৳500; Maruf
  //       confirms it, records ৳420 of groceries from it and hands ৳80 back, which Shusil
  //       confirms; Rabbi confirms Maruf's groceries and today's lunch;
  //       Shusil hands the ৳1,580 left to Rabbi, who confirms, then takes
  //       Shusil's keeping away; Maruf adds priced items from Home's Quick
  //       actions and edits one on its page; Rabbi rejects it; Rabbi
  //       deletes the confirmed ৳420
  // THEN  Meals' cost per meal goes from "—" to ৳140 (৳420 over the three
  //       lunches); Shusil's chip can't be pressed while the handover
  //       waits, and the keeping is taken away once it is confirmed; the
  //       edit's history shows the old and new items; Maruf's Home tells
  //       him of the rejection; the cost per meal is "—" again
  test.setTimeout(180_000);
  const shusilPhone = randomPhone('0161');
  const marufPhone = randomPhone('0181');
  const rabbi = await (await browser.newContext()).newPage();
  await signUp(rabbi, randomPhone('0171'), { home: 'Funds Flat' });
  await addMember(rabbi, { name: 'Shusil', phone: shusilPhone });
  await addMember(rabbi, { name: 'Maruf', phone: marufPhone });

  // Rabbi makes Shusil a grocery fund keeper.
  await rabbi.goto('/settings/funds');
  const shusilsChip = rabbi
    .locator('[data-test-fund]', { hasText: 'grocery fund' })
    .locator('[data-test-keeper]', { hasText: 'Shusil' });
  await shusilsChip.click();
  const kept = answered(rabbi, 'PUT', 'funds/');
  await rabbi.locator('[data-test-save-keepers]').click();
  await kept;

  // Maruf puts ৳2,000 in to Shusil, who confirms it.
  const maruf = await (await browser.newContext()).newPage();
  await firstLogIn(maruf, marufPhone);
  await maruf.locator('[data-test-nav-funds]').click();
  await maruf.locator('[data-test-move-money]').click();
  await maruf
    .locator('[data-test-put-in-fund]', { hasText: 'Grocery fund' })
    .click();
  await maruf
    .locator('[data-test-who-got-it]')
    .selectOption({ label: 'Shusil · fund keeper' });
  await maruf.locator('[data-test-payment-amount]').fill('2000');
  await maruf
    .locator('[data-test-payment-receipt] input')
    .setInputFiles(receipt);
  // Saved only once the upload is done and the picker names the file.
  await expect(maruf.locator('[data-test-payment-receipt]')).toContainText(
    'receipt.png',
  );
  const putIn = answered(maruf, 'POST', 'entries/fund-in');
  await maruf.locator('[data-test-save-payment]').click();
  await putIn;

  const shusil = await (await browser.newContext()).newPage();
  await firstLogIn(shusil, shusilPhone);
  await confirmOnHome(shusil, 'Maruf put ৳2,000 in the grocery fund');
  await expect(shusil.locator('[data-test-you-hold]')).toContainText('৳2,000');

  // Shusil gives Maruf ৳500 for groceries.
  await shusil.locator('[data-test-give-for-groceries]').click();
  await shusil.locator('[data-test-give-to]').selectOption({ label: 'Maruf' });
  await shusil.locator('[data-test-give-amount]').fill('500');
  const given = answered(shusil, 'POST', 'entries/give');
  await shusil.locator('[data-test-save-give]').click();
  await given;

  // Maruf confirms it, spends ৳420 of it on groceries and hands the ৳80 left
  // back.
  await confirmOnHome(maruf, 'Shusil gave you ৳500 for groceries');
  await maruf.goto('/expenses');
  await maruf.locator('[data-test-add-expense]').click();
  await maruf
    .locator('[data-test-groceries-paid-from]')
    .selectOption({ label: 'Grocery fund money given (৳500)' });
  await maruf.locator('[data-test-groceries-amount]').fill('420');
  await maruf.locator('[data-test-groceries-items]').fill('Rice, dal');
  await maruf.locator('[data-test-receipt] input').setInputFiles(receipt);
  await expect(maruf.locator('[data-test-receipt]')).toContainText(
    'receipt.png',
  );
  const bought = answered(maruf, 'POST', 'entries/groceries');
  await maruf.locator('[data-test-save-groceries]').click();
  await bought;
  await maruf.goto('/');
  await maruf.locator('[data-test-hand-back]').click();
  await maruf
    .locator('[data-test-hand-to]')
    .selectOption({ label: 'Shusil · fund keeper' });
  await maruf.locator('[data-test-hand-amount]').fill('80');
  const handedBack = answered(maruf, 'POST', 'entries/handover');
  await maruf.locator('[data-test-save-hand]').click();
  await handedBack;
  await confirmOnHome(shusil, 'Maruf hands back ৳80 of grocery money');

  // Rabbi confirms the groceries and today's lunch: the cost per meal shows.
  await rabbi.goto('/meals');
  await expect(rabbi.locator('[data-test-cost-per-meal]')).toHaveText('—');
  await confirmOnHome(rabbi, 'Maruf · ৳420 · Rice, dal');
  await rabbi.goto('/meals');
  const lunch = answered(rabbi, 'POST', 'meal-days/confirm');
  await rabbi
    .locator('[data-test-today-confirm]', { hasText: 'Confirm lunch' })
    .click();
  await lunch;
  await rabbi.goto('/meals');
  await expect(rabbi.locator('[data-test-cost-per-meal]')).toHaveText('৳140');

  // Shusil hands the ৳1,580 left to Rabbi.
  await shusil.goto('/funds');
  await shusil.locator('[data-test-move-money]').click();
  await shusil.locator('[data-test-move="hand"]').click();
  await shusil
    .locator('[data-test-hand-to]')
    .selectOption({ label: 'Rabbi Hasan · owner' });
  await shusil.locator('[data-test-hand-amount]').fill('1580');
  const handedOver = answered(shusil, 'POST', 'entries/handover');
  await shusil.locator('[data-test-save-hand]').click();
  await handedOver;

  // While it waits Shusil still holds it, so the keeping stays.
  await rabbi.goto('/settings/funds');
  await expect(shusilsChip).toHaveText('✓ Shusil · holds ৳1,580');
  await expect(shusilsChip).toBeDisabled();

  // Rabbi confirms it, then takes Shusil's keeping away.
  await confirmOnHome(rabbi, 'Shusil hands over ৳1,580 of the grocery fund');
  await rabbi.goto('/settings/funds');
  await expect(shusilsChip).toHaveText('✓ Shusil');
  await shusilsChip.click();
  const removed = answered(rabbi, 'PUT', 'funds/');
  await rabbi.locator('[data-test-save-keepers]').click();
  await removed;
  await expect(shusilsChip).toHaveText('+ Shusil');

  // Maruf adds Rice ৳300 and Oil ৳180 from Home's Quick actions.
  await maruf.goto('/');
  await maruf.locator('[data-test-quick-add-expense]').click();
  const dialog = maruf.locator('[data-test-add-expense-dialog]');
  const items = [
    ['Rice', '300'],
    ['Oil', '180'],
  ] as const;
  for (const [index, [name, price]] of items.entries()) {
    await dialog.locator('[data-test-add-line]').click();
    const line = dialog.locator(`[data-test-line="${index}"]`);
    await line.locator('[data-test-line-name]').fill(name);
    await line.locator('[data-test-line-price]').fill(price);
  }
  await dialog.locator('[data-test-receipt] input').setInputFiles(receipt);
  await expect(dialog.locator('[data-test-receipt]')).toContainText(
    'receipt.png',
  );
  const added = answered(maruf, 'POST', 'entries/groceries');
  await dialog.locator('[data-test-save-groceries]').click();
  await added;
  await expect(dialog).toHaveCount(0);

  // He opens it from Expenses and edits Oil to ৳200: its history shows it.
  await maruf.goto('/expenses');
  await maruf
    .locator('[data-test-entry]', { hasText: 'Rice, Oil' })
    .locator('[data-test-entry-link]')
    .click();
  await maruf.locator('[data-test-edit-entry]').click();
  await maruf
    .locator('[data-test-line="1"] [data-test-line-price]')
    .fill('200');
  const edited = answered(maruf, 'PUT', 'entries/');
  await maruf.locator('[data-test-save-groceries]').click();
  await edited;
  await expect(maruf.locator('[data-test-history-row]').first()).toContainText(
    'Rice ৳300, Oil ৳180 → Rice ৳300, Oil ৳200',
  );

  // Rabbi rejects it on Home; Maruf's Home tells him.
  await rabbi.goto('/');
  await rabbi
    .locator('[data-test-waiting-entry]', { hasText: 'Rice, Oil' })
    .locator('[data-test-reject-entry]')
    .click();
  await rabbi.locator('[data-test-reject-reason="receipt_unclear"]').click();
  const rejected = answered(rabbi, 'POST', 'entries/');
  await rabbi.locator('[data-test-reject-send]').click();
  await rejected;
  await maruf.goto('/');
  await expect(maruf.locator('[data-test-your-entries]')).toContainText(
    'Rabbi rejected your groceries ৳500 · Receipt not clear',
  );

  // Rabbi deletes the confirmed ৳420: the cost per meal is "—" again.
  await rabbi.goto('/expenses');
  await rabbi
    .locator('[data-test-entry]', { hasText: 'Rice, dal' })
    .locator('[data-test-entry-link]')
    .click();
  await rabbi.locator('[data-test-delete-entry]').click();
  const deleted = answered(rabbi, 'POST', 'entries/');
  await rabbi.locator('[data-test-delete-send]').click();
  await deleted;
  // He lands back on Expenses at the entry's month, without the row.
  await expect(rabbi).toHaveURL(/\/expenses\?month=\d{4}-\d{2}-01$/);
  await expect(
    rabbi.locator('[data-test-entry]', { hasText: 'Rice, dal' }),
  ).toHaveCount(0);
  await rabbi.goto('/meals');
  await expect(rabbi.locator('[data-test-cost-per-meal]')).toHaveText('—');
});
