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
  homeSummary,
  homeSummaryApi,
} from 'colivo-web/tests/helpers/home-summary';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import {
  type GroceryFields,
  decideEntryApi,
  entriesApi,
  entriesMonth,
  entry,
  entryUpdatesApi,
  saveGroceriesApi,
  waitingEntriesApi,
  MARUF,
  spent,
  summaryApi,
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
    //       Potatoes, onions, eggs"; Confirm sends one confirm, Home's
    //       summary is read again and Home is "All caught up"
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
    await click('[data-test-add-expense]');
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

    assert.deepEqual(await log.sent(), [
      `POST entries/${saved.id}/confirm`,
      'GET home/summary',
    ]);
    assert.dom('[data-test-empty-state="inbox"]').exists();
  });

  test('acceptance: the owner saves groceries and the total changes with no second read', async function (assert) {
    // GIVEN the owner is logged in; December has ৳300 of groceries confirmed
    // WHEN  on Expenses the owner adds ৳500 of "Fish, eggs" bought on 12 Dec,
    //       with a receipt photo, and saves; the API answers it confirmed,
    //       with December's confirmed groceries now ৳800
    // THEN  the only request the save sends is its POST, with no read of the
    //       month again; the new row reads Confirmed and Groceries ৳800
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...membersApi(),
      ...uploadsApi(),
      entriesApi(
        entriesMonth({
          entries: [
            entry({
              id: '01a1fd00-0000-7000-8000-0000000e0300',
              amount: '300.00',
              pocket_part: '300.00',
              status: 'confirmed',
            }),
          ],
        }),
      ),
      summaryApi({ spent: spent('300.00') }),
      saveGroceriesApi((fields) => ({
        ...entry({
          id: fields.id,
          amount: '500.00',
          pocket_part: '500.00',
          note: 'Fish, eggs',
          receipt_id: fields.receipt_id,
          status: 'confirmed',
          created_by: 'Rabbi Hasan',
        }),
        spent: spent('800.00'),
      })),
    );
    await visit('/expenses');
    await click('[data-test-add-expense]');
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await fillIn('[data-test-groceries-amount]', '500');
    await fillIn('[data-test-groceries-items]', 'Fish, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    log.clear();
    await click('[data-test-save-groceries]');

    assert.deepEqual(await log.sent(), ['POST entries/groceries']);
    assert.dom('[data-test-entry-status]').exists({ count: 2 });
    assert.dom('[data-test-spent="groceries"]').includesText('৳800');
  });

  test('acceptance: a member adds groceries as three priced items', async function (assert) {
    // GIVEN Maruf (a member) is logged in; nothing is recorded in December
    // WHEN  on Expenses he adds three items, Rice ৳300, Oil ৳180.50 and
    //       Chicken ৳420, with a receipt photo, and saves
    // THEN  the Amount shows their running sum ৳900.50 before saving; the
    //       save sends the three items and no amount or items text; his
    //       row reads "Rice, Oil, Chicken"
    const sent: GroceryFields[] = [];
    const lines = [
      { name: 'Rice', price: '300.00' },
      { name: 'Oil', price: '180.50' },
      { name: 'Chicken', price: '420.00' },
    ];
    worker.use(
      loggedInAs('member'),
      ...uploadsApi(),
      entriesApi(),
      saveGroceriesApi(
        (fields) =>
          entry({
            id: fields.id,
            amount: '900.50',
            pocket_part: '900.50',
            note: null,
            lines,
            receipt_id: fields.receipt_id,
            can_withdraw: true,
          }),
        sent,
      ),
    );
    await visit('/expenses');
    await click('[data-test-add-expense]');
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    for (const [index, line] of [
      ['Rice', '300'],
      ['Oil', '180.50'],
      ['Chicken', '420'],
    ].entries()) {
      await click('[data-test-add-line]');
      await fillIn(
        `[data-test-line="${index}"] [data-test-line-name]`,
        line[0]!,
      );
      await fillIn(
        `[data-test-line="${index}"] [data-test-line-price]`,
        line[1]!,
      );
    }
    assert.dom('[data-test-groceries-amount]').hasValue('900.50');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    await click('[data-test-save-groceries]');

    const saved = sent[0]!;
    assert.deepEqual(saved.lines, [
      { name: 'Rice', price: '300' },
      { name: 'Oil', price: '180.50' },
      { name: 'Chicken', price: '420' },
    ]);
    assert.strictEqual(saved.amount, undefined);
    assert.strictEqual(saved.items, undefined);
    assert
      .dom(`[data-test-entry="${saved.id}"]`)
      .includesText('Rice, Oil, Chicken');
  });

  test('the owner adds groceries from Home and its stat cards show the summary read again', async function (assert) {
    // GIVEN the owner is on Home; no groceries are confirmed this month
    // WHEN  she adds ৳450 of groceries from Quick actions → Add expense
    //       (saved confirmed)
    // THEN  the summary is read again once, and the Groceries and Cost per
    //       meal cards show it: ৳450 and ৳45
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...uploadsApi(),
      ...membersApi([owner, member()]),
      saveGroceriesApi((fields) => ({
        ...entry({
          id: fields.id,
          status: 'confirmed',
          decided_by: 'Rabbi Hasan',
        }),
        spent: spent('450.00'),
      })),
    );
    await visit('/');
    assert
      .dom('[data-test-stat="groceries"] [data-test-stat-value]')
      .hasText('৳0');

    worker.use(
      log.handler,
      homeSummaryApi(
        homeSummary({
          groceries: '450.00',
          cost_per_meal: '45.00',
          billable_meals: '10',
        }),
      ),
    );
    log.clear();
    await click('[data-test-quick-add-expense]');
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');
    await visit('/');

    const reads = (await log.sent()).filter(
      (each) => each === 'GET home/summary',
    );
    assert.deepEqual(reads, ['GET home/summary'], 'it is read again once');
    assert
      .dom('[data-test-stat="groceries"] [data-test-stat-value]')
      .hasText('৳450');
    assert
      .dom('[data-test-stat="cost-per-meal"] [data-test-stat-value]')
      .hasText('৳45');
  });

  test('acceptance: a member adds groceries from Home and later sees them rejected on Home', async function (assert) {
    // GIVEN Maruf (a member) is logged in, on Home
    // WHEN  he presses Quick actions → Add expense, adds ৳450 of
    //       "Potatoes, onions, eggs" with a receipt and saves; later Hijam
    //       rejects them as "Receipt not clear" and Maruf comes back to Home
    // THEN  saving sends the groceries and closes the dialog, with no second
    //       read of the month's meals (they wait, so no figure changes);
    //       back on Home, Your entries reads "Hijam rejected your groceries
    //       ৳450 · Receipt not clear" with the note, and Details › opens it
    const log = requestLog();
    const sent: GroceryFields[] = [];
    worker.use(
      log.handler,
      loggedInAs('member', { id: MARUF.id }),
      ...uploadsApi(),
      entriesApi(),
      saveGroceriesApi(
        (fields) => entry({ id: fields.id, receipt_id: fields.receipt_id }),
        sent,
      ),
    );
    await visit('/');
    log.clear();

    await click('[data-test-quick-add-expense]');
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    const saved = sent[0]!;
    assert.dom('[data-test-add-expense-dialog]').doesNotExist();
    const reads = await log.sent();
    assert.true(reads.includes('POST entries/groceries'));
    assert.false(reads.includes('GET meals'), 'no second read of the meals');

    worker.use(
      entryUpdatesApi([
        entry({
          id: saved.id,
          status: 'rejected',
          decided_by: 'Hijam Shusil',
          reject_reason: 'receipt_unclear',
          reject_note: 'The total is cut off',
        }),
      ]),
    );
    await visit('/expenses');
    await visit('/');

    const row = `[data-test-entry-update="${saved.id}"]`;
    assert
      .dom(row)
      .includesText('Hijam rejected your groceries ৳450 · Receipt not clear');
    assert
      .dom(`${row} [data-test-entry-update-note]`)
      .hasText('The total is cut off');
    assert
      .dom(`${row} [data-test-update-details]`)
      .hasAttribute('href', `/expenses/entries/${saved.id}`);
  });
});
