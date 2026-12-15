import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, currentURL, fillIn, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { HIJAM, entriesMonth, entry } from 'colivo-web/tests/helpers/entries';
import { fundsApi } from 'colivo-web/tests/helpers/funds';

const HIJAMS_ID = '01a1fd00-0000-7000-8000-0000000e0002';

module('Acceptance | expenses', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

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

  test('the Groceries and Grocery fund tabs keep the chosen month', async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  on Expenses he picks November 2026, opens the Grocery fund tab,
    //       then Groceries again
    // THEN  the Grocery fund tab shows November and read November's funds;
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
});
