import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import type { TOC } from '@ember/component/template-only';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  billCategory,
  household,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  type BillPaymentFields,
  billsToPay,
  payBillApi,
} from 'colivo-web/tests/helpers/bills';
import {
  type GroceryFields,
  type WhoCanPay,
  HIJAM,
  MARUF,
  ME_ID,
  cashOf,
  saveGroceriesApi,
  spends,
  whoCanPay,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  GROCERY_FUND,
  GROCERY_FUND_ID,
  HOME_FUND,
} from 'colivo-web/tests/helpers/funds';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { fish } from 'colivo-web/tests/helpers/parts';
import AddGroceries from 'colivo-web/components/expenses/add-groceries';
import BillForm from 'colivo-web/components/expenses/bill-form';

const RABBI = { id: ME_ID, name: 'Rabbi Hasan' };
/** Rabbi (me) holds ৳100 of the grocery fund, and Hijam ৳80 of it. */
const canPay = whoCanPay([
  spends(HIJAM, cashOf(GROCERY_FUND, { held: '80.00' })),
  spends(MARUF),
  spends(
    RABBI,
    cashOf(GROCERY_FUND, { held: '100.00' }),
    cashOf(HOME_FUND, { given: '60.00' }),
  ),
]);
const categories = [billCategory({ paid_to: null }), household];
const nothingOwed = billsToPay();

type Form = TOC<{ Args: { spendableBy: WhoCanPay } }>;
const Groceries: Form = <template>
  <AddGroceries
    @members={{@spendableBy.members}}
    @spendableBy={{@spendableBy}}
  />
</template>;
const Bulbs: Form = <template>
  <BillForm
    @household={{true}}
    @members={{@spendableBy.members}}
    @spendableBy={{@spendableBy}}
    @categories={{categories}}
    @toPay={{nothingOwed}}
  />
</template>;

/** Each form that adds an expense, with the names of its fields. */
const forms = [
  {
    name: 'groceries',
    Component: Groceries,
    what: '[data-test-groceries-items]',
    amount: '[data-test-groceries-amount]',
    payer: '[data-test-groceries-bought-by]',
    source: '[data-test-groceries-paid-from]',
    shared: '[data-test-groceries-shared-part]',
    save: '[data-test-save-groceries]',
  },
  {
    name: 'a bill',
    Component: Bulbs,
    what: '[data-test-expense-note]',
    amount: '[data-test-expense-amount]',
    payer: '[data-test-expense-who-paid]',
    source: '[data-test-expense-paid-from]',
    shared: '[data-test-expense-shared-part]',
    save: '[data-test-save-expense]',
  },
];

