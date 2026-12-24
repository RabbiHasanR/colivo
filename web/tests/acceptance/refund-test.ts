import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  fillIn,
  findAll,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import {
  type RefundFields,
  ME_ID,
  REFUND_ID,
  decideEntryApi,
  entriesApi,
  entriesMonth,
  refundEntry,
  saveRefundApi,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HIJAM,
  MARUF,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import { membersApi, owner } from 'colivo-web/tests/helpers/members';

module('Acceptance | refund', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: the owner refunds a member who confirms it on Home',
    async function (assert) {
      // GIVEN Rabbi (owner) holds ৳5,000 of the home fund
      // WHEN  on Record a payment he chooses Refund, Hijam and ৳2,000, adds
      //       a receipt and saves; he logs out, Hijam (a manager) logs in
      //       and confirms it from Home's Needs you
      // THEN  one refund is sent; Recent payments shows it as "Refund
      //       Waiting for Hijam", −৳2,000, and he has ৳3,000 left to
      //       refund; Needs you reads "Did you get ৳2,000 back? · Refund
      //       from Rabbi", and it leaves the list
      const rabbi = holder({ id: ME_ID, name: owner.name }, '5000.00', 'owner');
      const sent: RefundFields[] = [];
      worker.use(
        loggedInAs('owner'),
        ...membersApi([owner, HIJAM, MARUF]),
        entriesApi(entriesMonth()),
        ...fundsApi([groceryFund(), homeFund({ holders: [rabbi] })]),
        ...uploadsApi(),
        saveRefundApi(
          (fields) => ({
            ...refundEntry({ occurred_on: fields.occurred_on }),
            can_withdraw: true,
            funds: [
              homeFund({
                holders: [
                  { ...rabbi, locked: '2000.00', can_spend: '3000.00' },
                ],
              }),
            ],
            spendable_by: [],
          }),
          sent,
        ),
        http.post('*/api/v1/auth/log-out', () => {
          worker.use(notLoggedIn);
          return HttpResponse.json({ success: true, message: 'Logged out' });
        }),
      );

      await visit('/expenses/payments/new');
      await click('[data-test-category="refund"]');
      await fillIn('[data-test-payment-member]', HIJAM.id);
      await fillIn('[data-test-payment-date]', '2026-12-12');
      await fillIn('[data-test-payment-amount]', '2000');
      await triggerEvent('[data-test-payment-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-payment]');

      assert.strictEqual(sent.length, 1);
      const [row] = findAll('[data-test-recent-payment]');
      assert.dom(row).includesText('Refund');
      assert.dom(row).includesText('Waiting for Hijam');
      assert.dom(row).includesText('−৳2,000');
      assert
        .dom('[data-test-refund-from]')
        .hasText('Home fund cash you hold (৳3,000)');

      worker.use(
        waitingEntriesApi([refundEntry({ can_confirm: true })]),
        decideEntryApi(refundEntry({ status: 'confirmed', waiting_for: null })),
      );
      await click('[data-test-log-out]');
      // Hijam logs in on this computer.
      worker.use(loggedInAs('manager', { id: HIJAM.id, name: HIJAM.name }));
      await visit('/');
      assert
        .dom(`[data-test-waiting-entry="${REFUND_ID}"]`)
        .includesText('Did you get ৳2,000 back? · Refund from Rabbi');
      await click(`[data-test-confirm-entry="${REFUND_ID}"]`);

      assert
        .dom(`[data-test-waiting-entry="${REFUND_ID}"]`)
        .doesNotExist('confirmed');
    },
  );
});
