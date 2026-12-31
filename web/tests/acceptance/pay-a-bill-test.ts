import { module, test } from 'qunit';
import {
  click,
  currentURL,
  fillIn,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  billCategory,
  paidToRahima,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  COOK,
  COOK_BILL_ID,
  COOK_BILL_REF,
  type BillPaymentFields,
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { choicesApi } from 'colivo-web/tests/helpers/choices';
import {
  cashOf,
  entriesApi,
  entriesMonth,
  entry,
  spendableApi,
  spends,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HOME_FUND_ID,
  MARUF,
  fundsApi,
  groceryFund,
  homeFund,
  shopper,
  HOME_FUND,
} from 'colivo-web/tests/helpers/funds';

module('Acceptance | pay a bill', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: a member given money for the cook pays it in Add expense', async function (assert) {
    // GIVEN Rabbi gave Maruf (member) ৳1,500 of the home fund for the
    //       cook's ৳2,500 December salary, which Maruf confirmed
    // WHEN  on Home he presses Pay › on that money, keeps the cook's bill
    //       and the money given, types ৳1,600, adds a receipt and sends it
    // THEN  Home's Money given to you read "Cook · ৳1,500"; one bill paid
    //       is sent toward the cook's bill, ৳1,600 from the money given and
    //       his pocket; Expenses lists it, Waiting
    const sent: BillPaymentFields[] = [];
    const funds = [
      groceryFund(),
      homeFund({
        with_shoppers: [shopper(MARUF, '1500.00', { bill: COOK_BILL_REF })],
      }),
    ];
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
      ...uploadsApi(),
      ...fundsApi(funds),
      spendableApi([spends(MARUF, cashOf(HOME_FUND, { given: '1500.00' }))]),
      billsToPayApi(billsToPay({ lines: [toPayLine()], total: '2500.00' })),
      choicesApi([billCategory({ paid_to: paidToRahima })]),
      payBillApi((fields) => {
        const paid = entry({
          id: fields.id,
          kind: 'bill',
          amount: '1600.00',
          pocket_part: '100.00',
          shared_part: '1500.00',
          shared_from: 'given',
          fund: HOME_FUND,
          member: { id: MARUF.id, name: MARUF.name },
          bill_category: COOK,
          bill: COOK_BILL_REF,
          note: null,
          status: 'waiting',
        });
        worker.use(entriesApi(entriesMonth({ entries: [paid] })));
        return paid;
      }, sent),
    );

    await visit('/');
    assert.dom('[data-test-given-for]').hasText('Cook · ৳1,500');

    await click('[data-test-pay-given]');
    assert.dom('[data-test-expense-bill]').hasValue(COOK_BILL_ID);
    assert
      .dom('[data-test-expense-paid-from]')
      .hasValue(`${HOME_FUND_ID}-given`);
    await fillIn('[data-test-expense-amount]', '1600');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ bill_id, amount, paid_from, fund_id, with_pocket }) => ({
        bill_id,
        amount,
        paid_from,
        fund_id,
        with_pocket,
      })),
      [
        {
          bill_id: COOK_BILL_ID,
          amount: '1600',
          paid_from: 'given',
          fund_id: HOME_FUND_ID,
          with_pocket: true,
        },
      ],
    );
    assert.strictEqual(currentURL(), '/expenses');
    assert.dom(`[data-test-entry="${sent[0]!.id}"]`).includesText('Waiting');
  });
});
