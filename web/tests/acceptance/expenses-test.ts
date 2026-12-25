import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  currentURL,
  fillIn,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  billCategoriesApi,
  billCategory,
  startingBills,
} from 'colivo-web/tests/helpers/bill-categories';
import { addBillApi, bill, payBillApi } from 'colivo-web/tests/helpers/bills';
import {
  ENTRY_ID,
  HIJAM,
  decideEntryApi,
  entriesApi,
  entriesMonth,
  entry,
  entryApi,
  historyRow,
  spent,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  fundsApi,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import {
  membersApi,
  owner,
  publicMembersApi,
} from 'colivo-web/tests/helpers/members';

const HIJAMS_ID = '01a1fd00-0000-7000-8000-0000000e0002';

module('Acceptance | expenses', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test("a click on a row opens its entry's page", async function (assert) {
    // GIVEN Maruf (a member) is logged in; December lists his ৳450 of
    //       groceries
    // WHEN  he clicks the row, away from its buttons
    // THEN  the entry's page opens
    worker.use(
      loggedInAs('member'),
      entriesApi(entriesMonth({ entries: [entry()] })),
      entryApi(entry({ history: [historyRow()] })),
    );
    await visit('/expenses');

    await click(`[data-test-entry="${ENTRY_ID}"]`);

    assert.strictEqual(currentURL(), `/expenses/entries/${ENTRY_ID}`);
  });

  test("a row's own Withdraw withdraws it and stays on Expenses", async function (assert) {
    // GIVEN Maruf (a member) is logged in; his ৳450 of groceries wait
    // WHEN  he presses the row's Withdraw
    // THEN  it is withdrawn and Expenses stays open
    worker.use(
      loggedInAs('member'),
      entriesApi(entriesMonth({ entries: [entry({ can_withdraw: true })] })),
      decideEntryApi(entry({ status: 'withdrawn' })),
    );
    await visit('/expenses');

    await click(`[data-test-withdraw-entry="${ENTRY_ID}"]`);

    assert.strictEqual(currentURL(), '/expenses');
    assert.dom(`[data-test-entry="${ENTRY_ID}"]`).includesText('Withdrawn');
  });

  test("the month picker shows another month's groceries", async function (assert) {
    // GIVEN Maruf (a member) is logged in; December has no groceries yet,
    //       November has Hijam's ৳620
    // WHEN  he opens Expenses from the menu and picks November 2026
    // THEN  Expenses shows December first, then November's groceries and
    //       what they cost; the address names November
    const november = entriesMonth({
      month: '2026-11-01',
      entries: [
        entry({
          id: HIJAMS_ID,
          occurred_on: '2026-11-10',
          amount: '620.00',
          pocket_part: '620.00',
          member: HIJAM,
          status: 'confirmed',
        }),
      ],
      spent: spent('620.00'),
    });
    worker.use(
      loggedInAs('member'),
      http.get('*/api/v1/entries', ({ request }) => {
        const asked = new URL(request.url).searchParams.get('month');
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: asked === '2026-11-01' ? november : entriesMonth(),
        });
      }),
    );
    await visit('/');
    await click('[data-test-nav-expenses]');
    assert.dom('[data-test-spent="groceries"]').includesText('৳0');

    await fillIn('[data-test-expenses-month]', '2026-11-01');

    assert.strictEqual(currentURL(), '/expenses?month=2026-11-01');
    assert.dom(`[data-test-entry="${HIJAMS_ID}"]`).exists();
    assert.dom('[data-test-spent="groceries"]').includesText('৳620');
  });

  test('the tab and month are in the address, and changing tab reads nothing', async function (assert) {
    // GIVEN Maruf (a member) opens Expenses at November's Groceries, by its
    //       address; November has his groceries and Hijam's internet bill
    // WHEN  he opens Bills and household, then All
    // THEN  each tab is in the address with the month, and nothing is read
    const log = requestLog();
    const internet = entry({
      id: HIJAMS_ID,
      kind: 'bill',
      occurred_on: '2026-11-10',
      member: HIJAM,
      created_by: HIJAM.name,
      note: null,
      bill_name: 'Internet',
    });
    worker.use(
      log.handler,
      loggedInAs('member'),
      entriesApi(
        entriesMonth({
          month: '2026-11-01',
          entries: [entry({ occurred_on: '2026-11-12' }), internet],
        }),
      ),
    );
    await visit('/expenses?month=2026-11-01&tab=groceries');
    assert.dom('[data-test-entry]').exists({ count: 1 }, 'his groceries');
    log.clear();

    await click('[data-test-expenses-tab="bills"]');
    assert.strictEqual(currentURL(), '/expenses?month=2026-11-01&tab=bills');
    assert.dom(`[data-test-entry="${HIJAMS_ID}"]`).exists();
    await click('[data-test-expenses-tab="all"]');

    assert.strictEqual(currentURL(), '/expenses?month=2026-11-01');
    assert.dom('[data-test-entry]').exists({ count: 2 }, 'both');
    assert.deepEqual(await log.sent(), []);
  });

  test('the All and Funds tabs keep the chosen month', async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  on Expenses he picks November 2026, opens the Funds tab,
    //       then All again
    // THEN  the Funds tab shows November and read November's funds;
    //       All still shows November
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member'),
      http.get('*/api/v1/entries', ({ request }) => {
        const asked = new URL(request.url).searchParams.get('month');
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: entriesMonth({ month: asked ?? '2026-12-01' }),
        });
      }),
      ...fundsApi(),
    );
    await visit('/expenses');
    await fillIn('[data-test-expenses-month]', '2026-11-01');

    await click('[data-test-expenses-tab="funds"]');

    assert.strictEqual(currentURL(), '/expenses/funds?month=2026-11-01');
    assert.dom('[data-test-expenses-month]').hasValue('2026-11-01');
    assert.true(
      (await log.sent()).includes('GET funds?month=2026-11-01'),
      "November's funds were read",
    );
    await click('[data-test-expenses-tab="all"]');
    assert.strictEqual(currentURL(), '/expenses?month=2026-11-01');
  });

  test('Expenses reads the funds only once the Funds tab opens, and going back reads only what is still to pay', async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  he opens Expenses, then Funds, then switches to All and
    //       back
    // THEN  opening Expenses reads the entries and what is still to pay;
    //       opening Funds reads the funds; going back reads only what is
    //       still to pay again, as money moved on Funds changes it
    const log = requestLog();
    worker.use(log.handler, loggedInAs('member'), entriesApi(), ...fundsApi());

    await visit('/expenses');
    const opening = await log.sent();
    log.clear();
    await click('[data-test-expenses-tab="funds"]');
    const funds = await log.sent();
    log.clear();
    await click('[data-test-expenses-tab="all"]');
    await click('[data-test-expenses-tab="funds"]');

    assert.deepEqual(opening.sort(), [
      'GET bills/to-pay',
      'GET entries',
      'GET me',
    ]);
    assert.deepEqual(funds, ['GET funds']);
    assert.deepEqual(await log.sent(), ['GET bills/to-pay']);
  });

  test("Home's Add expense opens the form on Expenses, and closing it clears the address", async function (assert) {
    // GIVEN Maruf (a member) is on Home
    // WHEN  he presses Quick actions → Add expense, then Cancel
    // THEN  Expenses opens with the form on Groceries, as the address says;
    //       closed, the address is Expenses' own
    worker.use(loggedInAs('member'));
    await visit('/');

    await click('[data-test-quick-add-expense]');

    assert.strictEqual(currentURL(), '/expenses?add=groceries');
    assert.dom('[data-test-add-expense-dialog]').exists();
    assert.dom('[data-test-add-groceries]').exists();
    await click('[data-test-add-expense-dialog] [data-test-form-cancel]');
    assert.strictEqual(currentURL(), '/expenses');
    assert.dom('[data-test-add-expense-dialog]').doesNotExist();
  });

  test("Home's Add expense opens this month, whatever month Expenses was last on", async function (assert) {
    // GIVEN Maruf (a member) looked at November's expenses, then went Home
    // WHEN  he presses Quick actions → Add expense
    // THEN  Expenses opens on this month, with the form
    worker.use(loggedInAs('member'));
    await visit('/expenses?month=2026-11-01');
    await visit('/');

    await click('[data-test-quick-add-expense]');

    assert.strictEqual(currentURL(), '/expenses?add=groceries');
  });

  test('once an expense is saved, Expenses says so and shows them all', async function (assert) {
    // GIVEN Rabbi (owner) is on Expenses → Groceries, adding household things
    // WHEN  he saves ৳360 of LED bulbs with a receipt
    // THEN  the form closes, "LED bulbs ৳360 is saved." shows, and the tab
    //       is All, where the bulbs are
    worker.use(
      loggedInAs('owner'),
      ...uploadsApi(),
      payBillApi((fields) =>
        entry({
          id: fields.id,
          kind: 'bill',
          amount: '360.00',
          note: 'LED bulbs',
          bill_name: 'LED bulbs',
          status: 'confirmed',
        }),
      ),
    );
    await visit('/expenses?tab=groceries&add=household');
    await fillIn('[data-test-expense-note]', 'LED bulbs');
    await fillIn('[data-test-expense-amount]', '360');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    await click('[data-test-save-expense]');

    assert.dom('[data-test-add-expense-dialog]').doesNotExist();
    assert.dom('[data-test-saved]').hasText('LED bulbs ৳360 is saved.');
    assert.strictEqual(currentURL(), '/expenses');
  });

  test('once a bill is saved to our bills, Expenses says so and the form offers it', async function (assert) {
    // GIVEN Rabbi (owner) is adding "Water bill", not one of our bills
    // WHEN  he ticks Save it to our bills, says it isn't paid yet, and
    //       saves ৳900
    // THEN  To pay opens, saying it is on it and now in our bills; opened
    //       again, the form offers it
    const water = billCategory({ name: 'Water bill' });
    worker.use(
      loggedInAs('owner'),
      addBillApi((fields) => {
        worker.use(...billCategoriesApi([...startingBills, water]));
        return bill({ id: fields.id, name: 'Water bill', amount: '900.00' });
      }),
    );
    await visit('/expenses?add=bill');
    await select('[data-test-expense-bill]', 'another');
    await fillIn('[data-test-expense-bill-name]', 'Water bill');
    await click('[data-test-expense-save-bill]');
    await click('[data-test-expense-paid="no"]');
    await fillIn('[data-test-expense-amount]', '900');

    await click('[data-test-save-expense]');

    assert
      .dom('[data-test-saved]')
      .hasText('Water bill ৳900 is on To pay. Water bill is now in our bills.');
    assert.strictEqual(currentURL(), '/expenses?tab=to-pay');
    await click('[data-test-add-expense]');
    await click('[data-test-expense-for="bill"]');
    assert.dom('[data-test-expense-bill]').includesText('Water bill');
  });

  test('once Expenses is left, a bill confirmed on Home no longer has the bills to pay read', async function (assert) {
    // GIVEN Rabbi (owner) opened Expenses, then went Home, where Maruf's
    //       payment of the cook's bill waits for him
    // WHEN  he confirms it
    // THEN  the bills to pay aren't read: they are no longer on screen
    const log = requestLog();
    const paid = entry({ kind: 'bill', can_confirm: true });
    worker.use(
      log.handler,
      loggedInAs('owner'),
      waitingEntriesApi([paid]),
      decideEntryApi({ ...paid, status: 'confirmed' }),
    );
    await visit('/expenses');
    await visit('/');
    log.clear();

    await click(`[data-test-confirm-entry="${paid.id}"]`);

    assert.false((await log.sent()).includes('GET bills/to-pay'));
  });

  test('the members, bills and contacts are read only when the form opens', async function (assert) {
    // GIVEN Rabbi (owner) opens Expenses
    // WHEN  he presses + Add expense, closes it and opens it again
    // THEN  Expenses read only the entries and what is still to pay; the
    //       form reads the members, bills and contacts, once
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'));
    await visit('/expenses');
    assert.deepEqual((await log.sent()).sort(), [
      'GET bills/to-pay',
      'GET entries',
      'GET me',
    ]);
    log.clear();

    await click('[data-test-add-expense]');

    assert.deepEqual((await log.sent()).sort(), [
      'GET bill-categories',
      'GET contacts?status=current',
      'GET members',
    ]);
    log.clear();
    await click('[data-test-add-expense-dialog] [data-test-form-cancel]');
    await click('[data-test-add-expense]');
    assert.deepEqual(await log.sent(), []);
  });

  for (const [page, url, reads] of [
    ['Expenses', '/expenses', ['GET bills/to-pay', 'GET entries', 'GET me']],
    ['Give money', '/expenses/give', ['GET funds', 'GET me', 'GET members']],
    ['Hand over cash', '/expenses/handover', ['GET funds', 'GET me']],
    [
      'an entry',
      `/expenses/entries/${ENTRY_ID}`,
      [`GET entries/${ENTRY_ID}`, 'GET me'],
    ],
  ] as Array<[string, string, string[]]>) {
    test(`${page} opened directly asks only for what it shows`, async function (assert) {
      // GIVEN the owner, who holds the grocery fund, is logged in
      // WHEN  they open the page directly, as a reload does
      // THEN  only who they are and what the page shows are asked for
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('owner', { id: owner.id }),
        entriesApi(),
        entryApi(entry({ history: [historyRow()] })),
        ...membersApi([owner]),
        ...fundsApi([
          groceryFund({ holders: [holder(owner, '500.00', 'owner')] }),
          homeFund(),
        ]),
      );

      await visit(url);

      assert.strictEqual(currentURL(), url);
      assert.deepEqual([...(await log.sent())].sort(), reads);
    });
  }

  test('a role change found by a 403 on Groceries reads the entries again', async function (assert) {
    // GIVEN Hijam, a manager, has Groceries open, with Maruf's entry to
    //       confirm; the owner made Hijam a member meanwhile
    // WHEN  he presses Confirm, which is refused
    // THEN  the entries are read again: what he may do with them changed
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('manager'),
      entriesApi(entriesMonth({ entries: [entry({ can_confirm: true })] })),
      ...membersApi([owner]),
    );
    await visit('/expenses');
    worker.use(
      log.handler,
      loggedInAs('member'),
      publicMembersApi([owner]),
      entriesApi(entriesMonth({ entries: [entry()] })),
      http.post('*/api/v1/entries/:id/confirm', () =>
        HttpResponse.json(
          { success: false, message: 'Refused', errors: ['Refused'] },
          { status: 403 },
        ),
      ),
    );
    log.clear();

    await click(`[data-test-confirm-entry="${ENTRY_ID}"]`);

    assert.true((await log.sent()).includes('GET entries'));
    assert.dom(`[data-test-confirm-entry="${ENTRY_ID}"]`).doesNotExist();
  });
});
