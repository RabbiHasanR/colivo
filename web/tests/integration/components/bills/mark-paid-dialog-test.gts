import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { paidToRahima } from 'colivo-web/tests/helpers/bill-categories';
import {
  COOK_BILL_ID,
  type BillFields,
  type BillPaymentFields,
  addBillApi,
  bill,
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { RECEIPT_ID, entry } from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { salma } from 'colivo-web/tests/helpers/contacts';
import BillsToPayPage from 'colivo-web/components/bills/bills-to-pay-page';

const contacts = [paidToRahima, { id: salma.id, name: salma.name }];

/** December owes the cook ৳1,000 more; I hold home fund cash. */
const owing = billsToPay({
  lines: [toPayLine({ amount: '1000.00' })],
  total: '1000.00',
  free_to_spend: '3000.00',
  can_pay: true,
});

module('Integration | Component | bills/mark-paid-dialog', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('Mark paid sends the amount left, the date, Paid to and the receipt toward the bill from the home fund, and Bills to pay shows the answer', async function (assert) {
    // GIVEN December owes the cook ৳1,000 more, paid to Rahima Begum; I hold
    //       home fund cash
    // WHEN  I press Mark paid on Cook, keep the amount and Paid to, date it
    //       20 Dec, add the receipt and save
    // THEN  the amount started on ৳1,000 and Paid to on Rahima; POST
    //       /entries/bills carries the bill, 20 Dec, 1000, from the home
    //       fund, Rahima and the receipt; Bills to pay no longer lists Cook
    const sent: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      billsToPayApi(owing),
      payBillApi((fields) => {
        worker.use(billsToPayApi(billsToPay({ can_pay: true })));
        return entry({ id: fields.id, kind: 'bill', status: 'confirmed' });
      }, sent),
    );
    await this.owner.lookup('service:bills').readToPay();

    await render(
      <template><BillsToPayPage @contacts={{contacts}} /></template>,
    );
    await click('[data-test-mark-paid="Cook"]');
    assert.dom('[data-test-mark-paid-amount]').hasValue('1000');
    assert.dom('[data-test-mark-paid-paid-to]').hasValue(paidToRahima.id);
    await fillIn('[data-test-mark-paid-date]', '2026-12-20');
    await triggerEvent(
      '[data-test-mark-paid-dialog] [data-test-receipt] input',
      'change',
      {
        files: [pngFile('receipt.png')],
      },
    );
    await click('[data-test-save-mark-paid]');

    assert.deepEqual(
      sent.map(({ id, ...fields }) => ({ ...fields, has_id: Boolean(id) })),
      [
        {
          has_id: true,
          bill_id: COOK_BILL_ID,
          occurred_on: '2026-12-20',
          amount: '1000',
          paid_from: 'home_fund',
          with_pocket: false,
          paid_to_contact_id: paidToRahima.id,
          receipt_id: RECEIPT_ID,
        },
      ],
    );
    assert.dom('[data-test-mark-paid-dialog]').doesNotExist();
    assert.dom('[data-test-to-pay-line]').doesNotExist();
  });

  test("Mark paid shows the server's refusal in the dialog", async function (assert) {
    // GIVEN the server refuses the payment: I hold less than ৳1,000 (400)
    // WHEN  I press Mark paid on Cook and save it with a receipt
    // THEN  the dialog stays open with the server's words
    const refused = 'You hold ৳500 of the home fund. Pay at most that.';
    worker.use(
      ...uploadsApi(),
      billsToPayApi(owing),
      http.post('*/api/v1/entries/bills', () =>
        HttpResponse.json(
          { success: false, message: refused, errors: [refused] },
          { status: 400 },
        ),
      ),
    );
    await this.owner.lookup('service:bills').readToPay();

    await render(
      <template><BillsToPayPage @contacts={{contacts}} /></template>,
    );
    await click('[data-test-mark-paid="Cook"]');
    await triggerEvent(
      '[data-test-mark-paid-dialog] [data-test-receipt] input',
      'change',
      {
        files: [pngFile('receipt.png')],
      },
    );
    await click('[data-test-save-mark-paid]');

    assert.dom('[data-test-mark-paid-error]').hasText(refused);
  });

  test('Mark paid on a worked-out line asks the actual amount, adds the bill, then pays it', async function (assert) {
    // GIVEN December's Landlord rent is worked out at ৳15,645, Estimated; I
    //       hold home fund cash
    // WHEN  I press Mark paid on it, type the actual ৳15,800, add the
    //       receipt and save
    // THEN  the amount started empty; POST /bills adds Landlord rent for
    //       December at 15800, then POST /entries/bills pays that bill
    const rent = {
      id: '01a1fd00-0000-7000-8000-0000000000d9',
      name: 'Landlord rent',
      bill_class: 'rent' as const,
      starting: 'landlord_rent' as const,
    };
    const added: BillFields[] = [];
    const paid: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      billsToPayApi(
        billsToPay({
          lines: [
            toPayLine({
              bill_id: null,
              bill_category: rent,
              due_on: null,
              note: null,
              paid_to: null,
              amount: '15645.00',
              estimated: true,
            }),
          ],
          can_pay: true,
        }),
      ),
      addBillApi(
        (fields) => bill({ id: fields.id, bill_category: rent }),
        added,
      ),
      payBillApi(
        (fields) => entry({ id: fields.id, kind: 'bill', status: 'confirmed' }),
        paid,
      ),
    );
    await this.owner.lookup('service:bills').readToPay();

    await render(
      <template><BillsToPayPage @contacts={{contacts}} /></template>,
    );
    await click('[data-test-mark-paid="Landlord rent"]');
    assert.dom('[data-test-mark-paid-amount]').hasValue('');
    await fillIn('[data-test-mark-paid-amount]', '15800');
    await triggerEvent(
      '[data-test-mark-paid-dialog] [data-test-receipt] input',
      'change',
      { files: [pngFile('receipt.png')] },
    );
    await click('[data-test-save-mark-paid]');

    assert.deepEqual(
      added.map(({ bill_category_id, month, amount }) => ({
        bill_category_id,
        month,
        amount,
      })),
      [{ bill_category_id: rent.id, month: '2026-12-01', amount: '15800' }],
    );
    assert.deepEqual(
      paid.map(({ bill_id, amount }) => ({ bill_id, amount })),
      [{ bill_id: added[0]?.id, amount: '15800' }],
    );
  });
});