module('Integration | Component | expenses/payer-parts', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  const texts = (selector: string) =>
    findAll(selector).map((each) =>
      each.textContent?.replace(/\s+/g, ' ').trim(),
    );
  const chosen = (selector: string) =>
    findAll(selector).map((each) => (each as HTMLSelectElement).value);
  const inPart = (index: number, field: string) =>
    `[data-test-part="${index}"] [data-test-part-${field}]`;
  /** The rows as [who, from where, amount]. */
  const rows = () => {
    const members = chosen('[data-test-part-member]');
    const sources = chosen('[data-test-part-source]');
    const amounts = chosen('[data-test-part-amount]');
    return members.map((member, index) => [
      member,
      sources[index],
      amounts[index],
    ]);
  };

  for (const form of forms) {
    test(`+ Add another part turns the payer into rows, from what was typed (${form.name})`, async function (assert) {
      // GIVEN I am the owner and typed ৳150 of ${form.name}, ৳90 of it from
      //       the grocery fund's cash I hold, the rest from my pocket
      // WHEN  I press + Add another part, make my pocket's part ৳20 and press
      //       it again
      // THEN  Who paid and Paid from become rows: the fund's ৳90, my pocket's
      //       ৳60, then someone else's pocket with nothing yet; the next one
      //       starts at the ৳40 still to add
      this.owner.lookup('service:session').me = me('owner');
      const { Component } = form;
      await render(<template><Component @spendableBy={{canPay}} /></template>);
      await fillIn(form.amount, '150');
      await select(form.source, GROCERY_FUND_ID);
      await fillIn(form.shared, '90');

      await click('[data-test-add-part]');

      assert.dom(form.payer).doesNotExist();
      assert.dom(form.source).doesNotExist();
      assert.dom(form.shared).doesNotExist();
      assert.deepEqual(rows(), [
        [ME_ID, GROCERY_FUND_ID, '90'],
        [ME_ID, 'pocket', '60'],
        [HIJAM.id, 'pocket', ''],
      ]);

      await fillIn(inPart(1, 'amount'), '20');
      await click('[data-test-add-part]');

      assert.deepEqual(rows().at(-1), [MARUF.id, 'pocket', '40']);
    });
  }

  for (const form of forms) {
    test(`✕ takes a part away, and with one left the form has one payer again (${form.name})`, async function (assert) {
      // GIVEN I am the owner and typed ৳150 of ${form.name} in two parts:
      //       ৳100 from my pocket, ৳50 from the grocery fund's cash Hijam holds
      // WHEN  I press ✕ on mine and save, with a receipt
      // THEN  Who paid says Hijam and Paid from the grocery fund, with its
      //       ৳50; one payer is sent, and no parts
      const sent: Array<GroceryFields | BillPaymentFields> = [];
      worker.use(
        ...uploadsApi(),
        saveGroceriesApi(({ id }) => fish({ id }), sent),
        payBillApi(({ id }) => fish({ id }), sent),
      );
      this.owner.lookup('service:session').me = me('owner');
      const { Component } = form;
      await render(<template><Component @spendableBy={{canPay}} /></template>);
      await fillIn(form.what, 'Fish');
      await fillIn(form.amount, '150');
      await click('[data-test-add-part]');
      await fillIn(inPart(0, 'amount'), '100');
      await select(inPart(1, 'source'), GROCERY_FUND_ID);
      await fillIn(inPart(1, 'amount'), '50');

      await click('[data-test-part="0"] [data-test-remove-part]');

      assert.dom('[data-test-part]').doesNotExist();
      assert.dom(form.payer).hasValue(HIJAM.id);
      assert.dom(form.source).hasValue(GROCERY_FUND_ID);
      assert.dom(form.shared).hasValue('50');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click(form.save);
      const [saved] = sent;
      assert.deepEqual(
        [saved?.member_id, saved?.fund_id, saved?.shared_part, saved?.parts],
        [HIJAM.id, GROCERY_FUND_ID, '50', undefined],
      );
    });
  }

  test('a bill not paid yet offers no parts', async function (assert) {
    // GIVEN I am the owner, adding a bill in two parts
    // WHEN  I say it isn't paid yet
    // THEN  there are no rows, and no + Add another part
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template>
        <BillForm
          @members={{canPay.members}}
          @spendableBy={{canPay}}
          @categories={{categories}}
          @toPay={{nothingOwed}}
        />
      </template>,
    );
    await click('[data-test-add-part]');
    assert.dom('[data-test-part]').exists({ count: 2 });

    await click('[data-test-expense-paid="no"] input');

    assert.dom('[data-test-part]').doesNotExist();
    assert.dom('[data-test-add-part]').doesNotExist();
  });

  test('with 10 parts no more can be added', async function (assert) {
    // GIVEN I am adding groceries in 9 parts
    // WHEN  I add the tenth
    // THEN  + Add another part is gone; it is back once one is taken away
    this.owner.lookup('service:session').me = me('owner');
    await render(<template><Groceries @spendableBy={{canPay}} /></template>);
    for (let parts = 1; parts < 9; parts += 1) {
      await click('[data-test-add-part]');
    }
    assert.dom('[data-test-part]').exists({ count: 9 });

    await click('[data-test-add-part]');

    assert.dom('[data-test-part]').exists({ count: 10 });
    assert.dom('[data-test-add-part]').doesNotExist();
    await click('[data-test-part="9"] [data-test-remove-part]');
    assert.dom('[data-test-add-part]').exists();
  });

  const sums: Array<[string, string, string, string, boolean]> = [
    // [what, the total, the second part (the first is ৳100), the words, save?]
    ['under', '150', '', '৳100 of ৳150 · ৳50 still to add', false],
    ['equal', '150', '50', '৳150 of ৳150 ✓', true],
    ['over', '150', '70.50', '৳170.50 of ৳150 · ৳20.50 too much', false],
    [
      'equal, one part empty',
      '100',
      '',
      '৳100 of ৳100 · every part needs an amount',
      false,
    ],
    ['no total', '', '50', 'Type the whole amount too.', false],
  ];
  for (const [what, total, second, words, saves] of sums) {
    test(`the parts say how they add up, and Save waits until they do (${what})`, async function (assert) {
      // GIVEN groceries of "${total}" in two parts, the first ৳100
      // WHEN  the second is "${second}"
      // THEN  it reads "${words}"; Save ${saves ? 'can' : "can't"} be pressed
      this.owner.lookup('service:session').me = me('owner');
      await render(<template><Groceries @spendableBy={{canPay}} /></template>);
      await fillIn('[data-test-groceries-amount]', total);
      await click('[data-test-add-part]');
      await fillIn(inPart(0, 'amount'), '100');

      await fillIn(inPart(1, 'amount'), second);

      assert.dom('[data-test-parts-sum]').hasText(words);
      const save = assert.dom('[data-test-save-groceries]');
      if (saves) save.isEnabled();
      else save.isDisabled();
    });
  }

  const everything = ['Grocery fund (৳80)', 'Home fund (৳0 to spend)'];
  const roles = [
    ['member', ['Their pocket']],
    ['owner', ['Their pocket', ...everything]],
  ] as const;
  for (const [role, theirs] of roles) {
    test(`a part comes from anything of mine, and of another's ${role === 'owner' ? 'too' : 'only the pocket'} (${role})`, async function (assert) {
      // GIVEN I (the ${role}) hold ৳100 of the grocery fund and was given ৳60
      //       of the home fund; Hijam holds ৳80 of the grocery fund
      // WHEN  I add a part, which is Hijam's
      // THEN  mine offers my pocket, that fund and the money given; Hijam's
      //       offers ${theirs.join(', ')}
      this.owner.lookup('service:session').me = me(role);
      await render(<template><Groceries @spendableBy={{canPay}} /></template>);

      await click('[data-test-add-part]');

      assert.deepEqual(texts(`${inPart(0, 'source')} option`), [
        'My pocket',
        'Grocery fund (৳100)',
        'Home fund (৳0 to spend)',
        'Home fund money given (৳60)',
      ]);
      assert.deepEqual(texts(`${inPart(1, 'source')} option`), [...theirs]);
    });
  }
});
