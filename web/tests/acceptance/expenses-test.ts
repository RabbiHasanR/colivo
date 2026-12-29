import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  currentURL,
  fillIn,
  findAll,
  select,
  triggerEvent,
  visit,
  waitFor,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  billCategory,
  startingBills,
} from 'colivo-web/tests/helpers/bill-categories';
import { choicesApi } from 'colivo-web/tests/helpers/choices';
import {
  addBillApi,
  bill,
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import {
  ENTRY_ID,
  HIJAM,
  MARUF,
  decideEntryApi,
  entriesApi,
  entriesMonth,
  entry,
  entryApi,
  historyRow,
  monthSummary,
  spent,
  summaryApi,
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
import { DEFAULT_TIME_ZONE, thisMonth } from 'colivo-web/utils/months';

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
    });
    const isNovember = (request: Request) =>
      new URL(request.url).searchParams.get('month') === '2026-11-01';
    worker.use(
      loggedInAs('member'),
      http.get('*/api/v1/entries/summary', ({ request }) =>
        HttpResponse.json({
          success: true,
          message: 'Entries',
          data: isNovember(request)
            ? monthSummary({ month: '2026-11-01', spent: spent('620.00') })
            : monthSummary(),
        }),
      ),
      http.get('*/api/v1/entries', ({ request }) => {
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: isNovember(request) ? november : entriesMonth(),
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

  test('the first three cards follow the filters', async function (assert) {
    // GIVEN the server says December spent ৳1,070 on groceries and ৳360 on
    //       bills, ৳450 and ৳360 of it Maruf's; ৳2,500 is to pay
    // WHEN  Rabbi (owner) chooses Maruf, opens Groceries, then chooses
    //       Everyone again
    // THEN  with Maruf the cards read what he paid, on either tab, and Still
    //       to pay doesn't change; then the month's own totals are back
    worker.use(
      loggedInAs('owner'),
      http.get('*/api/v1/entries/summary', ({ request }) => {
        const his = new URL(request.url).searchParams.has('member_id');
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: monthSummary({
            spent: spent(his ? '450.00' : '1070.00', '360.00'),
            to_pay: { total: '2500.00', count: 1 },
            payers: [MARUF],
          }),
        });
      }),
    );
    const cards = () =>
      findAll('[data-test-spent] [data-test-stat-value]').map((each) =>
        each.textContent?.trim(),
      );
    await visit('/expenses');

    await select('[data-test-filter-member]', MARUF.id);
    assert.deepEqual(cards(), ['৳810', '৳450', '৳360', '৳2,500']);
    await click('[data-test-expenses-tab="groceries"]');
    assert.deepEqual(cards(), ['৳810', '৳450', '৳360', '৳2,500']);
    await select('[data-test-filter-member]', '');

    assert.deepEqual(cards(), ['৳1,430', '৳1,070', '৳360', '৳2,500']);
  });

  test('acceptance: a long month comes in pages, and its cards from the server', async function (assert) {
    // GIVEN December has more expenses than one page: Hijam's groceries
    //       are on the first, Maruf's on the second; the server says ৳620
    //       and ৳450 were spent, ৳1,070 in all
    // WHEN  Rabbi (owner) opens Expenses, whose end is on screen, chooses
    //       Maruf in Who paid, then opens Groceries
    // THEN  opening asks for the rows and the cards, once each, then for the
    //       rows after the cursor; Maruf for his rows and his cards;
    //       Groceries only for its rows
    const log = requestLog();
    const his = entry({ status: 'confirmed' });
    const hijams = entry({ id: HIJAMS_ID, member: HIJAM, amount: '620.00' });
    worker.use(
      log.handler,
      loggedInAs('owner'),
      http.get('*/api/v1/entries', ({ request }) => {
        const asked = new URL(request.url).searchParams;
        const first = !asked.get('cursor') && !asked.get('member_id');
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: entriesMonth({
            entries: [first ? hijams : his],
            next_cursor: first ? 'after=' : null,
          }),
        });
      }),
      http.get('*/api/v1/entries/summary', ({ request }) => {
        const { searchParams } = new URL(request.url);
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: monthSummary({
            spent: spent(searchParams.get('member_id') ? '450.00' : '1070.00'),
            payers: [HIJAM, MARUF],
          }),
        });
      }),
    );

    await visit('/expenses');
    await waitFor(`[data-test-entry="${his.id}"]`);
    assert.deepEqual((await log.sent()).sort(), [
      'GET entries',
      'GET entries/summary',
      'GET entries?cursor=after%3D',
      'GET me',
    ]);
    assert.dom('[data-test-spent="total"]').includesText('৳1,070');
    assert.dom('[data-test-entry]').exists({ count: 2 });
    assert.dom('[data-test-show-more]').doesNotExist();
    log.clear();

    await select('[data-test-filter-member]', MARUF.id);
    assert.deepEqual((await log.sent()).sort(), [
      `GET entries/summary?member_id=${MARUF.id}`,
      `GET entries?member_id=${MARUF.id}`,
    ]);
    assert.dom('[data-test-spent="total"]').includesText('৳450');
    assert.dom('[data-test-entry]').exists({ count: 1 });
    log.clear();

    await click('[data-test-expenses-tab="groceries"]');
    assert.deepEqual(await log.sent(), [
      `GET entries?kind=grocery&member_id=${MARUF.id}`,
    ]);
  });

  test("a filter's error goes once another tab's rows are on screen", async function (assert) {
    // GIVEN Rabbi (owner) chose Maruf on All, whose rows couldn't be read:
    //       Expenses says so
    // WHEN  he opens Groceries, which can be read
    // THEN  the error is gone
    worker.use(
      loggedInAs('owner'),
      summaryApi({ payers: [MARUF] }),
      http.get('*/api/v1/entries', ({ request }) =>
        new URL(request.url).searchParams.has('member_id')
          ? HttpResponse.json(
              { success: false, message: 'Failed', errors: ['Failed'] },
              { status: 500 },
            )
          : undefined,
      ),
    );
    await visit('/expenses');
    await select('[data-test-filter-member]', MARUF.id);
    assert.dom('[data-test-couldnt-read]').exists();

    await click('[data-test-expenses-tab="groceries"]');

    assert.dom('[data-test-couldnt-read]').doesNotExist();
  });

  test('the bills to pay are read only when To pay opens', async function (assert) {
    // GIVEN December still has 2 bills to pay, ৳21,000 in all, one of them
    //       the cook's
    // WHEN  Rabbi (owner) opens Expenses, then Groceries, then To pay, then
    //       All and To pay again
    // THEN  Expenses reads the entries and the cards, which say what is
    //       still to pay; Groceries reads its rows; To pay reads the bills
    //       and no entries, and nothing within a minute of that
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      summaryApi({ to_pay: { total: '21000.00', count: 2 } }),
      billsToPayApi(
        billsToPay({
          lines: [toPayLine(), toPayLine({ name: 'Gas', amount: '18500.00' })],
          total: '21000.00',
        }),
      ),
    );

    await visit('/expenses');
    assert.deepEqual((await log.sent()).sort(), [
      'GET entries',
      'GET entries/summary',
      'GET me',
    ]);
    assert.dom('[data-test-spent="to-pay"]').includesText('৳21,000');
    assert.dom('[data-test-expenses-tab="to-pay"]').hasText('To pay · 2');
    log.clear();
    await click('[data-test-expenses-tab="groceries"]');
    assert.deepEqual(await log.sent(), ['GET entries?kind=grocery']);
    log.clear();

    await click('[data-test-expenses-tab="to-pay"]');
    assert.deepEqual(await log.sent(), ['GET bills/to-pay']);
    assert.dom('[data-test-to-pay-line="Cook"]').includesText('৳2,500');
    log.clear();
    await click('[data-test-expenses-tab="all"]');
    await click('[data-test-expenses-tab="to-pay"]');
    assert.deepEqual(await log.sent(), []);
    assert.dom('[data-test-to-pay-line="Cook"]').includesText('৳2,500');
  });

  test('To pay opened directly reads its bills and the cards, once each, and no entries', async function (assert) {
    // GIVEN December still has the cook's bill to pay
    // WHEN  Rabbi (owner) opens To pay by its address, as a reload does
    // THEN  who he is, the cards and the bills to pay are asked for, once
    //       each, not the entries, and the cook's bill shows
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      billsToPayApi(billsToPay({ lines: [toPayLine()], total: '2500.00' })),
    );

    await visit('/expenses?tab=to-pay');

    assert.deepEqual((await log.sent()).sort(), [
      'GET bills/to-pay',
      'GET entries/summary',
      'GET me',
    ]);
    assert.dom('[data-test-to-pay-line="Cook"]').includesText('৳2,500');
  });

  test("with To pay open, picking another month reads that month's bills", async function (assert) {
    // GIVEN To pay is open on December, which has the cook's bill
    // WHEN  Rabbi (owner) picks November, which has the gas bill
    // THEN  November's bills are read, and To pay lists only the gas bill
    const log = requestLog();
    const gas = toPayLine({ name: 'Gas', month: '2026-11-01' });
    worker.use(
      log.handler,
      loggedInAs('owner'),
      http.get('*/api/v1/bills/to-pay', ({ request }) => {
        const asked = new URL(request.url).searchParams.get('month');
        return HttpResponse.json({
          success: true,
          message: 'Bills to pay',
          data: asked
            ? billsToPay({ month: asked, lines: [gas] })
            : billsToPay({ lines: [toPayLine()] }),
        });
      }),
    );
    await visit('/expenses?tab=to-pay');
    assert.dom('[data-test-to-pay-line="Cook"]').exists();
    log.clear();

    await fillIn('[data-test-expenses-month]', '2026-11-01');

    assert.deepEqual((await log.sent()).sort(), [
      'GET bills/to-pay?month=2026-11-01',
      'GET entries/summary?month=2026-11-01',
    ]);
    assert.dom('[data-test-to-pay-line="Gas"]').exists();
    assert.dom('[data-test-to-pay-line="Cook"]').doesNotExist();
  });

  test('the tab and month are in the address, and changing tab reads only its rows', async function (assert) {
    // GIVEN Maruf (a member) opens Expenses at November's Groceries, by its
    //       address; November has his groceries and Hijam's internet bill
    // WHEN  he opens Bills and household, then All
    // THEN  each tab is in the address with the month, and only its rows
    //       are read, not the cards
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
    assert.deepEqual(await log.sent(), [
      'GET entries?month=2026-11-01&kind=bill',
      'GET entries?month=2026-11-01',
    ]);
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

  test('once an expense is saved Expenses says so on the same tab, with a link to All, and reads nothing', async function (assert) {
    // GIVEN Rabbi (owner) is on Expenses → Groceries, adding household things
    // WHEN  he saves ৳360 of LED bulbs with a receipt
    // THEN  the form closes, still on Groceries; the save is the only
    //       request; "LED bulbs ৳360 is saved." links to All, which has no
    //       such link
    const log = requestLog();
    worker.use(
      log.handler,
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

    log.clear();

    await click('[data-test-save-expense]');

    assert.dom('[data-test-add-expense-dialog]').doesNotExist();
    assert.strictEqual(currentURL(), '/expenses?tab=groceries');
    assert.deepEqual(await log.sent(), ['POST entries/bills']);
    assert
      .dom('[data-test-saved]')
      .hasText('LED bulbs ৳360 is saved. See it in All');
    await click('[data-test-see-in-all]');
    assert.strictEqual(currentURL(), '/expenses');
    assert.dom('[data-test-saved]').hasText('LED bulbs ৳360 is saved.');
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
        worker.use(choicesApi([...startingBills, water]));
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

  test('a bill added changes what is still to pay, with one read of the bills to pay', async function (assert) {
    // GIVEN December has 1 bill to pay, of ৳18,500; Rabbi (owner) opened
    //       Expenses, never To pay, and fills in the cook's ৳2,500, not
    //       paid yet
    // WHEN  he saves it
    // THEN  To pay opens; the card reads ৳21,000 and the tab To pay · 2; the
    //       bills to pay are read once, and the entries not again
    const log = requestLog();
    const gas = toPayLine({ name: 'Gas', amount: '18500.00' });
    worker.use(
      log.handler,
      loggedInAs('owner'),
      summaryApi({ to_pay: { total: '18500.00', count: 1 } }),
      billsToPayApi(billsToPay({ lines: [gas], total: '18500.00' })),
      addBillApi((fields) => {
        worker.use(
          log.handler,
          billsToPayApi(
            billsToPay({ lines: [toPayLine(), gas], total: '21000.00' }),
          ),
        );
        return bill({ id: fields.id });
      }),
    );
    await visit('/expenses');
    await click('[data-test-add-expense]');
    await click('[data-test-expense-for="bill"]');
    await select('[data-test-expense-bill]', 'another');
    await fillIn('[data-test-expense-bill-name]', 'Cook');
    await click('[data-test-expense-paid="no"]');
    await fillIn('[data-test-expense-amount]', '2500');
    assert.dom('[data-test-expenses-tab="to-pay"]').hasText('To pay · 1');
    log.clear();

    await click('[data-test-save-expense]');

    assert.deepEqual(await log.sent(), ['POST bills', 'GET bills/to-pay']);
    assert.strictEqual(currentURL(), '/expenses?tab=to-pay');
    assert.dom('[data-test-spent="to-pay"]').includesText('৳21,000');
    assert.dom('[data-test-expenses-tab="to-pay"]').hasText('To pay · 2');
    assert.dom('[data-test-to-pay-line="Cook"]').includesText('৳2,500');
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

  test('Add expense asks for the choices and who can pay, and only A bill for more', async function (assert) {
    // GIVEN Rabbi (owner) opens Expenses
    // WHEN  he presses + Add expense, then chooses Household things, A bill
    //       and Something else
    // THEN  Expenses asks only for the entries and the cards; the form for
    //       the choices and who can pay; A bill for the bills to pay;
    //       Household things and Something else for nothing
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'));
    await visit('/expenses');
    assert.deepEqual((await log.sent()).sort(), [
      'GET entries',
      'GET entries/summary',
      'GET me',
    ]);
    log.clear();

    await click('[data-test-add-expense]');
    assert.deepEqual((await log.sent()).sort(), [
      'GET entries/choices',
      'GET entries/spendable',
    ]);
    log.clear();
    await click('[data-test-expense-for="household"]');
    assert.deepEqual(await log.sent(), []);
    log.clear();
    await click('[data-test-expense-for="bill"]');
    assert.deepEqual(await log.sent(), ['GET bills/to-pay']);
    log.clear();
    await click('[data-test-expense-for="other"]');
    assert.deepEqual(await log.sent(), []);
  });

  test('Add expense opened again on the same choice asks for nothing', async function (assert) {
    // GIVEN Rabbi (owner) opened + Add expense on A bill, and closed it
    // WHEN  he opens it on A bill again, within a minute
    // THEN  nothing is asked for, and Which bill? lists our bills
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'));
    await visit('/expenses');
    await click('[data-test-add-expense]');
    await click('[data-test-expense-for="bill"]');
    await click('[data-test-add-expense-dialog] [data-test-form-cancel]');
    log.clear();

    await click('[data-test-add-expense]');
    await click('[data-test-expense-for="bill"]');

    assert.deepEqual(await log.sent(), []);
    assert.dom('[data-test-expense-bill]').includesText('Landlord rent');
  });

  test("A bill doesn't ask for the bills to pay that To pay just read, also with this month in the address", async function (assert) {
    // GIVEN Rabbi (owner) has To pay open on this month, named in the
    //       address; it has the cook's bill
    // WHEN  he opens + Add expense on A bill
    // THEN  A bill asks for nothing, and Which bill? lists the cook's bill
    const month = thisMonth(new Date(), DEFAULT_TIME_ZONE);
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      billsToPayApi(billsToPay({ month, lines: [toPayLine({ month })] })),
    );
    await visit(`/expenses?month=${month}&tab=to-pay`);
    await click('[data-test-add-expense]');
    log.clear();

    await click('[data-test-expense-for="bill"]');

    assert.deepEqual(await log.sent(), []);
    assert.dom('[data-test-expense-bill]').includesText('Cook · ৳2,500 to pay');
  });

  test.todo(
    "acceptance: Expenses asks once for the form's choices and once for a filter, and a save reads no list",
    async function (assert) {
      // GIVEN Rabbi (owner) is on Expenses → Groceries; in December Maruf spent
      //       ৳450
      // WHEN  he opens + Add expense, chooses Household things and saves ৳360
      //       of LED bulbs with a receipt; follows See it in All; then chooses
      //       Maruf in Who paid
      // THEN  the form asks for the choices and who can pay, and Household
      //       things for nothing; the save is one request, still on Groceries;
      //       All lists the bulbs; Maruf is one request, and the cards say ৳450
      const log = requestLog();
      const bulbs = entry({
        kind: 'bill',
        amount: '360.00',
        member: HIJAM,
        note: 'LED bulbs',
        bill_name: 'LED bulbs',
        status: 'confirmed',
      });
      worker.use(
        log.handler,
        loggedInAs('owner'),
        ...uploadsApi(),
        summaryApi({ payers: [MARUF] }),
        http.get('*/api/v1/entries', ({ request }) => {
          const { searchParams } = new URL(request.url);
          return HttpResponse.json({
            success: true,
            message: 'Entries',
            data: searchParams.has('member_id')
              ? entriesMonth({ spent: spent('450.00') })
              : entriesMonth({
                  entries: searchParams.has('kind') ? [] : [bulbs],
                }),
          });
        }),
        payBillApi(({ id }) => {
          bulbs.id = id;
          return { ...bulbs, spent: spent('450.00', '360.00') };
        }),
      );
      await visit('/expenses?tab=groceries');
      log.clear();

      await click('[data-test-add-expense]');
      assert.deepEqual((await log.sent()).sort(), [
        'GET entries/choices',
        'GET entries/spendable',
      ]);
      log.clear();
      await click('[data-test-expense-for="household"]');
      assert.deepEqual(await log.sent(), []);
      await fillIn('[data-test-expense-note]', 'LED bulbs');
      await fillIn('[data-test-expense-amount]', '360');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      log.clear();

      await click('[data-test-save-expense]');
      assert.deepEqual(await log.sent(), ['POST entries/bills']);
      assert.strictEqual(currentURL(), '/expenses?tab=groceries');
      await click('[data-test-see-in-all]');
      assert.strictEqual(currentURL(), '/expenses');
      assert.dom(`[data-test-entry="${bulbs.id}"]`).includesText('LED bulbs');
      log.clear();

      await select('[data-test-filter-member]', MARUF.id);
      assert.deepEqual(await log.sent(), [`GET entries?member_id=${MARUF.id}`]);
      assert.dom('[data-test-spent="total"]').includesText('৳450');
    },
  );

  for (const [page, url, reads] of [
    ['Expenses', '/expenses', ['GET entries', 'GET entries/summary', 'GET me']],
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
