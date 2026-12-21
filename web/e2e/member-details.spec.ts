import { expect, test } from '@playwright/test';
import { logIn, randomPhone, signUp, todayInDhaka } from './helpers';

/**
 * Phase 3b's journey (specs/testing.md → Test levels): a real browser, the
 * real web app and the real backend from `docker compose up`. No mocks.
 */

/** The date `days` before `isoDate`, as the date inputs take it. */
function daysBefore(isoDate: string, days: number): string {
  const day = new Date(`${isoDate}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() - days);
  return day.toISOString().slice(0, 10);
}

test('the owner undoes a mistaken leaving, and the member sees the owner’s phone', async ({
  browser,
}) => {
  // GIVEN the backend, PostgreSQL and Redis are running (docker compose up)
  // WHEN  an owner adds Maruf, who joined 3 days ago; deactivates him from
  //       yesterday by mistake and reactivates him from today; then undoes
  //       the leaving; Maruf logs in and opens Members
  // THEN  Maruf has two stays after the reactivation and one after the undo;
  //       Maruf sees the owner's phone on Members
  const ownerPhone = randomPhone('0171');
  const marufPhone = randomPhone('0181');
  const owner = await (await browser.newContext()).newPage();
  const maruf = await (await browser.newContext()).newPage();
  const today = todayInDhaka();

  await signUp(owner, ownerPhone);
  await owner.locator('[data-test-nav-members]').click();
  await owner.locator('[data-test-add-member]').click();
  await owner.locator('[data-test-add-member-name]').fill('Maruf');
  await owner.locator('[data-test-add-member-contact]').fill(marufPhone.local);
  await owner
    .locator('[data-test-add-member-joined-on]')
    .fill(daysBefore(today, 3));
  await owner.locator('[data-test-add-member-submit]').click();
  await owner.locator('[data-test-member-row="Maruf"]').click();
  await expect(owner.locator('[data-test-stay]')).toHaveCount(1);

  await owner.locator('[data-test-deactivate="Maruf"]').click();
  await owner.locator('[data-test-deactivate-on]').fill(daysBefore(today, 1));
  await owner.locator('[data-test-deactivate-confirm]').click();
  await expect(owner.locator('[data-test-fact="Status"]')).toHaveText(
    'Inactive',
  );
  await owner.locator('[data-test-reactivate="Maruf"]').click();
  await owner.locator('[data-test-reactivate-on]').fill(today);
  await owner.locator('[data-test-reactivate-confirm]').click();
  await expect(owner.locator('[data-test-stay]')).toHaveCount(2);

  await owner.locator('[data-test-undo-leaving]').click();
  await owner
    .locator('[data-test-undo-leaving-dialog] [data-test-confirm]')
    .click();
  await expect(owner.locator('[data-test-stay]')).toHaveCount(1);
  await expect(owner.locator('[data-test-stay]')).toContainText('– now');
  await expect(owner.locator('[data-test-fact="Status"]')).toHaveText('Active');

  await logIn(maruf, marufPhone);
  await maruf.locator('[data-test-go-to-my-home]').click();
  await expect(maruf).toHaveURL(/\/$/);
  await maruf.locator('[data-test-nav-members]').click();
  await expect(
    maruf.locator(
      '[data-test-member-row="Rabbi Hasan"] [data-test-member-phone]',
    ),
  ).toHaveText(ownerPhone.e164);
});
