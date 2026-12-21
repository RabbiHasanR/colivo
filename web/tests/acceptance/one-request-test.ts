import { module, test } from 'qunit';
import {
  click,
  fillIn,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupClock } from 'colivo-web/tests/helpers/clock';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  entriesApi,
  entry,
  saveFundInApi,
} from 'colivo-web/tests/helpers/entries';
import {
  fundsApi,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import { contactsApi, rahima, salma } from 'colivo-web/tests/helpers/contacts';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import { roomA, roomB, roomsApi } from 'colivo-web/tests/helpers/rooms';
import {
  pdfFile,
  pngFile,
  uploadLog,
  uploadsApi,
} from 'colivo-web/tests/helpers/files';

/**
 * A save makes one request and reads nothing after it, however long ago the
 * list was read (B91). Each list here was read two minutes before the save.
 */
module('Acceptance | one request per save', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);
  const clock = setupClock(hooks);

  test('acceptance: owner adds a contact with a photo and a document two minutes after opening Contacts, in one save and no read', async function (assert) {
    // GIVEN the owner opened Contacts (Rahima) two minutes ago
    // WHEN  they add SpeedNet with a photo and "contract.pdf"
    // THEN  each file is started, then one save adds SpeedNet; nothing is
    //       read, and the list shows SpeedNet with its document
    const uploads = uploadLog();
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...uploadsApi(uploads),
      ...contactsApi([rahima], uploads),
    );
    await visit('/contacts');
    log.clear();
    clock.forward(2);

    await click('[data-test-add-contact]');
    await fillIn('[data-test-contact-name]', 'SpeedNet');
    await select('[data-test-contact-kind]', 'internet');
    await fillIn('[data-test-contact-started-on]', '2025-01-01');
    await triggerEvent('[data-test-contact-photo] input', 'change', {
      files: [pngFile('speednet.png')],
    });
    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [pdfFile('contract.pdf')],
    });
    await click('[data-test-contact-submit]');

    assert
      .dom(
        '[data-test-contact-row="SpeedNet"] [data-test-view-document="contract.pdf"]',
      )
      .exists();
    assert.deepEqual(await log.sent(), [
      'POST attachments',
      'POST attachments',
      'POST contacts',
    ]);
  });

  /** The names in the list on screen, top to bottom. */
  function rowNames(): string[] {
    return [...document.querySelectorAll('[data-test-member-row]')].map((row) =>
      row.getAttribute('data-test-member-row')!,
    );
  }

  test('adding, deactivating and reactivating a member each make one request', async function (assert) {
    // GIVEN the owner opened Members (Maruf and Rabbi Hasan) two minutes ago
    // WHEN  they add Abir, deactivate Maruf, then reactivate him
    // THEN  Abir shows in his A to Z place, Maruf goes to Past and comes
    //       back, and each change is one request with no read
    const log = requestLog();
    const maruf = member();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...membersApi([maruf, owner]),
      ...roomsApi([roomA]),
    );
    await visit('/members');
    log.clear();
    clock.forward(2);

    await click('[data-test-add-member]');
    // Opening the form reads the rooms (B136); the save is what counts here.
    log.clear();
    await fillIn('[data-test-add-member-name]', 'Abir');
    await fillIn('[data-test-add-member-contact]', '01812 345679');
    await fillIn('[data-test-add-member-joined-on]', '2026-11-21');
    await click('[data-test-add-member-submit]');
    assert.deepEqual(rowNames(), ['Abir', 'Maruf', 'Rabbi Hasan']);
    assert.deepEqual(await log.sent(), ['POST members']);

    log.clear();
    await click('[data-test-deactivate="Maruf"]');
    await click('[data-test-deactivate-confirm]');
    assert.deepEqual(rowNames(), ['Abir', 'Rabbi Hasan']);
    await click('[data-test-tab="past"]');
    assert.deepEqual(rowNames(), ['Maruf']);
    assert.deepEqual(await log.sent(), [`POST members/${maruf.id}/deactivate`]);

    log.clear();
    await click('[data-test-reactivate="Maruf"]');
    await fillIn('[data-test-reactivate-on]', '2026-11-25');
    await click('[data-test-reactivate-confirm]');
    assert.deepEqual(rowNames(), []);
    await click('[data-test-tab="current"]');
    assert.deepEqual(rowNames(), ['Abir', 'Maruf', 'Rabbi Hasan']);
    assert.deepEqual(await log.sent(), [`POST members/${maruf.id}/reactivate`]);
  });

  test("saving a member's ID on their page shows its type there and in the list", async function (assert) {
    // GIVEN the owner opened Members two minutes ago; Maruf has no ID
    // WHEN  they save his passport on his page, then go back to Members
    // THEN  his page and his row say "Passport ✓" after one save and no read
    const log = requestLog();
    const maruf = member();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...uploadsApi(),
      http.put('*/api/v1/members/:id/id-document', () =>
        HttpResponse.json({
          success: true,
          message: 'ID document saved',
          data: { ...maruf, id_document_type: 'passport' },
        }),
      ),
      ...membersApi([maruf, owner]),
    );
    await visit('/members');
    await click('[data-test-member-row="Maruf"]');
    await click('[data-test-change-id]');
    await select('[data-test-id-type]', 'passport');
    await fillIn('[data-test-id-number]', 'A1234567');
    await triggerEvent('[data-test-id-front] input', 'change', {
      files: [pngFile('passport.png')],
    });
    log.clear();
    clock.forward(2);

    await click('[data-test-id-document-save]');
    assert.dom('[data-test-id-document-row]').includesText('Passport');
    await click('[data-test-back-to-members]');

    assert
      .dom('[data-test-member-row="Maruf"] [data-test-member-id]')
      .hasText('Passport ✓');
    assert.deepEqual(await log.sent(), [`PUT members/${maruf.id}/id-document`]);
  });

  test('removing a room makes one request and updates the total', async function (assert) {
    // GIVEN the owner opened Rooms two minutes ago: Room A (৳6,670, nobody in
    //       it) and Room B (৳7,775)
    // WHEN  they remove Room A
    // THEN  Room B is left, the total is ৳7,775, and only the removal is sent
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'), ...roomsApi([roomA, roomB]));
    await visit('/settings/rooms');
    log.clear();
    clock.forward(2);

    await click('[data-test-edit-room="Room A"]');
    await click('[data-test-remove-room]');
    await click('[data-test-remove-room-confirm]');

    assert.dom('[data-test-room-row]').exists({ count: 1 });
    assert.dom('[data-test-room-row="Room B"]').exists();
    assert.dom('[data-test-rooms-total-rent]').hasText('৳7,775');
    assert.deepEqual(await log.sent(), [`DELETE rooms/${roomA.id}`]);
  });

  test('Working again moves a past contact back to Current', async function (assert) {
    // GIVEN the owner opened Contacts and its Past tab two minutes ago:
    //       Rahima now, and Salma, the cook since 1 Mar 2026, who left
    // WHEN  they press Working again on Salma and confirm
    // THEN  the dialog said what stays; Salma is under Current since 1 Mar
    //       2026, not Past; and only that is sent
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...contactsApi([rahima, salma]),
    );
    await visit('/contacts');
    await click('[data-test-contacts-tab="past"]');
    log.clear();
    clock.forward(2);

    await click('[data-test-reactivate-contact="Salma Khatun"]');
    assert
      .dom('[data-test-reactivate-contact-dialog]')
      .hasAttribute('aria-label', 'Bring back Salma Khatun?')
      .includesText('1 Mar 2026');
    await click('[data-test-reactivate-contact-confirm]');

    assert
      .dom('[data-test-contacts-past] [data-test-contact-row]')
      .doesNotExist();
    await click('[data-test-contacts-tab="current"]');
    assert
      .dom(
        '[data-test-contacts-current] [data-test-contact-row="Salma Khatun"]',
      )
      .includesText('Since 1 Mar 2026');
    assert.deepEqual(await log.sent(), [
      `POST contacts/${salma.id}/reactivate`,
    ]);
  });

  test.todo(
    'acceptance: putting money in shows the new cash with one request',
    async function (assert) {
      // GIVEN the owner, holding nothing of the grocery fund, opened Expenses →
      //       Funds
      // WHEN  they put in ৳2,000 they got themselves and save it
      // THEN  one save is sent and nothing is read; the page says the owner
      //       holds ৳2,000
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('owner', { id: owner.id }),
        ...uploadsApi(),
        ...membersApi([owner]),
        entriesApi(),
        ...fundsApi([
          groceryFund({ holders: [holder(owner, '0.00', 'owner')] }),
          homeFund(),
        ]),
        saveFundInApi((fields) => ({
          ...entry({
            id: fields.id,
            kind: 'fund_in',
            amount: '2000.00',
            pocket_part: '2000.00',
            fund: 'grocery',
            member: { id: owner.id, name: owner.name },
            holder: { id: owner.id, name: owner.name },
            status: 'confirmed',
          }),
          funds: [
            groceryFund({
              total: '2000.00',
              held: '2000.00',
              holders: [holder(owner, '2000.00', 'owner')],
            }),
          ],
          spendable_by: [
            {
              member_id: owner.id,
              grocery_fund: '2000.00',
              given: '0.00',
              home_fund: '0.00',
            },
          ],
        })),
      );
      await visit('/expenses/funds');
      await click('[data-test-put-money-in]');
      await click(`[data-test-who-got-it="${owner.id}"]`);
      await fillIn('[data-test-fund-in-amount]', '2000');
      await triggerEvent('[data-test-fund-in-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      log.clear();

      await click('[data-test-save-fund-in]');

      assert.dom('[data-test-holders="grocery"]').includesText('৳2,000');
      assert.deepEqual(await log.sent(), ['POST entries/fund-in']);
    },
  );
});
