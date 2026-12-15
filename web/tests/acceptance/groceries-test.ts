import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, triggerEvent, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  type GroceryFields,
  decideEntryApi,
  entriesApi,
  entry,
  saveGroceriesApi,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';

module('Acceptance | groceries', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: a member adds groceries and the owner confirms them on Home', async function (assert) {
    // GIVEN Maruf (a member) is logged in; nothing is recorded in December
    // WHEN  on Expenses he adds ৳450 of "Potatoes, onions, eggs" bought on
    //       12 Dec, with a photo of the receipt, and saves; he logs out, the
    //       owner logs in and presses Confirm on it in Home's Needs you
    // THEN  Maruf's row reads Waiting; Needs you lists "Maruf · ৳450 ·
    //       Potatoes, onions, eggs"; Confirm sends one confirm and Home is
    //       "All caught up"
    const log = requestLog();
    const sent: GroceryFields[] = [];
    worker.use(
      log.handler,
      loggedInAs('member'),
      ...uploadsApi(),
      entriesApi(),
      saveGroceriesApi(
        (fields) =>
          entry({
            id: fields.id,
            receipt_id: fields.receipt_id,
            can_withdraw: true,
          }),
        sent,
      ),
      http.post('*/api/v1/auth/log-out', () => {
        worker.use(notLoggedIn);
        return HttpResponse.json({ success: true, message: 'Logged out' });
      }),
    );
    await visit('/expenses');
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    const saved = sent[0]!;
    assert
      .dom(`[data-test-entry="${saved.id}"] [data-test-entry-status]`)
      .hasText('Waiting');

    // Handlers added later come first: the log goes first again.
    worker.use(
      log.handler,
      waitingEntriesApi([entry({ id: saved.id, can_confirm: true })]),
      decideEntryApi(
        entry({
          id: saved.id,
          status: 'confirmed',
          decided_by: 'Rabbi Hasan',
        }),
      ),
    );
    await click('[data-test-log-out]');
    // The owner logs in on this computer.
    worker.use(loggedInAs('owner'));
    await visit('/');
    assert.dom('[data-test-change-requests] h2').hasText('Needs you');
    assert
      .dom(`[data-test-waiting-entry="${saved.id}"]`)
      .includesText('Maruf · ৳450 · Potatoes, onions, eggs');

    log.clear();
    await click(`[data-test-confirm-entry="${saved.id}"]`);

    assert.deepEqual(await log.sent(), [`POST entries/${saved.id}/confirm`]);
    assert.dom('[data-test-empty-state="inbox"]').exists();
  });
});
