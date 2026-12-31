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
  COOK_BILL_ID,
  COOK_BILL_REF,
  type Bill,
  type BillFields,
  type BillPaymentFields,
  addBillApi,
  bill,
  billsToPay,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { salma } from 'colivo-web/tests/helpers/contacts';
import {
  spendable,
  HIJAM,
  MARUF,
  ME_ID,
  RECEIPT_ID,
  cashOf,
  whoCanPay,
  type BillCorrection,
  type CorrectionFields,
  correctEntryApi,
  correctionEntry,
  entry,
  entryApi,
  spends,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import BillForm from 'colivo-web/components/expenses/bill-form';
import { lineId } from 'colivo-web/utils/bills';
import {
  HOME_FUND_ID,
  GROCERY_FUND,
  HOME_FUND,
  SOFA,
  SOFA_ID,
} from 'colivo-web/tests/helpers/funds';

/** 10 am in Dhaka on 12 Dec 2026. */
const now = new Date('2026-12-12T04:00:00Z');

const RABBI = { id: ME_ID, name: 'Rabbi Hasan' };
const members = [MARUF, HIJAM, RABBI];
const cook = billCategory({ paid_to: paidToRahima });
const internet = billCategory({
  id: '01a1fd00-0000-7000-8000-0000000000d2',
  name: 'Internet',
  bill_class: 'prepaid',
});
const categories = [cook, household, internet];
/** Whom a bill can be paid to: Rahima, the cook, and Salma. */
const contacts = [paidToRahima, { id: salma.id, name: salma.name }];

/** December owes the cook ৳2,500, due 31 Dec. */
const owing = billsToPay({ lines: [toPayLine()], total: '2500.00' });

/** The words of each choice of a drop-down. */
const optionsOf = (selector: string) =>
  findAll(`${selector} option`).map((each) => each.textContent?.trim());

module('Integration | Component | expenses/bill-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  const roles = [
    // [who, who may have paid a bill, who confirms it]
    [
      'owner',
      ['Rabbi Hasan', 'Hijam Shusil', 'Maruf'],
      'As the owner your entry is saved right away.',
    ],
    [
      'manager',
      ['Rabbi Hasan', 'Hijam Shusil', 'Maruf'],
      'As a manager your entry is saved right away.',
    ],
    ['member', [], 'The owner or a manager confirms it before it counts.'],
  ] as const;
  for (const [role, payers, words] of roles) {
    test(`says who confirms a bill, and the owner and managers choose who paid it (${role})`, async function (assert) {
      // GIVEN I am the ${role}
      // WHEN  the form for a bill shows
      // THEN  the owner and managers choose among every member, me first; a
      //       member isn't asked, as it is theirs; it says who confirms it
      this.owner.lookup('service:session').me = me(role);

      await render(
        <template>
          <BillForm
            @members={{members}}
            @categories={{categories}}
            @contacts={{contacts}}
            @toPay={{owing}}
            @now={{now}}
          />
        </template>,
      );

      assert.deepEqual(optionsOf('[data-test-expense-who-paid]'), [...payers]);
      assert.dom('[data-test-expense-who-confirms]').hasText(words);
    });
  }

  test('Not paid yet asks the month, due date and note, with no receipt or Paid from, and adds the bill', async function (assert) {
    // GIVEN the cook isn't owed anything yet; our first month was November
    // WHEN  the owner chooses Cook and Not paid yet, types ৳2,500, picks
    //       November, due 30 Nov, "November salary", and saves
    // THEN  the form asks no receipt, date, payer or Paid from, and says it
    //       becomes an expense when someone pays it; one POST /bills
    //       carries what was typed and Rahima, the cook's usual contact; the
    //       form answers with the bill added
    const sent: BillFields[] = [];
    const added: Bill[] = [];
    const nothingOwed = billsToPay();
    worker.use(addBillApi((fields) => bill({ id: fields.id }), sent));
    this.owner.lookup('service:session').me = me('owner');
    const onAdded = (each: Bill) => added.push(each);
    await render(
      <template>
        <BillForm
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{nothingOwed}}
          @now={{now}}
          @onAdded={{onAdded}}
        />
      </template>,
    );

    await select('[data-test-expense-bill]', cook.id);
    assert.dom('[data-test-expense-paid="yes"] input').isChecked();
    await click('[data-test-expense-paid="no"]');
    assert.deepEqual(
      findAll('[data-test-bill-form] label[for]').map((label) =>
        label.textContent?.trim(),
      ),
      [
        'Which bill?',
        'Amount (৳)',
        'Month',
        'Due date (optional)',
        'Paid to (optional)',
        'Note (optional)',
      ],
    );
    assert.dom('[data-test-receipt]').doesNotExist();
    assert
      .dom('[data-test-expense-who-confirms]')
      .hasText('It becomes an expense when someone pays it.');
    assert.dom('[data-test-save-expense]').hasText('Add to To pay');
    assert.dom('[data-test-expense-month]').hasValue('2026-12-01');
    await fillIn('[data-test-expense-amount]', '2500');
    await select('[data-test-expense-month]', '2026-11-01');
    await fillIn('[data-test-expense-due]', '2026-11-30');
    await fillIn('[data-test-expense-note]', 'November salary');
    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ id, ...fields }) => ({ ...fields, has_id: Boolean(id) })),
      [
        {
          has_id: true,
          bill_category_id: cook.id,
          month: '2026-11-01',
          amount: '2500',
          due_on: '2026-11-30',
          note: 'November salary',
          paid_to_contact_id: paidToRahima.id,
        },
      ],
    );
    assert.deepEqual(
      added.map((each) => each.id),
      [sent[0]?.id],
    );
  });

  test('one of our bills paid on the spot carries who paid, the day, what it was, Paid to and the receipt', async function (assert) {
    // GIVEN the home pays its cook, Rahima Begum, and doesn't owe it
    // WHEN  the owner chooses Cook, paid by Maruf on 11 Dec, ৳2,500,
    //       "December salary", keeps Paid to, adds the receipt and saves
    // THEN  Paid to starts on Rahima; one POST /entries/bills carries them,
    //       from Maruf's pocket
    const sent: BillPaymentFields[] = [];
    const nothingOwed = billsToPay();
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template>
        <BillForm
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{nothingOwed}}
          @now={{now}}
        />
      </template>,
    );

    await select('[data-test-expense-bill]', cook.id);
    assert.dom('[data-test-expense-paid-to]').hasValue(paidToRahima.id);
    await select('[data-test-expense-who-paid]', MARUF.id);
    await fillIn('[data-test-expense-date]', '2026-12-11');
    await fillIn('[data-test-expense-amount]', '2500');
    await fillIn('[data-test-expense-note]', 'December salary');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ id, ...fields }) => ({ ...fields, has_id: Boolean(id) })),
      [
        {
          has_id: true,
          member_id: MARUF.id,
          occurred_on: '2026-12-11',
          amount: '2500',
          bill_category_id: cook.id,
          note: 'December salary',
          paid_to_contact_id: paidToRahima.id,
          receipt_id: RECEIPT_ID,
          paid_from: 'pocket',
          with_pocket: false,
        },
      ],
    );
  });

  test('Is it paid? is asked of the owner and managers only, and not of a bill already to pay', async function (assert) {
    // GIVEN December owes the cook; Internet isn't owed
    // WHEN  a manager chooses Internet, then the cook's bill to pay; then
    //       a member chooses Internet
    // THEN  only the manager's Internet asks whether it is paid
    this.owner.lookup('service:session').me = me('manager');
    const form = <template>
      <BillForm
        @members={{members}}
        @categories={{categories}}
        @contacts={{contacts}}
        @toPay={{owing}}
        @now={{now}}
      />
    </template>;

    await render(form);
    await select('[data-test-expense-bill]', internet.id);
    assert.dom('[data-test-expense-paid]').exists({ count: 2 });
    await select('[data-test-expense-bill]', COOK_BILL_ID);
    assert.dom('[data-test-expense-paid]').doesNotExist();

    this.owner.lookup('service:session').me = me('member');
    await render(form);
    await select('[data-test-expense-bill]', internet.id);
    assert.dom('[data-test-expense-paid]').doesNotExist();
  });

  test('household things as priced items are sent in order, with no amount or note', async function (assert) {
    // GIVEN I am a member
    // WHEN  I add LED bulbs ৳180 and a bucket ৳250.50, and save with a
    //       receipt
    // THEN  What did you buy? goes as the first is added; one POST
    //       /entries/bills carries the two in order under Household, with
    //       no amount or note, as the API adds them up
    const sent: BillPaymentFields[] = [];
    const nothingOwed = billsToPay();
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(
      <template>
        <BillForm
          @household={{true}}
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{nothingOwed}}
          @now={{now}}
        />
      </template>,
    );
    await fillIn('[data-test-expense-note]', 'bulbs');

    await click('[data-test-add-line]');
    assert.dom('[data-test-expense-note]').doesNotExist();
    await fillIn('[data-test-line="0"] [data-test-line-name]', 'LED bulbs');
    await fillIn('[data-test-line="0"] [data-test-line-price]', '180');
    await click('[data-test-add-line]');
    await fillIn('[data-test-line="1"] [data-test-line-name]', 'Bucket');
    await fillIn('[data-test-line="1"] [data-test-line-price]', '250.50');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ bill_category_id, lines, amount, note }) => ({
        bill_category_id,
        lines,
        amount,
        note,
      })),
      [
        {
          bill_category_id: household.id,
          lines: [
            { name: 'LED bulbs', price: '180' },
            { name: 'Bucket', price: '250.50' },
          ],
          amount: undefined,
          note: undefined,
        },
      ],
    );
  });

  test('a bill is paid from the pocket, any fund held or any money given', async function (assert) {
    // GIVEN I (the owner) can spend ৳5,450 of the home fund and ৳500 of the
    //       grocery fund; Maruf has ৳1,500 given to him for a bill, and
    //       ৳300 for groceries
    // WHEN  I choose the home fund, then that Maruf paid
    // THEN  mine offers my pocket and both funds; Maruf's starts again at his
    //       pocket and offers the money given from each
    this.owner.lookup('service:session').me = me('owner');
    const spendableBy = whoCanPay([
      spends(
        RABBI,
        cashOf(GROCERY_FUND, { held: '500.00' }),
        cashOf(HOME_FUND, { held: '5450.00' }),
      ),
      spends(
        MARUF,
        cashOf(GROCERY_FUND, { given: '300.00' }),
        cashOf(HOME_FUND, { given: '1500.00' }),
      ),
    ]);
    await render(
      <template>
        <BillForm
          @members={{members}}
          @spendableBy={{spendableBy}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{owing}}
          @now={{now}}
        />
      </template>,
    );

    assert.deepEqual(optionsOf('[data-test-expense-paid-from]'), [
      'My pocket',
      'Grocery fund (৳500)',
      'Home fund (৳5,450)',
    ]);
    await select('[data-test-expense-paid-from]', HOME_FUND_ID);
    await select('[data-test-expense-who-paid]', MARUF.id);

    assert.dom('[data-test-expense-paid-from]').hasValue('pocket');
    assert.deepEqual(optionsOf('[data-test-expense-paid-from]'), [
      'Their pocket',
      'Grocery fund (৳0 to spend)',
      'Home fund (৳0 to spend)',
      'Grocery fund money given (৳300)',
      'Home fund money given (৳1,500)',
    ]);
  });

  const parts = [
    // [the part from the money given, as typed, what is sent for it]
    ['left empty', '', {}],
    ['filled', '1000', { shared_part: '1000' }],
  ] as const;
  for (const [what, typed, part] of parts) {
    test(`money given asks its part of a bill, and sends it only when filled (${what})`, async function (assert) {
      // GIVEN Maruf (a member) has ৳1,500 given to him for the cook's
      //       ৳2,500 bill
      // WHEN  he pays it from the money given, with its part ${what}
      // THEN  the part shows only for a fund, says what it can be and that
      //       the rest comes from his pocket; the save sends the source with
      //       his pocket, and the part typed, if any
      const sent: BillPaymentFields[] = [];
      worker.use(
        ...uploadsApi(),
        payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
      );
      this.owner.lookup('service:session').me = me('member');
      const spendableBy = whoCanPay([
        spends(
          { id: ME_ID, name: 'Maruf' },
          cashOf(HOME_FUND, { given: '1500.00' }),
        ),
      ]);
      await render(
        <template>
          <BillForm
            @members={{members}}
            @spendableBy={{spendableBy}}
            @categories={{categories}}
            @contacts={{contacts}}
            @toPay={{owing}}
            @now={{now}}
          />
        </template>,
      );
      await select('[data-test-expense-bill]', COOK_BILL_ID);
      assert.dom('[data-test-expense-shared-part]').doesNotExist();

      await select('[data-test-expense-paid-from]', `${HOME_FUND_ID}-given`);
      assert
        .dom('[data-test-field="shared_part"]')
        .includesText('From the money given (৳)')
        .includesText(
          'Up to ৳1,500. Leave empty to use all you can. Anything above it comes from your pocket.',
        );
      await fillIn('[data-test-expense-amount]', '2500');
      if (typed) await fillIn('[data-test-expense-shared-part]', typed);
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-expense]');

      assert.deepEqual(
        sent.map(
          ({ bill_id, paid_from, fund_id, with_pocket, shared_part }) => ({
            bill_id,
            paid_from,
            fund_id,
            with_pocket,
            ...(shared_part ? { shared_part } : {}),
          }),
        ),
        [
          {
            bill_id: COOK_BILL_ID,
            paid_from: 'given',
            fund_id: HOME_FUND_ID,
            with_pocket: true,
            ...part,
          },
        ],
      );
    });
  }

  const anyFund = [
    // [the money, Paid from's value, its part's label, what is sent of it]
    ['cash held of a new fund', SOFA_ID, 'From New sofa (৳)', 'held'],
    [
      'money given from a new fund',
      `${SOFA_ID}-given`,
      'From the money given (৳)',
      'given',
    ],
  ] as const;
  for (const [money, value, label, paid_from] of anyFund) {
    test(`bills paid from ${money} name the fund`, async function (assert) {
      // GIVEN Maruf keeps New sofa, with ৳900 of it, and was given ৳600 of it
      // WHEN  he pays ৳1,000 of bills from ${money}, with a receipt
      // THEN  its part reads "${label}"; the save says whose money it was and
      //       names New sofa, with his pocket for the rest
      const sent: BillPaymentFields[] = [];
      worker.use(
        ...uploadsApi(),
        payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
      );
      this.owner.lookup('service:session').me = me('member');
      const spendableBy = whoCanPay(
        [
          spends(
            { id: ME_ID, name: 'Maruf' },
            cashOf(SOFA, { held: '900.00', given: '600.00' }),
          ),
        ],
        [GROCERY_FUND, HOME_FUND, SOFA],
      );
      await render(
        <template>
          <BillForm
            @spendableBy={{spendableBy}}
            @categories={{categories}}
            @toPay={{owing}}
          />
        </template>,
      );
      await select('[data-test-expense-bill]', COOK_BILL_ID);

      await select('[data-test-expense-paid-from]', value);
      assert.dom('[data-test-field="shared_part"]').includesText(label);
      await fillIn('[data-test-expense-amount]', '1000');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-expense]');

      assert.deepEqual(
        sent.map(({ paid_from, fund_id, with_pocket }) => ({
          paid_from,
          fund_id,
          with_pocket,
        })),
        [{ paid_from, fund_id: SOFA_ID, with_pocket: true }],
      );
    });
  }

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
      fund: HOME_FUND,
      bill_category: COOK,
      bill: COOK_BILL_REF,
      note: null,
      receipt_id: '01a1fd00-0000-7000-8000-0000000f00aa',
      status: 'confirmed',
      can_correct: true,
      spendable: spendable(cashOf(HOME_FUND, { given: '1500.00' })),
    });
    worker.use(
      ...uploadsApi(),
      correctEntryApi(() => correctionEntry({ kind: 'bill' }), sent),
      entryApi(paid),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(<template><BillForm @entry={{paid}} /></template>);

    assert.dom('[data-test-expense-bill]').hasText('Cook').isDisabled();
    assert
      .dom('[data-test-expense-paid-from]')
      .hasText('Home fund money given + pocket')
      .isDisabled();
    assert
      .dom('[data-test-expense-shared-part]')
      .hasValue('1500')
      .hasAttribute('readonly');
    assert.dom('[data-test-save-expense]').hasText('Send correction');
    await fillIn('[data-test-expense-amount]', '1700');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');
    assert
      .dom('[data-test-field="reason"] [data-test-field-error]')
      .hasText('Say why it is corrected.');
    assert.deepEqual(sent, []);
    await fillIn('[data-test-expense-reason]', 'Receipt says 1,700');
    await click('[data-test-save-expense]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.deepEqual(fields, {
      kind: 'bill',
      occurred_on: '2026-12-12',
      amount: '1700',
      paid_from: 'given',
      fund_id: HOME_FUND_ID,
      with_pocket: true,
      shared_part: '1500',
      note: null,
      paid_to_contact_id: null,
      receipt_id: RECEIPT_ID,
      reason: 'Receipt says 1,700',
    });
  });

  test('a bill sent again once its new fund has nothing left starts at my pocket', async function (assert) {
    // GIVEN Maruf's rejected cook's bill was paid from New sofa, of which he
    //       has nothing left
    // WHEN  he opens the form to fix it
    // THEN  Paid from starts at his pocket, as New sofa isn't offered
    this.owner.lookup('service:session').me = me('member');
    const rejected = entry({
      kind: 'bill',
      member: { id: ME_ID, name: 'Maruf' },
      status: 'rejected',
      pocket_part: '0.00',
      shared_part: '450.00',
      shared_from: 'held',
      fund: SOFA,
      bill: COOK_BILL_REF,
      spendable: { funds: [GROCERY_FUND, HOME_FUND, SOFA], cash: [] },
    });

    await render(
      <template>
        <BillForm @entry={{rejected}} @contacts={{contacts}} />
      </template>,
    );

    assert.dom('[data-test-expense-paid-from]').hasValue('pocket');
    assert.dom('[data-test-expense-shared-part]').doesNotExist();
  });

  test("the owner's correction of a bill paid on the spot may change its category and source", async function (assert) {
    // GIVEN Hijam's confirmed ৳300 of bulbs under Household, all from the
    //       home fund cash he holds (৳900 to spend)
    // WHEN  Rabbi (owner) corrects it to Cook, ৳200 of it from the home fund
    //       and the rest from Hijam's pocket
    // THEN  the form starts on Household and the home fund, and speaks of
    //       their pocket; the correction names the new category, source and
    //       shared part
    const sent: CorrectionFields[] = [];
    const bulbs = entry({
      kind: 'bill',
      amount: '300.00',
      pocket_part: '0.00',
      shared_part: '300.00',
      shared_from: 'held',
      fund: HOME_FUND,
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
      spendable: spendable(cashOf(HOME_FUND, { held: '900.00' })),
    });
    worker.use(
      correctEntryApi(
        () => correctionEntry({ kind: 'bill', status: 'confirmed' }),
        sent,
      ),
    );
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template>
        <BillForm
          @entry={{bulbs}}
          @categories={{categories}}
          @contacts={{contacts}}
        />
      </template>,
    );

    assert.dom('[data-test-expense-bill]').hasValue(household.id);
    assert.deepEqual(optionsOf('[data-test-expense-paid-from]'), [
      'Their pocket',
      'Grocery fund (৳0 to spend)',
      'Home fund (৳900)',
    ]);
    assert.dom('[data-test-expense-paid-from]').hasValue(HOME_FUND_ID);
    await select('[data-test-expense-bill]', cook.id);
    await fillIn('[data-test-expense-shared-part]', '200');
    await fillIn('[data-test-expense-reason]', 'Wrong bill');
    await click('[data-test-save-expense]');

    const [
      { bill_category_id, paid_from, fund_id, with_pocket, shared_part } = {},
    ] = sent as BillCorrection[];
    assert.deepEqual(
      { bill_category_id, paid_from, fund_id, with_pocket, shared_part },
      {
        bill_category_id: cook.id,
        paid_from: 'held',
        fund_id: HOME_FUND_ID,
        with_pocket: true,
        shared_part: '200',
      },
    );
  });

  test('Which bill? lists the bills to pay, earlier ones from their month, then our others, then + Another bill', async function (assert) {
    // GIVEN the cook's ৳2,500 is left this month and ৳300 from November;
    //       Internet isn't owed
    // WHEN  the form for a bill shows
    // THEN  it lists the two with what is left, then Internet, then
    //       + Another bill; not Cook twice, nor Household
    this.owner.lookup('service:session').me = me('owner');
    const owingTwo = billsToPay({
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
        <BillForm
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{owingTwo}}
          @now={{now}}
        />
      </template>,
    );

    assert.deepEqual(optionsOf('[data-test-expense-bill]'), [
      'Choose the bill',
      'Cook · ৳2,500 to pay',
      'Cook · ৳300 to pay · From November',
      'Internet',
      '+ Another bill',
    ]);
  });

  test("a member pays a bill that isn't in our bills: it asks its name and is sent under Household", async function (assert) {
    // GIVEN I am a member; a plumber isn't one of our bills
    // WHEN  I choose + Another bill, type "Door lock repair", ৳800, add the
    //       receipt and save
    // THEN  I am not asked whether to save it to our bills; one bill paid
    //       is sent under Household, saying what it was
    const sent: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(
      <template>
        <BillForm
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{owing}}
          @now={{now}}
        />
      </template>,
    );
    await select('[data-test-expense-bill]', 'another');
    assert.dom('[data-test-expense-save-bill]').doesNotExist();
    assert.dom('[data-test-expense-note]').doesNotExist();
    assert.dom('[data-test-add-line]').doesNotExist();

    await fillIn('[data-test-expense-bill-name]', 'Door lock repair');
    await fillIn('[data-test-expense-amount]', '800');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ bill_category_id, note, amount }) => ({
        bill_category_id,
        note,
        amount,
      })),
      [
        {
          bill_category_id: household.id,
          note: 'Door lock repair',
          amount: '800',
        },
      ],
    );
  });

  test("a bill that isn't in our bills and isn't paid yet is added under Household by its name", async function (assert) {
    // GIVEN I am the owner
    // WHEN  I choose + Another bill, "Door lock repair", Not paid yet, ৳800,
    //       and save
    // THEN  it has no other note to give; one bill is added under Household
    //       with its name
    const sent: BillFields[] = [];
    worker.use(addBillApi((fields) => bill({ id: fields.id }), sent));
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template>
        <BillForm
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{owing}}
          @now={{now}}
        />
      </template>,
    );
    await select('[data-test-expense-bill]', 'another');
    await fillIn('[data-test-expense-bill-name]', 'Door lock repair');
    await click('[data-test-expense-paid="no"]');
    assert.dom('[data-test-expense-note]').doesNotExist();
    await fillIn('[data-test-expense-amount]', '800');

    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ bill_category_id, note, month, amount }) => ({
        bill_category_id,
        note,
        month,
        amount,
      })),
      [
        {
          bill_category_id: household.id,
          note: 'Door lock repair',
          month: '2026-12-01',
          amount: '800',
        },
      ],
    );
  });

  test('Not paid yet with Save it to our bills sends the new bill and its amount in the one request', async function (assert) {
    // GIVEN I am the owner; "Water bill" isn't one of our bills
    // WHEN  I choose + Another bill, "Water bill", tick Save it to our
    //       bills, Prepaid, Not paid yet, ৳900, and save
    // THEN  its type is asked only once ticked, and starts at Postpaid; one
    //       POST /bills carries the new bill and the amount, with no bill
    //       category or note
    const sent: BillFields[] = [];
    worker.use(addBillApi((fields) => bill({ id: fields.id }), sent));
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template>
        <BillForm
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{owing}}
          @now={{now}}
        />
      </template>,
    );
    await select('[data-test-expense-bill]', 'another');
    await fillIn('[data-test-expense-bill-name]', 'Water bill');
    assert.dom('[data-test-expense-bill-class]').doesNotExist();
    await click('[data-test-expense-save-bill]');
    assert.dom('[data-test-expense-bill-class]').hasValue('postpaid');
    await select('[data-test-expense-bill-class]', 'prepaid');
    await click('[data-test-expense-paid="no"]');
    await fillIn('[data-test-expense-amount]', '900');

    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ id, ...fields }) => ({ ...fields, has_id: Boolean(id) })),
      [
        {
          has_id: true,
          new_bill: { name: 'Water bill', bill_class: 'prepaid' },
          month: '2026-12-01',
          amount: '900',
        },
      ],
    );
  });

  test('a member records something else by its name: it is sent under Household', async function (assert) {
    // GIVEN I am a member; the form is open on Something else
    // WHEN  I type "Locksmith", ৳800, add the receipt and save
    // THEN  I am not asked whether to save it to our bills; one bill paid
    //       is sent under Household, saying what it was
    const sent: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(
      <template>
        <BillForm @other={{true}} @categories={{categories}} @now={{now}} />
      </template>,
    );
    assert.dom('[data-test-expense-save-bill]').doesNotExist();

    await fillIn('[data-test-expense-bill-name]', 'Locksmith');
    await fillIn('[data-test-expense-amount]', '800');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ bill_category_id, note, amount }) => ({
        bill_category_id,
        note,
        amount,
      })),
      [{ bill_category_id: household.id, note: 'Locksmith', amount: '800' }],
    );
  });

  test('the owner saves something else to our bills in the same save, its type starting at Other', async function (assert) {
    // GIVEN I am the owner; the form is open on Something else
    // WHEN  I type "Eid party", tick Save it to our bills, add ৳1,500 and
    //       the receipt, and save
    // THEN  its type starts at Other; one bill paid is sent, with the new
    //       bill, and no bill category or note
    const sent: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template>
        <BillForm @other={{true}} @categories={{categories}} @now={{now}} />
      </template>,
    );
    await fillIn('[data-test-expense-bill-name]', 'Eid party');
    await click('[data-test-expense-save-bill]');
    assert.dom('[data-test-expense-bill-class]').hasValue('other');

    await fillIn('[data-test-expense-amount]', '1500');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ bill_category_id, new_bill, note, amount }) => ({
        bill_category_id,
        new_bill,
        note,
        amount,
      })),
      [
        {
          bill_category_id: undefined,
          new_bill: { name: 'Eid party', bill_class: 'other' },
          note: undefined,
          amount: '1500',
        },
      ],
    );
  });

  test("the server's refusal shows on the form, what was typed stays, and the next try sends the same id", async function (assert) {
    // GIVEN I am the owner; the server refuses a new bill called "Internet",
    //       as we already have one (409)
    // WHEN  I save it with ৳900 and a receipt, then press Save again
    // THEN  the server's words show; the name, amount and receipt stay; both
    //       tries carry the same id
    const refused = "There's already a bill called Internet.";
    const sent: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/bills', async ({ request }) => {
        sent.push((await request.json()) as BillPaymentFields);
        return HttpResponse.json(
          { success: false, message: refused, errors: [refused] },
          { status: 409 },
        );
      }),
    );
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template>
        <BillForm
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{owing}}
          @now={{now}}
        />
      </template>,
    );
    await select('[data-test-expense-bill]', 'another');
    await fillIn('[data-test-expense-bill-name]', 'Internet');
    await click('[data-test-expense-save-bill]');
    await fillIn('[data-test-expense-amount]', '900');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    await click('[data-test-save-expense]');

    assert.dom('[data-test-expense-error]').hasText(refused);
    assert.dom('[data-test-expense-bill-name]').hasValue('Internet');
    assert.dom('[data-test-expense-amount]').hasValue('900');
    assert.dom('[data-test-receipt]').hasText('receipt.png');
    await click('[data-test-save-expense]');
    assert.strictEqual(sent.length, 2);
    assert.strictEqual(sent[0]!.id, sent[1]!.id);
  });

  test('Mark paid starts on that bill, what is left of it and whom it is paid to, and pays it', async function (assert) {
    // GIVEN December owes the cook ৳1,000 more, paid to Rahima Begum; I (the
    //       owner) hold ৳3,000 of the home fund
    // WHEN  the form opens on that bill; I choose the home fund, add the
    //       receipt and save
    // THEN  it starts on the cook's bill, ৳1,000 and Rahima; one POST
    //       /entries/bills pays that bill
    const sent: BillPaymentFields[] = [];
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    const spendableBy = whoCanPay([
      spends(RABBI, cashOf(HOME_FUND, { held: '3000.00' })),
    ]);
    const left = billsToPay({ lines: [toPayLine({ amount: '1000.00' })] });
    await render(
      <template>
        <BillForm
          @bill={{COOK_BILL_ID}}
          @members={{members}}
          @spendableBy={{spendableBy}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{left}}
          @now={{now}}
        />
      </template>,
    );

    assert.dom('[data-test-expense-bill]').hasValue(COOK_BILL_ID);
    assert.dom('[data-test-expense-amount]').hasValue('1000');
    assert.dom('[data-test-expense-paid-to]').hasValue(paidToRahima.id);
    await select('[data-test-expense-paid-from]', HOME_FUND_ID);
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ id, ...fields }) => ({ ...fields, has_id: Boolean(id) })),
      [
        {
          has_id: true,
          bill_id: COOK_BILL_ID,
          occurred_on: '2026-12-12',
          amount: '1000',
          paid_from: 'held',
          fund_id: HOME_FUND_ID,
          with_pocket: true,
          paid_to_contact_id: paidToRahima.id,
          receipt_id: RECEIPT_ID,
        },
      ],
    );
  });

  test('Mark paid on an Estimated line asks the actual amount, adds the bill for its month, then pays it', async function (assert) {
    // GIVEN November's Landlord rent is worked out at ৳15,645, Estimated
    // WHEN  the form opens on it; I (the owner) type the actual ৳15,800, add
    //       the receipt and save
    // THEN  the amount starts empty, saying what was estimated; POST /bills
    //       adds Landlord rent for November at 15800, then POST
    //       /entries/bills pays that bill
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
      addBillApi(
        (fields) => bill({ id: fields.id, bill_category: rent }),
        added,
      ),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), paid),
    );
    this.owner.lookup('service:session').me = me('owner');
    const estimated = toPayLine({
      bill_id: null,
      bill_category: rent,
      month: '2026-11-01',
      due_on: null,
      note: null,
      paid_to: null,
      amount: '15645.00',
      estimated: true,
    });
    const rentDue = billsToPay({
      earlier: [{ month: '2026-11-01', lines: [estimated] }],
    });
    const chosen = lineId(estimated);
    await render(
      <template>
        <BillForm
          @bill={{chosen}}
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{rentDue}}
          @now={{now}}
        />
      </template>,
    );
    assert
      .dom('[data-test-expense-bill] option:checked')
      .hasText('Landlord rent · Estimated ৳15,645 · From November');
    assert.dom('[data-test-expense-amount]').hasValue('');
    assert
      .dom('[data-test-field="amount"]')
      .includesText('Estimated ৳15,645. Enter what was really paid.');

    await fillIn('[data-test-expense-amount]', '15800');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      added.map(({ bill_category_id, month, amount }) => ({
        bill_category_id,
        month,
        amount,
      })),
      [{ bill_category_id: rent.id, month: '2026-11-01', amount: '15800' }],
    );
    assert.deepEqual(
      paid.map(({ bill_id, amount }) => ({ bill_id, amount })),
      [{ bill_id: added[0]?.id, amount: '15800' }],
    );
  });

  test('a refused payment of an Estimated line is sent again without adding its bill twice', async function (assert) {
    // GIVEN the Estimated Landlord rent was marked paid: its bill was added,
    //       but the payment was refused
    // WHEN  I (the owner) press Save again
    // THEN  only the payment is sent again, for the bill already added
    const added: BillFields[] = [];
    const paid: BillPaymentFields[] = [];
    let refuses = true;
    worker.use(
      ...uploadsApi(),
      addBillApi((fields) => bill({ id: fields.id }), added),
      http.post('*/api/v1/entries/bills', async ({ request }) => {
        paid.push((await request.json()) as BillPaymentFields);
        if (!refuses) {
          const saved = entry({ id: paid[0]?.id, kind: 'bill' });
          const data = { funds: null, spent: null };
          return HttpResponse.json(
            { success: true, data: { ...data, ...saved } },
            { status: 201 },
          );
        }
        refuses = false;
        const message = 'Not enough cash in the home fund.';
        return HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 409 },
        );
      }),
    );
    this.owner.lookup('service:session').me = me('owner');
    const estimated = toPayLine({
      bill_id: null,
      name: 'Landlord rent',
      amount: '15645.00',
      estimated: true,
    });
    const rentDue = billsToPay({ lines: [estimated] });
    const chosen = lineId(estimated);
    await render(
      <template>
        <BillForm
          @bill={{chosen}}
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{rentDue}}
          @now={{now}}
        />
      </template>,
    );
    await fillIn('[data-test-expense-amount]', '15800');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');
    assert
      .dom('[data-test-expense-error]')
      .hasText('Not enough cash in the home fund.');

    await click('[data-test-save-expense]');

    assert.strictEqual(added.length, 1, 'the bill is added once');
    assert.deepEqual(
      paid.map(({ id, bill_id }) => ({ id, bill_id })),
      [0, 1].map(() => ({ id: paid[0]!.id, bill_id: added[0]!.id })),
    );
  });

  const starts = [
    // [the case, the money given for bills, what Paid from starts at]
    ['while some is left', '1500.00', `${HOME_FUND_ID}-given`],
    ['with none left', '0.00', 'pocket'],
  ] as const;
  for (const [name, given, source] of starts) {
    test(`opened from money given for a bill, Paid from starts there (${name})`, async function (assert) {
      // GIVEN I (a member) have ৳${given} left of money given for bills
      // WHEN  the form opens from it, on the cook's bill
      // THEN  Paid from starts at "${source}"; the money given's part is
      //       asked for only when it starts there
      this.owner.lookup('service:session').me = me('member');
      const mine = whoCanPay([spends(RABBI, cashOf(HOME_FUND, { given }))]);

      await render(
        <template>
          <BillForm
            @bill={{COOK_BILL_ID}}
            @from="home-given"
            @spendableBy={{mine}}
            @categories={{categories}}
            @contacts={{contacts}}
            @toPay={{owing}}
            @now={{now}}
          />
        </template>,
      );

      assert.dom('[data-test-expense-paid-from]').hasValue(source);
      assert
        .dom('[data-test-expense-shared-part]')
        .exists({ count: source === 'pocket' ? 0 : 1 });
    });
  }

  const internetId = internet.id;
  const asked = [
    // [what the money was given for, the bill chosen, the name filled in]
    ['a bill to pay', 'Cook', COOK_BILL_ID, null],
    ['one of our bills', 'Internet', internetId, null],
    ["a bill that isn't in our bills", 'Plumber', 'another', 'Plumber'],
  ] as const;
  for (const [what, name, choice, typed] of asked) {
    test(`opened on money given for ${name}, it pays ${what}`, async function (assert) {
      // GIVEN December owes the cook ৳2,500; Internet is one of our bills;
      //       Plumber is not
      // WHEN  the form opens on money given for "${name}"
      // THEN  Which bill? is on ${what}, with its name filled in only when
      //       it is another bill
      this.owner.lookup('service:session').me = me('member');

      await render(
        <template>
          <BillForm
            @name={{name}}
            @from="home-given"
            @members={{members}}
            @categories={{categories}}
            @contacts={{contacts}}
            @toPay={{owing}}
            @now={{now}}
          />
        </template>,
      );

      assert.dom('[data-test-expense-bill]').hasValue(choice);
      const names = findAll('[data-test-expense-bill-name]').map(
        (each) => (each as HTMLInputElement).value,
      );
      assert.deepEqual(names, typed ? [typed] : []);
    });
  }

  test('No one named on a bill with a usual contact is sent as no one', async function (assert) {
    // GIVEN the cook is usually paid to Rahima Begum
    // WHEN  the owner pays the cook, chooses No one named, and saves
    // THEN  the save says no one, so her name isn't put back
    const sent: BillPaymentFields[] = [];
    const nothingOwed = billsToPay();
    worker.use(
      ...uploadsApi(),
      payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template>
        <BillForm
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{nothingOwed}}
          @now={{now}}
        />
      </template>,
    );
    await select('[data-test-expense-bill]', cook.id);
    await fillIn('[data-test-expense-amount]', '2500');
    await select('[data-test-expense-paid-to]', '');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ paid_to_contact_id }) => paid_to_contact_id),
      [null],
    );
  });

  test('Not paid yet asks whom the bill is owed to, starting with its usual contact, and sends them', async function (assert) {
    // GIVEN the cook is usually paid to Rahima Begum
    // WHEN  the owner adds the cook's bill as Not paid yet, owed to
    //       + Someone new, Selina, with no phone
    // THEN  Paid to started with Rahima; the bill is sent with Selina
    const sent: BillFields[] = [];
    const nothingOwed = billsToPay();
    worker.use(addBillApi((fields) => bill({ id: fields.id }), sent));
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template>
        <BillForm
          @members={{members}}
          @categories={{categories}}
          @contacts={{contacts}}
          @toPay={{nothingOwed}}
          @now={{now}}
        />
      </template>,
    );
    await select('[data-test-expense-bill]', cook.id);
    await click('[data-test-expense-paid="no"]');
    assert.dom('[data-test-expense-paid-to]').hasValue(paidToRahima.id);
    await fillIn('[data-test-expense-amount]', '2500');
    await select('[data-test-expense-paid-to]', 'new');
    await fillIn('[data-test-expense-paid-to-name]', 'Selina');

    await click('[data-test-save-expense]');

    assert.deepEqual(
      sent.map(({ new_paid_to, paid_to_contact_id }) => [
        new_paid_to,
        paid_to_contact_id,
      ]),
      [[{ name: 'Selina' }, undefined]],
    );
  });
});
