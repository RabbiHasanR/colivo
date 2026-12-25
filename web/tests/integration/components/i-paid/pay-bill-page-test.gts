import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  render,
  triggerEvent,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { http, HttpResponse } from 'msw';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  billCategory,
  household,
  paidToRahima,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  COOK,
  COOK_BILL_ID,
  COOK_BILL_REF,
  type BillPaymentFields,
  billsToPay,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import {
  RECEIPT_ID,
  type BillCorrection,
  type CorrectionFields,
  correctEntryApi,
  correctionEntry,
  entry,
  entryApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HIJAM,
  MARUF,
  groceryFund,
  homeFund,
  shopper,
} from 'colivo-web/tests/helpers/funds';
import PayBillPage from 'colivo-web/components/i-paid/pay-bill-page';

/** 10 am in Dhaka on 12 Dec 2026. */
const now = new Date('2026-12-12T04:00:00Z');

const categories = [billCategory({ paid_to: paidToRahima })];
const contacts = [{ id: paidToRahima.id, name: paidToRahima.name }];

module('Integration | Component | i-paid/pay-bill-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  hooks.beforeEach(function () {
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    this.owner.lookup('service:bills').toPay = billsToPay({
      lines: [toPayLine()],
      total: '2500.00',
    });
  });

  test('a member pays a bill to pay from the money given and their pocket', async function (assert) {
    // GIVEN Maruf has ৳1,500 of home fund money given for the cook's ৳2,500,
    //       due 31 Dec
    // WHEN  I paid a bill opens on the cook's bill, and he picks Given
    //       money + my pocket, types ৳1,600, adds a receipt and sends it
    // THEN  it reads "Due 31 Dec · you were given ৳1,500" and "Waits for the
    //       owner or a manager."; one bill paid is sent toward the cook's
    //       bill, today, ৳1,600, from the money given with his pocket
    const sent: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund({
        with_shoppers: [shopper(MARUF, '1500.00', { bill: COOK_BILL_REF })],
      }),
    ];
    await render(
      <template>
        <PayBillPage
          @categories={{categories}}
          @contacts={{contacts}}
          @billId={{COOK_BILL_ID}}
          @now={{now}}
        />
      </template>,
    );

    assert.dom('[data-test-pay-bill-choice]').hasValue(COOK_BILL_ID);
    assert
      .dom('[data-test-pay-bill-due]')
      .hasText('Due 31 Dec · you were given ৳1,500');
    assert
      .dom('[data-test-pay-bill-who-confirms]')
      .hasText('Waits for the owner or a manager.');
    await click('[data-test-pay-bill-from="given_pocket"]');
    await fillIn('[data-test-pay-bill-amount]', '1600');
    await triggerEvent('[data-test-pay-bill-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-pay-bill]');

    assert.strictEqual(sent.length, 1);
    const { id, receipt_id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.ok(receipt_id, 'the receipt');
    assert.deepEqual(fields, {
      bill_id: COOK_BILL_ID,
      occurred_on: '2026-12-12',
      amount: '1600',
      paid_from: 'given',
      with_pocket: true,
    });
  });

  test('Paid from offers the money given only while I have some, and says what each choice does', async function (assert) {
    // GIVEN Maruf has no home fund money given, then ৳1,500 of it
    // WHEN  I paid a bill shows, and he picks each choice
    // THEN  without money given only All from my pocket is offered, chosen,
    //       reading "All of it is credited to you."; with it, Money given to
    //       me (৳1,500) starts chosen, reading "Paid with the money you were
    //       given.", and Given money + my pocket reads "The extra above the
    //       money given is credited to you."
    const choices = () =>
      findAll('[data-test-pay-bill-from]').map((each) =>
        each.textContent?.trim(),
      );
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];
    await render(
      <template>
        <PayBillPage @categories={{categories}} @contacts={{contacts}} />
      </template>,
    );

    assert.deepEqual(choices(), ['All from my pocket']);
    assert.dom('[data-test-pay-bill-from="pocket"] input').isChecked();
    assert
      .dom('[data-test-pay-bill-from-line]')
      .hasText('All of it is credited to you.');

    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund({
        with_shoppers: [shopper(MARUF, '1500.00', { bill: COOK_BILL_REF })],
      }),
    ];
    await render(
      <template>
        <PayBillPage @categories={{categories}} @contacts={{contacts}} />
      </template>,
    );

    assert.deepEqual(choices(), [
      'Money given to me (৳1,500)',
      'Given money + my pocket',
      'All from my pocket',
    ]);
    assert.dom('[data-test-pay-bill-from="given"] input').isChecked();
    assert
      .dom('[data-test-pay-bill-from-line]')
      .hasText('Paid with the money you were given.');
    await click('[data-test-pay-bill-from="given_pocket"]');
    assert
      .dom('[data-test-pay-bill-from-line]')
      .hasText('The extra above the money given is credited to you.');
  });

  test('the owner or a manager reads that it is saved right away', async function (assert) {
    // GIVEN Rabbi (owner) pays a bill himself
    // WHEN  I paid a bill shows
    // THEN  it reads "Saved right away." and its button "Save"
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];
    await render(
      <template>
        <PayBillPage @categories={{categories}} @contacts={{contacts}} />
      </template>,
    );

    assert
      .dom('[data-test-pay-bill-who-confirms]')
      .hasText('Saved right away.');
    assert.dom('[data-test-save-pay-bill]').hasText('Save');
  });

  test('the bill picker lists earlier months’ bills from their month', async function (assert) {
    // GIVEN the cook's ৳2,500 is left this month and ৳300 from November
    // WHEN  I paid a bill shows
    // THEN  Bill lists this month's, then November's as "From November"
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];
    this.owner.lookup('service:bills').toPay = billsToPay({
      lines: [toPayLine()],
      earlier: [
        {
          month: '2026-11-01',
          lines: [
            toPayLine({
              bill_id: 'november-cook',
              month: '2026-11-01',
              amount: '300.00',
            }),
          ],
        },
      ],
    });
    await render(
      <template>
        <PayBillPage @categories={{categories}} @contacts={{contacts}} />
      </template>,
    );

    assert.deepEqual(
      findAll('[data-test-pay-bill-choice] option')
        .map((each) => each.textContent?.trim())
        .slice(0, 3),
      [
        'Choose the bill',
        'Cook · ৳2,500 · Postpaid',
        'Cook · ৳300 · From November',
      ],
    );
  });

  test('shows the server’s refusal and keeps what was typed', async function (assert) {
    // GIVEN Maruf has ৳1,500 of home fund money given
    // WHEN  he sends ৳1,600 of the cook's bill all from it, and the server
    //       refuses: "Can't save: not enough money."
    // THEN  the refusal shows, and the form keeps the bill and ৳1,600
    const words = "Can't save: not enough money.";
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/bills', () =>
        HttpResponse.json(
          { success: false, message: words, errors: [words] },
          { status: 400 },
        ),
      ),
    );
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund({
        with_shoppers: [shopper(MARUF, '1500.00', { bill: COOK_BILL_REF })],
      }),
    ];
    await render(
      <template>
        <PayBillPage
          @categories={{categories}}
          @contacts={{contacts}}
          @billId={{COOK_BILL_ID}}
        />
      </template>,
    );
    await fillIn('[data-test-pay-bill-amount]', '1600');
    await triggerEvent('[data-test-pay-bill-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    await click('[data-test-save-pay-bill]');

    assert.dom('[data-test-pay-bill-error]').hasText(words);
    assert.dom('[data-test-pay-bill-choice]').hasValue(COOK_BILL_ID);
    assert.dom('[data-test-pay-bill-amount]').hasValue('1600');
  });

  test('a member reports a bill paid on the spot: what it was and whom it was paid to', async function (assert) {
    // GIVEN Maruf has no money given; the cook's bill is paid to Rahima
    // WHEN  he picks "Cook · Paid on the spot", types "Eid bonus" in What
    //       was it?, keeps Paid to, types ৳500, adds a receipt and sends it
    // THEN  Paid to starts on Rahima; one bill paid is sent for the cook's
    //       category, today, ৳500, from his pocket, with what it was and
    //       whom it was paid to
    const sent: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );
    const cook = categories[0]!;
    await render(
      <template>
        <PayBillPage
          @categories={{categories}}
          @contacts={{contacts}}
          @now={{now}}
        />
      </template>,
    );

    assert.dom('[data-test-pay-bill-note]').doesNotExist();
    await fillIn('[data-test-pay-bill-choice]', cook.id);
    assert
      .dom(`[data-test-pay-bill-choice] option[value="${cook.id}"]`)
      .hasText('Cook · Paid on the spot');
    assert.dom('[data-test-pay-bill-paid-to]').hasValue(paidToRahima.id);
    await fillIn('[data-test-pay-bill-note]', 'Eid bonus');
    await fillIn('[data-test-pay-bill-amount]', '500');
    await triggerEvent('[data-test-pay-bill-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-pay-bill]');

    assert.strictEqual(sent.length, 1);
    const { id, receipt_id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.ok(receipt_id, 'the receipt');
    assert.deepEqual(fields, {
      bill_category_id: cook.id,
      note: 'Eid bonus',
      paid_to_contact_id: paidToRahima.id,
      occurred_on: '2026-12-12',
      amount: '500',
      paid_from: 'pocket',
      with_pocket: false,
    });
  });

  test("a member's correction of a bill paid keeps its bill and where it was paid from", async function (assert) {
    // GIVEN Maruf's confirmed ৳1,600 toward the cook's bill, ৳1,500 of it
    //       from the money given
    // WHEN  he corrects it to ৳1,700 with a new receipt, and presses Send
    //       correction before and after giving a reason
    // THEN  the bill, Paid from and the ৳1,500 can't be changed; with no
    //       reason nothing is sent and it says so; then one correction is
    //       sent with a new id, the same source and shared part
    const sent: CorrectionFields[] = [];
    const paid = entry({
      kind: 'bill',
      amount: '1600.00',
      pocket_part: '100.00',
      shared_part: '1500.00',
      shared_from: 'given',
      fund: 'home',
      bill_category: COOK,
      bill: COOK_BILL_REF,
      note: null,
      receipt_id: '01a1fd00-0000-7000-8000-0000000f00aa',
      status: 'confirmed',
      can_correct: true,
      spendable: { grocery_fund: '0.00', given: '1500.00', home_fund: '0.00' },
    });
    worker.use(
      ...uploadsApi(),
      correctEntryApi(() => correctionEntry({ kind: 'bill' }), sent),
      entryApi(paid),
    );
    await render(<template><PayBillPage @entry={{paid}} /></template>);

    assert.dom('[data-test-pay-bill-choice]').isDisabled();
    assert.deepEqual(
      findAll('[data-test-pay-bill-from]').map((each) =>
        each.textContent?.trim(),
      ),
      ['Given money + my pocket'],
    );
    assert
      .dom('[data-test-pay-bill-shared-part]')
      .hasValue('1500')
      .hasAttribute('readonly');
    assert.dom('[data-test-save-pay-bill]').hasText('Send correction');
    await fillIn('[data-test-pay-bill-amount]', '1700');
    await triggerEvent('[data-test-pay-bill-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-pay-bill]');
    assert
      .dom('[data-test-field="reason"] [data-test-field-error]')
      .hasText('Say why it is corrected.');
    assert.deepEqual(sent, []);
    await fillIn('[data-test-pay-bill-reason]', 'Receipt says 1,700');
    await click('[data-test-save-pay-bill]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.deepEqual(fields, {
      kind: 'bill',
      occurred_on: '2026-12-12',
      amount: '1700',
      paid_from: 'given',
      with_pocket: true,
      shared_part: '1500',
      note: null,
      paid_to_contact_id: null,
      receipt_id: RECEIPT_ID,
      reason: 'Receipt says 1,700',
    });
  });

  test("the owner's correction of a bill paid on the spot may change its category and source", async function (assert) {
    // GIVEN Hijam's confirmed ৳300 of bulbs under Household, all from the
    //       home fund cash he holds (৳900 to spend)
    // WHEN  Rabbi (owner) corrects it to Cook, ৳200 of it from the home fund
    //       and the rest from Hijam's pocket
    // THEN  the form starts on the home fund and speaks of their pocket;
    //       the correction names the new category, source and shared part
    const sent: CorrectionFields[] = [];
    const bulbs = entry({
      kind: 'bill',
      amount: '300.00',
      pocket_part: '0.00',
      shared_part: '300.00',
      shared_from: 'held',
      fund: 'home',
      member: { id: HIJAM.id, name: HIJAM.name },
      bill_category: {
        id: household.id,
        name: household.name,
        bill_class: 'other',
        starting: 'household',
      },
      note: 'Bulbs',
      status: 'confirmed',
      can_correct: true,
      spendable: { grocery_fund: '0.00', given: '0.00', home_fund: '900.00' },
    });
    const all = [...categories, household];
    worker.use(
      correctEntryApi(
        () => correctionEntry({ kind: 'bill', status: 'confirmed' }),
        sent,
      ),
    );
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:bills').toPay = null;
    await render(
      <template>
        <PayBillPage
          @entry={{bulbs}}
          @categories={{all}}
          @contacts={{contacts}}
        />
      </template>,
    );

    assert.dom('[data-test-pay-bill-choice]').hasValue(household.id);
    assert.deepEqual(
      findAll('[data-test-pay-bill-from]').map((each) =>
        each.textContent?.trim(),
      ),
      ['Home fund (৳900)', 'Home fund + their pocket', 'All from their pocket'],
    );
    assert.dom('[data-test-pay-bill-from="home_fund"] input').isChecked();
    await fillIn('[data-test-pay-bill-choice]', categories[0]!.id);
    await click('[data-test-pay-bill-from="home_fund_pocket"]');
    await fillIn('[data-test-pay-bill-shared-part]', '200');
    await fillIn('[data-test-pay-bill-reason]', 'Wrong bill');
    await click('[data-test-save-pay-bill]');

    const [{ bill_category_id, paid_from, with_pocket, shared_part } = {}] =
      sent as BillCorrection[];
    assert.deepEqual(
      { bill_category_id, paid_from, with_pocket, shared_part },
      {
        bill_category_id: categories[0]!.id,
        paid_from: 'home_fund',
        with_pocket: true,
        shared_part: '200',
      },
    );
  });
});
