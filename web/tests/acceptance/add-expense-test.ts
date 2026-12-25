import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  billCategoriesApi,
  billCategory,
  startingBills,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  type BillPaymentFields,
  billsToPayApi,
  payBillApi,
} from 'colivo-web/tests/helpers/bills';
import { contactsApi } from 'colivo-web/tests/helpers/contacts';
import {
  ME_ID,
  RECEIPT_ID,
  entriesApi,
  entriesMonth,
  entry,
  spent,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';

const WATER_FILTER = billCategory({
  id: '01a1fd00-0000-7000-8000-0000000000da',
  name: 'Water filter',
  bill_class: 'postpaid',
  default_estimate: null,
});

module('Acceptance | add expense', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    "acceptance: the owner pays a bill that isn't in our bills and saves it for next time",
    async function (assert) {
      // GIVEN Rabbi (owner) is on Expenses; nothing is recorded in December,
      //       and our bills are Household and Landlord rent
      // WHEN  he opens + Add expense, chooses A bill and + Another bill, types
      //       "Water filter", ticks Save it to our bills, picks Postpaid,
      //       enters ৳1,200 on 12 Dec with a receipt, and saves
      // THEN  one save is sent, with the new bill and its payment together;
      //       the popup closes; the list shows Water filter, ৳1,200, and Spent
      //       this month is ৳1,200; opened again, Which bill? offers it
      const log = requestLog();
      const sent: BillPaymentFields[] = [];
      worker.use(
        log.handler,
        loggedInAs('owner'),
        ...uploadsApi(),
        ...contactsApi([]),
        ...billCategoriesApi(startingBills),
        billsToPayApi(),
        entriesApi(),
        payBillApi((fields) => {
          const payment = entry({
            id: fields.id,
            kind: 'bill',
            occurred_on: fields.occurred_on,
            amount: '1200.00',
            pocket_part: '1200.00',
            member: { id: ME_ID, name: 'Rabbi Hasan' },
            note: null,
            receipt_id: fields.receipt_id,
            bill_category: {
              id: WATER_FILTER.id,
              name: WATER_FILTER.name,
              bill_class: WATER_FILTER.bill_class,
              starting: null,
            },
            bill_name: WATER_FILTER.name,
            status: 'confirmed',
          });
          const now = spent('0.00', '1200.00');
          worker.use(
            ...billCategoriesApi([...startingBills, WATER_FILTER]),
            entriesApi(entriesMonth({ entries: [payment], spent: now })),
          );
          return { ...payment, spent: now };
        }, sent),
      );
      await visit('/expenses');

      await click('[data-test-add-expense]');
      await click('[data-test-expense-for="bill"]');
      await select('[data-test-expense-bill]', 'another');
      await fillIn('[data-test-expense-bill-name]', 'Water filter');
      await click('[data-test-expense-save-bill]');
      await select('[data-test-expense-bill-class]', 'postpaid');
      await fillIn('[data-test-expense-amount]', '1200');
      await fillIn('[data-test-expense-date]', '2026-12-12');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-expense]');

      assert.deepEqual(
        (await log.sent()).filter((request) => !request.startsWith('GET ')),
        ['POST attachments', 'POST entries/bills'],
      );
      assert.deepEqual(
        sent.map(
          ({ new_bill, amount, occurred_on, paid_from, receipt_id }) => ({
            new_bill,
            amount,
            occurred_on,
            paid_from,
            receipt_id,
          }),
        ),
        [
          {
            new_bill: { name: 'Water filter', bill_class: 'postpaid' },
            amount: '1200',
            occurred_on: '2026-12-12',
            paid_from: 'pocket',
            receipt_id: RECEIPT_ID,
          },
        ],
      );
      assert.dom('[data-test-add-expense-dialog]').doesNotExist();
      assert
        .dom(`[data-test-entry="${sent[0]!.id}"]`)
        .includesText('Water filter')
        .includesText('৳1,200');
      assert.dom('[data-test-spent="total"]').includesText('৳1,200');

      await click('[data-test-add-expense]');
      await click('[data-test-expense-for="bill"]');
      assert.true(
        findAll('[data-test-expense-bill] option').some(
          (option) => option.textContent?.trim() === 'Water filter',
        ),
        'Which bill? offers Water filter',
      );
    },
  );
});
