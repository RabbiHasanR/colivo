import { module, test } from 'qunit';
import { click, fillIn, triggerEvent, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  billCategoriesApi,
  billCategory,
  paidToRahima,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  COOK,
  COOK_BILL_ID,
  type BillPaymentFields,
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { contactsApi } from 'colivo-web/tests/helpers/contacts';
import {
  entriesApi,
  entriesMonth,
  entry,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  MARUF,
  fundsApi,
  groceryFund,
  homeFund,
  shopper,
} from 'colivo-web/tests/helpers/funds';

/** The cook's December salary, as money given names it. */
const COOK_BILL = {
  id: COOK_BILL_ID,
  name: 'Cook',
  month: '2026-12-01',
  due_on: '2026-12-31',
  note: 'December salary',
};

module('Acceptance | pay a bill', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: a member given money for the cook pays it on I paid a bill',
    async function (assert) {
      // GIVEN Rabbi gave Maruf (member) ৳1,500 of the home fund for the
      //       cook's ৳2,500 December salary, which Maruf confirmed
      // WHEN  on Home he presses Pay › on that money, keeps the cook's bill,
      //       picks Given money + my pocket, types ৳1,600, adds a receipt and
      //       sends it
      // THEN  Home's Money given to you read "Cook · ৳1,500"; one bill paid
      //       is sent toward the cook's bill, ৳1,600 from the money given and
      //       his pocket; I paid's My recent lists it, Waiting
      const sent: BillPaymentFields[] = [];
      const funds = [
        groceryFund(),
        homeFund({
          with_shoppers: [shopper(MARUF, '1500.00', { bill: COOK_BILL })],
        }),
      ];
      worker.use(
        loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
        ...uploadsApi(),
        ...fundsApi(funds),
        billsToPayApi(billsToPay({ lines: [toPayLine()], total: '2500.00' })),
        ...billCategoriesApi([billCategory({ paid_to: paidToRahima })]),
        ...contactsApi([]),
        payBillApi((fields) => {
          const paid = entry({
            id: fields.id,
            kind: 'bill',
            amount: '1600.00',
            pocket_part: '100.00',
            shared_part: '1500.00',
            shared_from: 'given',
            fund: 'home',
            member: { id: MARUF.id, name: MARUF.name },
            bill_category: COOK,
            bill: COOK_BILL,
            note: null,
            status: 'waiting',
          });
          worker.use(entriesApi(entriesMonth({ entries: [paid] })));
          return paid;
        }, sent),
      );

      await visit('/');
      assert.dom('[data-test-given-for-bill]').hasText('Cook · ৳1,500');

      await click('[data-test-pay-given]');
      assert.dom('[data-test-pay-bill-choice]').hasValue(COOK_BILL_ID);
      await click('[data-test-pay-bill-from="given_pocket"]');
      await fillIn('[data-test-pay-bill-amount]', '1600');
      await triggerEvent('[data-test-pay-bill-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-pay-bill]');

      assert.deepEqual(
        sent.map(({ bill_id, amount, paid_from, with_pocket }) => ({
          bill_id,
          amount,
          paid_from,
          with_pocket,
        })),
        [
          {
            bill_id: COOK_BILL_ID,
            amount: '1600',
            paid_from: 'given',
            with_pocket: true,
          },
        ],
      );
      assert
        .dom(`[data-test-recent-entry="${sent[0]!.id}"]`)
        .includesText('Waiting');
    },
  );
});
