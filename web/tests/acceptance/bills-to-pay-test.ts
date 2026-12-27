import { module, test } from 'qunit';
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
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { contactsApi } from 'colivo-web/tests/helpers/contacts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  entriesApi,
  entriesMonth,
  entry,
} from 'colivo-web/tests/helpers/entries';
import {
  fundsApi,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import { membersApi, owner } from 'colivo-web/tests/helpers/members';

module('Acceptance | bills to pay', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: the owner adds the cook’s bill, not paid yet, and marks it paid', async function (assert) {
    // GIVEN Rabbi (owner) holds home fund cash; the home pays its cook,
    //       Rahima Begum; December has no bills
    // WHEN  on Expenses he adds Cook, not paid yet, ৳2,500 for December, and
    //       saves; there, on To pay, he presses Mark paid on Cook, chooses
    //       the home fund, adds the receipt and saves
    // THEN  To pay opens, saying Cook is on it, to Rahima Begum, ৳2,500;
    //       once paid, Cook is on All and no longer on To pay
    const added: BillFields[] = [];
    const paid: BillPaymentFields[] = [];
    worker.use(
      loggedInAs('owner'),
      ...uploadsApi(),
      entriesApi(),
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
          bill: {
            id: fields.bill_id!,
            name: 'Cook',
            month: '2026-12-01',
            due_on: null,
            note: null,
          },
          paid_to: { id: paidToRahima.id, name: paidToRahima.name },
          status: 'confirmed',
        });
        worker.use(
          entriesApi(entriesMonth({ entries: [payment] })),
          billsToPayApi(
            billsToPay({
              free_to_spend: '500.00',
              can_pay: true,
            }),
          ),
        );
        return payment;
      }, paid),
    );

    await visit('/expenses?add=bill');
    await select('[data-test-expense-bill]', COOK.id);
    await click('[data-test-expense-paid="no"] input');
    await fillIn('[data-test-expense-amount]', '2500');
    await click('[data-test-save-expense]');

    assert.deepEqual(
      added.map(({ bill_category_id, month, amount }) => ({
        bill_category_id,
        month,
        amount,
      })),
      [{ bill_category_id: COOK.id, month: '2026-12-01', amount: '2500' }],
    );
    assert.dom('[data-test-saved]').hasText('Cook ৳2,500 is on To pay.');

    assert.strictEqual(currentURL(), '/expenses?tab=to-pay');
    assert
      .dom('[data-test-to-pay-line="Cook"]')
      .includesText('To Rahima Begum · 01911-223344')
      .includesText('৳2,500');

    await click('[data-test-mark-paid="Cook"]');
    assert.strictEqual(
      currentURL(),
      `/expenses?add=bill&bill=${added[0]!.id}&tab=to-pay`,
    );
    assert.dom('[data-test-expense-amount]').hasValue('2500');
    await select('[data-test-expense-paid-from]', 'home_fund');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      paid.map(({ bill_id, amount, paid_from }) => ({
        bill_id,
        amount,
        paid_from,
      })),
      [{ bill_id: added[0]!.id, amount: '2500', paid_from: 'home_fund' }],
    );
    assert.strictEqual(currentURL(), '/expenses');
    assert.dom(`[data-test-entry="${paid[0]!.id}"]`).includesText('Cook');
    await click('[data-test-expenses-tab="to-pay"]');
    assert.dom('[data-test-to-pay-line]').doesNotExist();
  });

  test('Give money to a member opens Move money on that bill', async function (assert) {
    // GIVEN Rabbi (owner) holds home fund cash; December owes the cook
    // WHEN  on Expenses → To pay he presses Give money to a member on Cook
    // THEN  Move money opens on Give money, with the cook's bill chosen
    worker.use(
      loggedInAs('owner', { id: owner.id }),
      ...fundsApi([
        groceryFund(),
        homeFund({ holders: [holder(owner, '3000.00', 'owner')] }),
      ]),
      ...membersApi(),
      billsToPayApi(
        billsToPay({
          lines: [toPayLine()],
          total: '2500.00',
          free_to_spend: '3000.00',
          can_pay: true,
        }),
      ),
    );
    await visit('/expenses?tab=to-pay');

    await click('[data-test-give-to-member="Cook"]');

    assert.dom('[data-test-give-bill]').hasValue(toPayLine().bill_id!);
  });
});
