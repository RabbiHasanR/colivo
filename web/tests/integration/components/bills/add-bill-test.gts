import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, render, select } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  billCategory,
  household,
  paidToRahima,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  COOK,
  type BillFields,
  addBillApi,
  bill,
} from 'colivo-web/tests/helpers/bills';
import AddBill from 'colivo-web/components/bills/add-bill';

const categories = [billCategory({ paid_to: paidToRahima }), household];
const months = ['2026-11-01', '2026-12-01'];

module('Integration | Component | bills/add-bill', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  hooks.beforeEach(function () {
    this.owner.lookup('service:session').me = me('owner');
  });

  test('Not paid yet sends the bill, month, amount, due date and note, and asks no receipt or Paid to', async function (assert) {
    // GIVEN the home pays its cook; Expenses shows December
    // WHEN  the owner picks Cook, keeps Not paid yet, types ৳2,500, due
    //       31 Dec, "December salary", and saves
    // THEN  POST /bills carries Cook, December, 2500, 31 Dec and the note;
    //       the form asked no receipt nor Paid to
    const sent: BillFields[] = [];
    worker.use(addBillApi((fields) => bill({ id: fields.id }), sent));

    await render(
      <template>
        <AddBill
          @categories={{categories}}
          @months={{months}}
          @month="2026-12-01"
        />
      </template>,
    );
    assert.dom('[data-test-bill-payer]').hasValue('unpaid');
    assert.dom('[data-test-receipt]').doesNotExist();
    assert.dom('[data-test-bill-paid-to]').doesNotExist();
    await select('[data-test-bill-category]', COOK.id);
    await fillIn('[data-test-bill-amount]', '2500');
    await fillIn('[data-test-bill-due]', '2026-12-31');
    await fillIn('[data-test-bill-note]', 'December salary');
    await click('[data-test-save-bill]');

    assert.true(Boolean(sent[0]?.id), 'it has an id of its own');
    assert.deepEqual(
      sent.map(({ bill_category_id, month, amount, due_on, note }) => ({
        bill_category_id,
        month,
        amount,
        due_on,
        note,
      })),
      [
        {
          bill_category_id: COOK.id,
          month: '2026-12-01',
          amount: '2500',
          due_on: '2026-12-31',
          note: 'December salary',
        },
      ],
    );
  });

  test("shows the server's refusal on the form", async function (assert) {
    // GIVEN the server refuses the bill: Cook was removed (400)
    // WHEN  the owner saves Cook at ৳2,500
    // THEN  the form shows the server's words
    const refused = 'This bill was removed. Choose another.';
    worker.use(
      http.post('*/api/v1/bills', () =>
        HttpResponse.json(
          { success: false, message: refused, errors: [refused] },
          { status: 400 },
        ),
      ),
    );

    await render(
      <template>
        <AddBill
          @categories={{categories}}
          @months={{months}}
          @month="2026-12-01"
        />
      </template>,
    );
    await select('[data-test-bill-category]', COOK.id);
    await fillIn('[data-test-bill-amount]', '2500');
    await click('[data-test-save-bill]');

    assert.dom('[data-test-add-bill-error]').hasText(refused);
  });
});
