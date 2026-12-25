import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, triggerEvent, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import {
  type FundInFields,
  entriesApi,
  entry,
  saveFundInApi,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { billCategoriesApi } from 'colivo-web/tests/helpers/bill-categories';
import { billsToPayApi } from 'colivo-web/tests/helpers/bills';
import { contactsApi } from 'colivo-web/tests/helpers/contacts';
import { owner } from 'colivo-web/tests/helpers/members';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  HIJAM,
  HOME_FUND_ID,
  MARUF,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
} from 'colivo-web/tests/helpers/funds';

module('Acceptance | I paid', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: a member reports rent on I paid and the holder confirms it on Home', async function (assert) {
    // GIVEN Rabbi (owner) and Hijam (manager) hold the home fund; Maruf (a
    //       member) is logged in
    // WHEN  on I paid he picks Rent, types ৳3,887.50, picks bKash and
    //       TrxID 8K2Q91, names Hijam as who got the money, adds a receipt
    //       and sends it; he logs out, Hijam logs in and confirms it from
    //       Home's Needs you
    // THEN  one payment is sent: into the home fund, for rent, by bKash,
    //       TrxID 8K2Q91, to Hijam, ৳3,887.50; Needs you lists "Maruf paid
    //       you ৳3,887.50 · Rent"; once confirmed it leaves Needs you
    const sent: FundInFields[] = [];
    const funds = [
      groceryFund(),
      homeFund({
        holders: [
          holder(owner, '0.00', 'owner'),
          holder(HIJAM, '0.00', 'manager'),
        ],
      }),
    ];
    const rent = (id: string) =>
      entry({
        id,
        kind: 'fund_in',
        amount: '3887.50',
        pocket_part: '3887.50',
        fund: 'home',
        holder: keeper(HIJAM),
        note: null,
        paid_for: 'rent',
        method: 'bkash',
        transaction_ref: '8K2Q91',
      });
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
      ...uploadsApi(),
      entriesApi(),
      ...fundsApi(funds),
      ...billCategoriesApi(),
      ...contactsApi(),
      billsToPayApi(),
      saveFundInApi(
        (fields) => ({ ...rent(fields.id), can_withdraw: true }),
        sent,
      ),
      http.post('*/api/v1/auth/log-out', () => {
        worker.use(notLoggedIn);
        return HttpResponse.json({ success: true, message: 'Logged out' });
      }),
    );

    await visit('/');
    await click('[data-test-nav-i-paid]');
    await click('[data-test-purpose="rent"]');
    await fillIn('[data-test-payment-amount]', '3887.50');
    await fillIn('[data-test-payment-method]', 'bkash');
    await fillIn('[data-test-payment-ref]', '8K2Q91');
    await click(`[data-test-who-got-it="${HIJAM.id}"]`);
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-payment]');

    assert.deepEqual(
      sent.map((fields) => [
        fields.fund_id,
        fields.paid_for,
        fields.method,
        fields.transaction_ref,
        fields.holder_id,
        fields.amount,
      ]),
      [[HOME_FUND_ID, 'rent', 'bkash', '8K2Q91', HIJAM.id, '3887.50']],
    );

    const waiting = { ...rent(sent[0]!.id), can_confirm: true };
    worker.use(
      waitingEntriesApi([waiting]),
      http.post('*/api/v1/entries/:id/confirm', () =>
        HttpResponse.json({
          success: true,
          message: 'Entry confirmed',
          data: {
            ...waiting,
            status: 'confirmed',
            can_confirm: false,
            funds,
            spendable_by: [],
          },
        }),
      ),
    );
    await click('[data-test-log-out]');
    // Hijam logs in on this computer.
    worker.use(loggedInAs('manager', { id: HIJAM.id, name: HIJAM.name }));
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${waiting.id}"]`)
      .includesText('Maruf paid you ৳3,887.50 · Rent');

    await click(`[data-test-confirm-entry="${waiting.id}"]`);
    assert.dom(`[data-test-waiting-entry="${waiting.id}"]`).doesNotExist();
  });

  test('I paid asks only for what it shows', async function (assert) {
    // GIVEN Maruf (a member)
    // WHEN  he opens I paid
    // THEN  the funds and this month's entries are read, and nothing else:
    //       what a bill or groceries need is read on Expenses
    const log = requestLog();
    worker.use(log.handler, loggedInAs('member'), ...fundsApi());

    await visit('/i-paid');

    assert.deepEqual((await log.sent()).sort(), [
      'GET entries',
      'GET funds',
      'GET me',
    ]);
  });
});
