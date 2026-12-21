import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, currentURL, fillIn, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  ENTRY_ID,
  HIJAM,
  decideEntryApi,
  entriesApi,
  entriesMonth,
  entry,
  entryApi,
  historyRow,
} from 'colivo-web/tests/helpers/entries';
import { fundsApi } from 'colivo-web/tests/helpers/funds';
import { owner, publicMembersApi } from 'colivo-web/tests/helpers/members';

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
    //       total; the address names November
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
      total: '620.00',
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
    assert.dom('[data-test-entries-total]').hasText('December total ৳0');

    await fillIn('[data-test-expenses-month]', '2026-11-01');

    assert.strictEqual(currentURL(), '/expenses?month=2026-11-01');
    assert.dom(`[data-test-entry="${HIJAMS_ID}"]`).exists();
    assert.dom('[data-test-entries-total]').hasText('November total ৳620');
  });

  test('the Groceries and Funds tabs keep the chosen month', async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  on Expenses he picks November 2026, opens the Funds tab,
    //       then Groceries again
    // THEN  the Funds tab shows November and read November's funds;
    //       Groceries still shows November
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
    await click('[data-test-expenses-tab="groceries"]');
    assert.strictEqual(currentURL(), '/expenses?month=2026-11-01');
  });

  test('Expenses reads the funds only once the Funds tab opens, and switching tabs reads nothing more', async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  he opens Expenses, then Funds, then switches to Groceries and
    //       back
    // THEN  opening Expenses reads the entries and the members; opening
    //       Funds reads the funds; switching tabs reads nothing
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member'),
      entriesApi(),
      publicMembersApi([owner]),
      ...fundsApi(),
    );

    await visit('/expenses');
    const opening = await log.sent();
    log.clear();
    await click('[data-test-expenses-tab="funds"]');
    const funds = await log.sent();
    log.clear();
    await click('[data-test-expenses-tab="groceries"]');
    await click('[data-test-expenses-tab="funds"]');

    assert.deepEqual(opening.sort(), ['GET entries', 'GET me', 'GET members']);
    assert.deepEqual(funds, ['GET funds']);
    assert.deepEqual(await log.sent(), []);
  });
});
