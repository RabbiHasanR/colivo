import { expect, test, type Page } from '@playwright/test';
import { logIn, randomPhone, signUp, todayInDhaka } from './helpers';

/**
 * Phase 2's journey (specs/testing.md → Test levels): setting up a home,
 * with the real web app, the real backend and MinIO from `docker compose
 * up`. No mocks: the ID images really go to the bucket.
 */

// A tiny real PNG (one pixel), as a member's ID image.
const PNG = Buffer.from(
  '89504e470d0a1a0a0000000d4948445200000001000000010806000000' +
    '1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082',
  'hex',
);

function image(name: string) {
  return { name, mimeType: 'image/png', buffer: PNG };
}

/** The owner adds a room on Rooms. */
async function addRoom(page: Page, name: string, rent: string, beds: string) {
  await page.goto('/settings/rooms');
  await page.locator('[data-test-add-room]').first().click();
  await page.locator('[data-test-room-name]').fill(name);
  await page.locator('[data-test-room-rent]').fill(rent);
  await page.locator('[data-test-room-beds]').fill(beds);
  await page.locator('[data-test-room-submit]').click();
  await expect(page.locator(`[data-test-room-row="${name}"]`)).toBeVisible();
}

test('the owner sets up the home, and a member sees their room, ID and the cook', async ({
  browser,
}) => {
  // GIVEN Rabbi signs up and creates "Setup Flat"
  // WHEN  he sets the landlord's rent, adds Room A and Room B, adds Maruf to
  //       Room B with his NID's front and back, saves the rules, adds the
  //       cook and a Cook bill paid to her
  // THEN  setup is done, so Home shows no checklist; Maruf logs in and sees
  //       Room B, his NID and the cook's phone, and not the landlord
  test.setTimeout(120_000);
  const marufPhone = randomPhone('0181');
  const rabbi = await (await browser.newContext()).newPage();
  await signUp(rabbi, randomPhone('0171'), { home: 'Setup Flat' });

  await rabbi.goto('/settings/home');
  await rabbi.locator('[data-test-edit-landlord]').click();
  await rabbi.locator('[data-test-landlord-name]').fill('Nurul Hossain');
  await rabbi.locator('[data-test-landlord-save]').click();
  await rabbi.locator('[data-test-edit-home]').click();
  await rabbi.locator('[data-test-home-rent]').fill('15645');
  await rabbi.locator('[data-test-home-save]').click();
  await expect(rabbi.locator('[data-test-fact="Monthly rent"]')).toHaveText(
    '৳15,645',
  );
  await addRoom(rabbi, 'Room A', '6670', '1');
  await addRoom(rabbi, 'Room B', '7775', '2');

  await rabbi.goto('/members');
  await rabbi.locator('[data-test-add-member]').click();
  await rabbi.locator('[data-test-add-member-name]').fill('Maruf');
  await rabbi.locator('[data-test-add-member-contact]').fill(marufPhone.local);
  await rabbi.locator('[data-test-add-member-joined-on]').fill(todayInDhaka());
  const roomB = await rabbi
    .locator('[data-test-add-member-room] option', { hasText: 'Room B' })
    .getAttribute('value');
  await rabbi.locator('[data-test-add-member-room]').selectOption(roomB);
  await rabbi.locator('[data-test-id-type]').selectOption('nid');
  await rabbi.locator('[data-test-id-number]').fill('1234567890');
  await rabbi
    .locator('[data-test-id-front] input')
    .setInputFiles(image('front.png'));
  await rabbi
    .locator('[data-test-id-back] input')
    .setInputFiles(image('back.png'));
  await expect(rabbi.locator('[data-test-id-images]')).toContainText('Back ✓');
  await rabbi.locator('[data-test-add-member-submit]').click();
  await expect(
    rabbi.locator('[data-test-member-row="Maruf"] [data-test-member-id]'),
  ).toHaveText('NID ✓');

  await rabbi.goto('/settings');
  await rabbi.locator('[data-test-save-rules]').click();
  await rabbi.goto('/contacts');
  await rabbi.locator('[data-test-add-contact]').click();
  await rabbi.locator('[data-test-contact-name]').fill('Rahima Begum');
  await rabbi.locator('[data-test-contact-kind]').selectOption('cook');
  await rabbi.locator('[data-test-contact-started-on]').fill(todayInDhaka());
  await rabbi.locator('[data-test-method-value="phone-0"]').fill('01911223344');
  await rabbi.locator('[data-test-contact-submit]').click();
  await expect(
    rabbi.locator('[data-test-contact-row="Rahima Begum"]'),
  ).toBeVisible();
  await rabbi.goto('/settings/bills');
  await rabbi.locator('[data-test-add-bill]').click();
  await rabbi.locator('[data-test-bill-name]').fill('Cook');
  await rabbi.locator('[data-test-bill-class]').selectOption('postpaid');
  await rabbi
    .locator('[data-test-bill-paid-to]')
    .selectOption({ label: 'Rahima Begum (Cook)' });
  await rabbi.locator('[data-test-bill-submit]').click();
  await rabbi.goto('/');
  // Every step is done, so Home no longer shows the checklist (group 9).
  await expect(rabbi.locator('[data-test-empty-state="inbox"]')).toBeVisible();
  await expect(rabbi.locator('[data-test-setup-checklist]')).toHaveCount(0);

  const maruf = await (await browser.newContext()).newPage();
  await logIn(maruf, marufPhone);
  await expect(maruf.locator('[data-test-first-log-in-room]')).toHaveText(
    'Room B',
  );
  await maruf.locator('[data-test-go-to-my-home]').click();
  await maruf.goto('/profile');
  await expect(maruf.locator('[data-test-id-document-row]')).toContainText(
    'ID document · NID · uploaded ✓',
  );
  await maruf.goto('/contacts');
  await expect(
    maruf.locator('[data-test-contact-row="Rahima Begum"]'),
  ).toContainText('01911-223344');
  await expect(
    maruf.locator('[data-test-contact-row="Nurul Hossain"]'),
  ).toHaveCount(0);
});
