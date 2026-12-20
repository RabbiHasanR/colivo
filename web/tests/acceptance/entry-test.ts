import { module, test } from 'qunit';
import { click, currentURL, fillIn, visit } from '@ember/test-helpers';
import { HttpResponse, http } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  type DeleteFields,
  type GroceryEditFields,
  deleteEntryApi,
  editEntryApi,
  entriesApi,
  entriesMonth,
  ENTRY_ID,
  entry,
  entryApi,
  entryUpdatesApi,
  historyRow,
} from 'colivo-web/tests/helpers/entries';

module('Acceptance | entry page', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: a member opens their waiting entry, edits it and deletes it', async function (assert) {
    // GIVEN Maruf (a member) is logged in; his ৳450 of groceries on 12 Dec
    //       wait, listed on Expenses
    // WHEN  he opens the row, presses Edit, makes the amount ৳400 "Why:
    //       typo" and saves; then presses Delete, chooses Entered twice and
    //       deletes
    // THEN  the edit sends the amount and the reason; the page shows ৳400
    //       and the history "Amount ৳450 → ৳400" with "typo"; the delete
    //       sends Entered twice and lands on December's Expenses, where
    //       the row is gone
    const waiting = entry({
      can_withdraw: true,
      can_edit: true,
      can_delete: true,
    });
    const created = historyRow();
    const editedRow = historyRow({
      action: 'edited',
      changes: [{ field: 'amount', old: '450.00', new: '400.00' }],
      note: 'typo',
    });
    const spendable = {
      grocery_fund: '0.00',
      given: '0.00',
      home_fund: '0.00',
    };
    const edited = entry({
      ...waiting,
      amount: '400.00',
      pocket_part: '400.00',
      history: [editedRow, created],
      spendable,
    });
    const edits: GroceryEditFields[] = [];
    const deletes: DeleteFields[] = [];
    worker.use(
      loggedInAs('member'),
      // As the API: a deleted entry is no longer listed (B42).
      http.get('*/api/v1/entries', () =>
        HttpResponse.json({
          success: true,
          message: 'Entries',
          data: entriesMonth({ entries: deletes.length ? [] : [waiting] }),
        }),
      ),
      entryApi({ ...waiting, history: [created], spendable }),
      editEntryApi(edited, edits),
      deleteEntryApi(
        entry({
          ...edited,
          status: 'deleted',
          delete_reason: 'entered_twice',
          decided_by: 'Maruf',
          can_withdraw: false,
          can_edit: false,
          can_delete: false,
          spendable: null,
          history: [
            historyRow({ action: 'deleted', reason: 'entered_twice' }),
            editedRow,
            created,
          ],
        }),
        deletes,
      ),
    );

    await visit('/expenses');
    await click(`[data-test-entry="${waiting.id}"] [data-test-entry-link]`);
    await click('[data-test-edit-entry]');
    await fillIn('[data-test-groceries-amount]', '400');
    await fillIn('[data-test-groceries-reason]', 'typo');
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      edits.map(({ amount, reason }) => ({ amount, reason })),
      [{ amount: '400', reason: 'typo' }],
    );
    assert.dom('[data-test-entry-amount]').hasText('৳400');
    assert
      .dom('[data-test-history-row]')
      .includesText('Amount ৳450 → ৳400')
      .includesText('typo');

    await click('[data-test-delete-entry]');
    await click('[data-test-delete-reason="entered_twice"]');
    await click('[data-test-delete-send]');

    assert.deepEqual(deletes, [{ reason: 'entered_twice', note: null }]);
    assert.strictEqual(currentURL(), '/expenses?month=2026-12-01');
    assert.dom(`[data-test-entry="${waiting.id}"]`).doesNotExist();
  });

  test.todo(
    'acceptance: the owner adds groceries for Maruf; Maruf sees them on Your entries, opens them, sees the receipt and goes back to Expenses',
    async function (assert) {
      // GIVEN Maruf (a member) is logged in; Rabbi recorded ৳450 of
      //       groceries Maruf bought on 12 Dec, saved confirmed, with a photo
      //       of the receipt
      // WHEN  Maruf opens Home, presses Details › on Your entries' row, then
      //       ‹ Expenses
      // THEN  Home says "Rabbi added groceries for you ৳450"; the entry page
      //       shows the receipt photo; ‹ Expenses lands on December's
      //       Expenses
      const added = entry({
        status: 'confirmed',
        created_by: 'Rabbi Hasan',
        decided_by: 'Rabbi Hasan',
      });
      const photo = 'data:image/jpeg;base64,';
      worker.use(
        loggedInAs('member'),
        entryUpdatesApi([added]),
        entryApi({
          ...added,
          history: [historyRow({ by: 'Rabbi Hasan' })],
          receipt_url: photo,
          receipt_type: 'image/jpeg',
        }),
        entriesApi(entriesMonth({ entries: [added] })),
      );

      await visit('/');

      assert
        .dom(`[data-test-entry-update="${added.id}"]`)
        .includesText('Rabbi added groceries for you ৳450');
      await click('[data-test-update-details]');
      assert.dom('[data-test-receipt-picture]').hasAttribute('src', photo);
      await click('[data-test-back-to-expenses]');
      assert.strictEqual(currentURL(), '/expenses?month=2026-12-01');
    },
  );

  test('an entry the API does not find lands on Expenses', async function (assert) {
    // GIVEN an entry that isn't there (deleted from the database, or
    //       another home's)
    // WHEN  its page is visited
    // THEN  Expenses opens instead
    worker.use(
      loggedInAs('member'),
      entriesApi(),
      http.get(`*/api/v1/entries/${ENTRY_ID}`, () =>
        HttpResponse.json(
          { success: false, message: 'Entry not found.' },
          { status: 404 },
        ),
      ),
    );

    await visit(`/expenses/entries/${ENTRY_ID}`);

    assert.strictEqual(currentURL(), '/expenses');
  });
});
