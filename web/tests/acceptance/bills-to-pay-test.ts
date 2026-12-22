import { module, test } from 'qunit';
import {
  click,
  fillIn,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  billCategoriesApi,
  billCategory,
  paidToRahima,
  startingBills,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  COOK,
  type BillFields,
  type BillPaymentFields,
  addBillApi,
  bill,
  billsApi,
  billsMonth,
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { contactsApi } from 'colivo-web/tests/helpers/contacts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { entriesApi, entry } from 'colivo-web/tests/helpers/entries';
import { fundsApi } from 'colivo-web/tests/helpers/funds';
import { membersApi } from 'colivo-web/tests/helpers/members';

module('Acceptance | bills to pay', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: the owner adds the cook’s bill on Expenses → Bills and marks it paid on Bills to pay',
    async function (assert) {
      // GIVEN Rabbi (owner) holds home fund cash; the home pays its cook,
      //       Rahima Begum; December has no bills
      // WHEN  on Expenses → Bills he adds Cook, not paid yet, ৳2,500 for
      //       December, and saves; then on Bills to pay he presses Mark paid
      //       on Cook, adds the receipt and saves
      // THEN  Expenses → Bills lists Cook, Not paid; Bills to pay lists Cook
      //       to Rahima Begum, ৳2,500; once paid, Cook leaves Whom we owe and
      //       Already paid lists it, paid by Rabbi
      const added: BillFields[] = [];
      const paid: BillPaymentFields[] = [];
      worker.use(
        loggedInAs('owner'),
        ...uploadsApi(),
        entriesApi(),
        billsApi(),
        ...billCategoriesApi(
          [billCategory({ paid_to: paidToRahima }), ...startingBills],
          [paidToRahima],
        ),
        ...contactsApi([]),
        ...fundsApi(),
        ...membersApi(),
        addBillApi((fields) => {
          const owed = bill({ id: fields.id, due_on: null, note: null });
          worker.use(
            billsApi(billsMonth({ bills: [owed], total: '2500.00' })),
            billsToPayApi(
              billsToPay({
                lines: [
                  toPayLine({ bill_id: owed.id, due_on: null, note: null }),
                ],
                total: '2500.00',
                free_to_spend: '3000.00',
                can_pay: true,
              }),
            ),
          );
          return owed;
        }, added),
        payBillApi((fields) => {
          const payment = entry({
            id: fields.id,
            kind: 'bill',
            amount: '2500.00',
            member: { id: 'rabbi', name: 'Rabbi Hasan' },
            bill_category: COOK,
            bill: { id: fields.bill_id!, month: '2026-12-01', note: null },
            paid_to: { id: paidToRahima.id, name: paidToRahima.name },
            status: 'confirmed',
          });
          worker.use(
            billsToPayApi(
              billsToPay({
                free_to_spend: '500.00',
                already_paid: [payment],
                can_pay: true,
              }),
            ),
          );
          return payment;
        }, paid),
      );

      await visit('/expenses/bills');
      await select('[data-test-bill-category]', COOK.id);
      await fillIn('[data-test-bill-amount]', '2500');
      await click('[data-test-save-bill]');

      assert.deepEqual(
        added.map(({ bill_category_id, month, amount }) => ({
          bill_category_id,
          month,
          amount,
        })),
        [{ bill_category_id: COOK.id, month: '2026-12-01', amount: '2500' }],
      );
      assert
        .dom(`[data-test-bill="${added[0]!.id}"] [data-test-bill-status]`)
        .hasText('Not paid');

      await visit('/bills-to-pay');
      assert
        .dom('[data-test-to-pay-line="Cook"]')
        .includesText('To Rahima Begum · 01911-223344')
        .includesText('৳2,500');

      await click('[data-test-mark-paid="Cook"]');
      assert.dom('[data-test-mark-paid-amount]').hasValue('2500');
      await triggerEvent(
        '[data-test-mark-paid-dialog] [data-test-receipt] input',
        'change',
        {
          files: [pngFile('receipt.png')],
        },
      );
      await click('[data-test-save-mark-paid]');

      assert.deepEqual(
        paid.map(({ bill_id, amount, paid_from }) => ({
          bill_id,
          amount,
          paid_from,
        })),
        [{ bill_id: added[0]!.id, amount: '2500', paid_from: 'home_fund' }],
      );
      assert.dom('[data-test-to-pay-line]').doesNotExist();
      assert
        .dom(`[data-test-already-paid="${paid[0]!.id}"]`)
        .includesText('Cook')
        .includesText('Rabbi');
    },
  );
});
