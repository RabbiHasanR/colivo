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
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  billCategory,
  household,
  paidToRahima,
  startingBills,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  COOK,
  COOK_BILL_REF,
  type BillFields,
  type BillPaymentFields,
  addBillApi,
  bill,
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { choicesApi } from 'colivo-web/tests/helpers/choices';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  entriesApi,
  entriesMonth,
  entry,
  saveGroceriesApi,
  spent,
  summaryApi,
} from 'colivo-web/tests/helpers/entries';
import {
  HOME_FUND_ID,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import { membersApi, owner } from 'colivo-web/tests/helpers/members';
import { requestLog } from 'colivo-web/tests/helpers/requests';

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
    //       once paid, To pay stays, without Cook, who is on All
    const added: BillFields[] = [];
    const paid: BillPaymentFields[] = [];
    worker.use(
      loggedInAs('owner'),
      ...uploadsApi(),
      entriesApi(),
      choicesApi([billCategory({ paid_to: paidToRahima }), ...startingBills]),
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
    await select('[data-test-expense-paid-from]', HOME_FUND_ID);
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      paid.map(({ bill_id, amount, paid_from, fund_id }) => ({
        bill_id,
        amount,
        paid_from,
        fund_id,
      })),
      [
        {
          bill_id: added[0]!.id,
          amount: '2500',
          paid_from: 'held',
          fund_id: HOME_FUND_ID,
        },
      ],
    );
    assert.strictEqual(currentURL(), '/expenses?tab=to-pay');
    assert.dom('[data-test-to-pay-line]').doesNotExist();
    await click('[data-test-expenses-tab="all"]');
    assert.dom(`[data-test-entry="${paid[0]!.id}"]`).includesText('Cook');
  });

  test('an Estimated line marked paid sends its bill and the payment, then reads the bills to pay only', async function (assert) {
    // GIVEN Rabbi (owner) has To pay open; December has gas, Estimated
    //       ৳1,080, and nothing else to pay
    // WHEN  he marks it paid at ৳1,000, with a receipt
    // THEN  its bill is added and paid with no read between; then the bills
    //       to pay are read, not the expenses; nothing is left to pay, in the
    //       list, on the card and the tab
    const log = requestLog();
    const gas = toPayLine({
      bill_id: null,
      name: 'Gas',
      amount: '1080.00',
      estimated: true,
    });
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...uploadsApi(),
      summaryApi({ to_pay: { total: '1080.00', count: 1 } }),
      billsToPayApi(billsToPay({ lines: [gas], total: '1080.00' })),
      addBillApi((fields) => bill({ id: fields.id, amount: '1000.00' })),
      payBillApi((fields) => {
        worker.use(log.handler, billsToPayApi());
        return {
          ...entry({
            id: fields.id,
            kind: 'bill',
            bill: COOK_BILL_REF,
            status: 'confirmed',
          }),
          spent: spent('0.00', '1000.00'),
          to_pay: { total: '0.00', count: 0 },
        };
      }),
    );
    await visit('/expenses?tab=to-pay');
    await click('[data-test-mark-paid="Gas"]');
    await fillIn('[data-test-expense-amount]', '1000');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    log.clear();

    await click('[data-test-save-expense]');

    assert.deepEqual(await log.sent(), [
      'POST bills',
      'POST entries/bills',
      'GET bills/to-pay',
    ]);
    assert.dom('[data-test-to-pay-line]').doesNotExist();
    assert.dom('[data-test-spent="to-pay"]').includesText('৳0');
    assert.dom('[data-test-expenses-tab="to-pay"]').hasText('To pay');
  });

  test('two bills are paid one after the other from To pay, each with one read of the bills to pay', async function (assert) {
    // GIVEN December has the cook's ৳2,500 and ৳1,080 of gas to pay; Rabbi
    //       (owner) has To pay open
    // WHEN  he marks Cook paid from his pocket, then Gas
    // THEN  after each save To pay stays open without that bill; the bills
    //       to pay are read once, and the expenses never
    const log = requestLog();
    const gas = toPayLine({ bill_id: 'gas', name: 'Gas', amount: '1080.00' });
    let left = [toPayLine(), gas];
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...uploadsApi(),
      http.get('*/api/v1/bills/to-pay', () =>
        HttpResponse.json({
          success: true,
          message: 'Bills to pay',
          data: billsToPay({ lines: left }),
        }),
      ),
      payBillApi((fields) => {
        left = left.filter(({ bill_id }) => bill_id !== fields.bill_id);
        return {
          ...entry({
            id: fields.id,
            kind: 'bill',
            bill: { ...COOK_BILL_REF, id: fields.bill_id! },
            status: 'confirmed',
          }),
          spent: spent('0.00', '2500.00'),
          to_pay: { total: '1080.00', count: left.length },
        };
      }),
    );
    await visit('/expenses?tab=to-pay');

    for (const name of ['Cook', 'Gas']) {
      await click(`[data-test-mark-paid="${name}"]`);
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      log.clear();
      await click('[data-test-save-expense]');

      assert.deepEqual(await log.sent(), [
        'POST entries/bills',
        'GET bills/to-pay',
      ]);
      assert.strictEqual(currentURL(), '/expenses?tab=to-pay');
      assert.dom(`[data-test-to-pay-line="${name}"]`).doesNotExist();
    }
  });

  for (const [what, open, field, save] of [
    ['groceries', 'groceries', 'groceries-items', 'save-groceries'],
    ['household things', 'household', 'expense-note', 'save-expense'],
  ] as const) {
    test(`${what} from my pocket saved with To pay open read nothing`, async function (assert) {
      // GIVEN Rabbi (owner) has To pay open, with the cook's bill, and fills
      //       in ৳450 of ${what} from his pocket
      // WHEN  he saves
      // THEN  the save is the only request, as no bill to pay changes; the
      //       cook's bill is still listed
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('owner'),
        ...uploadsApi(),
        billsToPayApi(billsToPay({ lines: [toPayLine()], total: '2500.00' })),
        saveGroceriesApi(({ id }) => entry({ id, status: 'confirmed' })),
        payBillApi(({ id }) =>
          entry({
            id,
            kind: 'bill',
            bill_category: {
              id: household.id,
              name: household.name,
              bill_class: 'other',
              starting: 'household',
            },
            status: 'confirmed',
          }),
        ),
      );
      await visit('/expenses?tab=to-pay');
      await click('[data-test-add-expense]');
      await click(`[data-test-expense-for="${open}"]`);
      await fillIn(`[data-test-${field}]`, 'Bulbs');
      await fillIn(
        `[data-test-${open === 'groceries' ? 'groceries' : 'expense'}-amount]`,
        '450',
      );
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      log.clear();

      await click(`[data-test-${save}]`);

      assert.strictEqual((await log.sent()).length, 1);
      assert.dom('[data-test-add-expense-dialog]').doesNotExist();
      assert.dom('[data-test-to-pay-line="Cook"]').exists();
    });
  }

  test('a bill added with To pay open shows there, with one read of the bills to pay', async function (assert) {
    // GIVEN Rabbi (owner) has To pay open, with nothing to pay
    // WHEN  he adds the cook's bill, ৳2,500, not paid yet
    // THEN  the bill is sent and the bills to pay are read, once; To pay
    //       lists the cook's bill
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      choicesApi([billCategory()]),
      addBillApi((fields) => {
        worker.use(
          log.handler,
          billsToPayApi(billsToPay({ lines: [toPayLine()], total: '2500.00' })),
        );
        return bill({ id: fields.id });
      }),
    );
    await visit('/expenses?tab=to-pay');
    await click('[data-test-add-expense]');
    await click('[data-test-expense-for="bill"]');
    await select('[data-test-expense-bill]', COOK.id);
    await click('[data-test-expense-paid="no"] input');
    await fillIn('[data-test-expense-amount]', '2500');
    log.clear();

    await click('[data-test-save-expense]');

    assert.deepEqual(await log.sent(), ['POST bills', 'GET bills/to-pay']);
    assert.dom('[data-test-to-pay-line="Cook"]').includesText('৳2,500');
    assert.dom('[data-test-spent="to-pay"]').includesText('৳2,500');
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
