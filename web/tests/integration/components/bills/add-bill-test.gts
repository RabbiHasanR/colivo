import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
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
  type BillPaymentFields,
  addBillApi,
  bill,
  payBillApi,
} from 'colivo-web/tests/helpers/bills';
import {
  HIJAM,
  MARUF,
  RECEIPT_ID,
  entry,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { salma } from 'colivo-web/tests/helpers/contacts';
import AddBill from 'colivo-web/components/bills/add-bill';

const categories = [billCategory({ paid_to: paidToRahima }), household];
const months = ['2026-11-01', '2026-12-01'];
const RABBI = {
  id: '01a1fd00-0000-7000-8000-000000000002',
  name: 'Rabbi Hasan',
};
const members = [RABBI, HIJAM, MARUF];
/** Whom a bill can be paid to: Rahima, the cook, and Salma. */
const contacts = [paidToRahima, { id: salma.id, name: salma.name }];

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

  test('A member sends the member, date, amount, what it was, Paid to and the receipt, from their pocket', async function (assert) {
    // GIVEN the home pays its cook, Rahima Begum; Maruf is a member
    // WHEN  the owner picks Cook, chooses A member, Maruf, 20 Dec, ৳2,500,
    //       "December salary", keeps Paid to, adds the receipt and saves
    // THEN  Paid to started on Rahima; POST /entries/bills carries Maruf,
    //       20 Dec, 2500, Cook, the note, Rahima, the receipt, from his
    //       pocket
    const sent: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );

    await render(
      <template>
        <AddBill
          @categories={{categories}}
          @months={{months}}
          @month="2026-12-01"
          @members={{members}}
          @contacts={{contacts}}
        />
      </template>,
    );
    await select('[data-test-bill-category]', COOK.id);
    await select('[data-test-bill-payer]', 'member');
    assert.dom('[data-test-bill-paid-to]').hasValue(paidToRahima.id);
    assert.dom('[data-test-bill-month]').doesNotExist();
    await select('[data-test-bill-member]', MARUF.id);
    await fillIn('[data-test-bill-date]', '2026-12-20');
    await fillIn('[data-test-bill-amount]', '2500');
    await fillIn('[data-test-bill-note]', 'December salary');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-bill]');

    assert.deepEqual(
      sent.map(({ id, ...fields }) => ({ ...fields, has_id: Boolean(id) })),
      [
        {
          has_id: true,
          member_id: MARUF.id,
          occurred_on: '2026-12-20',
          amount: '2500',
          bill_category_id: COOK.id,
          note: 'December salary',
          paid_to_contact_id: paidToRahima.id,
          receipt_id: RECEIPT_ID,
          paid_from: 'pocket',
          with_pocket: false,
        },
      ],
    );
  });

  test('The home fund offers only its holders as payer, and with their pocket sends the shared part', async function (assert) {
    // GIVEN the home fund's holders are Rabbi and Hijam; Maruf holds none
    // WHEN  the owner picks Cook, The home fund, Hijam, home fund + pocket,
    //       ৳2,500 with ৳1,000 from the home fund, and saves with a receipt
    // THEN  Paid by offers Rabbi and Hijam only; POST /entries/bills
    //       carries Hijam, from the home fund with his pocket, ৳1,000 of it
    //       from the fund
    const sent: BillPaymentFields[] = [];
    const holders = [RABBI, HIJAM];
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );

    await render(
      <template>
        <AddBill
          @categories={{categories}}
          @months={{months}}
          @month="2026-12-01"
          @members={{members}}
          @holders={{holders}}
          @contacts={{contacts}}
        />
      </template>,
    );
    await select('[data-test-bill-category]', COOK.id);
    await select('[data-test-bill-payer]', 'home_fund');
    assert.deepEqual(
      findAll('[data-test-bill-member] option').map((each) =>
        each.textContent?.trim(),
      ),
      ['Rabbi Hasan', 'Hijam Shusil'],
    );
    await select('[data-test-bill-member]', HIJAM.id);
    await select('[data-test-bill-paid-from]', 'home_fund+pocket');
    await fillIn('[data-test-bill-amount]', '2500');
    await fillIn('[data-test-bill-shared-part]', '1000');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-bill]');

    assert.deepEqual(
      sent.map(({ member_id, paid_from, with_pocket, shared_part }) => ({
        member_id,
        paid_from,
        with_pocket,
        shared_part,
      })),
      [
        {
          member_id: HIJAM.id,
          paid_from: 'home_fund',
          with_pocket: true,
          shared_part: '1000',
        },
      ],
    );
  });
});
