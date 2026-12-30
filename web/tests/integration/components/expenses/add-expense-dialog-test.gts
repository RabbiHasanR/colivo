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
import {
  GROCERY_FUND_ID,
  HOME_FUND,
  GROCERY_FUND,
} from 'colivo-web/tests/helpers/funds';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  billCategory,
  household,
  landlordRent,
} from 'colivo-web/tests/helpers/bill-categories';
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
import { choicesApi } from 'colivo-web/tests/helpers/choices';
import { speedNet } from 'colivo-web/tests/helpers/contacts';
import {
  cashOf,
  type GroceryFields,
  entry,
  saveGroceriesApi,
  spendableApi,
  spends,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { owner } from 'colivo-web/tests/helpers/members';
import AddExpenseDialog from 'colivo-web/components/expenses/add-expense-dialog';
import { lineId } from 'colivo-web/utils/bills';

const internet = billCategory({
  id: '01a1fd00-0000-7000-8000-0000000000d2',
  name: 'Internet',
  bill_class: 'prepaid',
});

/** The labels of the fields on screen, in order; not the choices' words. */
const fields = () =>
  findAll('[data-test-add-expense-dialog] label[for]').map((label) =>
    label.textContent?.trim(),
  );

const noop = () => {};

module(
  'Integration | Component | expenses/add-expense-dialog',
  function (hooks) {
    setupRenderingTest(hooks);
    setupMsw(hooks);

    test('each choice of What was it for? shows only its own fields', async function (assert) {
      // GIVEN our bills are Internet, Household and Landlord rent; Rabbi
      //       (owner) opens Add expense
      // WHEN  he looks at Groceries, then A bill, choosing Internet, then
      //       Household things, then Something else
      // THEN  groceries and household things ask what was bought and have
      //       no bill; a bill asks which one, then what it was; Household
      //       isn't among the bills; something else asks what it was, and
      //       has no bill; each asks whom it was paid to, a bill once chosen
      worker.use(
        choicesApi([internet, household, landlordRent]),
        billsToPayApi(),
        spendableApi([spends(owner)]),
      );
      this.owner.lookup('service:session').me = me('owner');
      await render(
        <template>
          <AddExpenseDialog
            @kind="groceries"
            @onClose={{noop}}
            @onSaved={{noop}}
            @onAdded={{noop}}
          />
        </template>,
      );

      const bought = [
        'What did you buy?',
        'Amount (৳)',
        'Date',
        'Who paid?',
        'Paid from',
        'Paid to (optional)',
      ];
      assert.deepEqual(fields(), bought);
      await click('[data-test-expense-for="bill"]');
      assert.deepEqual(fields(), [
        'Which bill?',
        'Amount (৳)',
        'Date',
        'Who paid?',
        'Paid from',
      ]);
      assert.deepEqual(
        findAll('[data-test-expense-bill] option').map((each) =>
          each.textContent?.trim(),
        ),
        ['Choose the bill', 'Internet', 'Landlord rent', '+ Another bill'],
      );
      await select('[data-test-expense-bill]', internet.id);
      assert.deepEqual(fields(), [
        'Which bill?',
        'What was it? (optional)',
        'Amount (৳)',
        'Date',
        'Who paid?',
        'Paid from',
        'Paid to (optional)',
      ]);
      await click('[data-test-expense-for="household"]');
      assert.deepEqual(fields(), bought);
      await click('[data-test-expense-for="other"]');
      assert.deepEqual(fields(), [
        'What was it?',
        'Amount (৳)',
        'Date',
        'Who paid?',
        'Paid from',
        'Paid to (optional)',
      ]);
      assert.dom('[data-test-expense-paid]').doesNotExist();
    });

    for (const [kind, form] of [
      ['groceries', 'groceries'],
      ['bill', 'expense'],
      ['household', 'expense'],
      ['other', 'expense'],
    ] as const) {
      test(`each choice can say whom it was paid to, and sends it (${kind})`, async function (assert) {
        // GIVEN SpeedNet is one of the contacts; Rabbi (owner) has Add
        //       expense open on this choice
        // WHEN  he picks SpeedNet as Paid to, adds the amount and a receipt,
        //       and saves
        // THEN  Paid to started at No one named; the save says SpeedNet
        const sent: Array<GroceryFields | BillPaymentFields> = [];
        worker.use(
          ...uploadsApi(),
          choicesApi([internet, household], [speedNet]),
          billsToPayApi(),
          spendableApi([spends(owner)]),
          saveGroceriesApi((fields) => {
            sent.push(fields);
            return entry({ id: fields.id });
          }),
          payBillApi((fields) => {
            sent.push(fields);
            return entry({ id: fields.id, kind: 'bill' });
          }),
        );
        (this.owner as unknown as { setupRouter(): void }).setupRouter();
        this.owner.lookup('service:session').me = me('owner', { id: owner.id });
        await render(
          <template>
            <AddExpenseDialog
              @kind={{kind}}
              @onClose={{noop}}
              @onSaved={{noop}}
              @onAdded={{noop}}
            />
          </template>,
        );
        if (kind === 'bill') {
          await select('[data-test-expense-bill]', internet.id);
        }

        assert.dom('[data-test-expense-paid-to]').hasValue('');
        await select('[data-test-expense-paid-to]', speedNet.id);
        await fillIn(`[data-test-${form}-amount]`, '450');
        await triggerEvent('[data-test-receipt] input', 'change', {
          files: [pngFile('receipt.png')],
        });
        await click(
          kind === 'groceries'
            ? '[data-test-save-groceries]'
            : '[data-test-save-expense]',
        );

        assert.deepEqual(
          sent.map(({ paid_to_contact_id }) => paid_to_contact_id),
          [speedNet.id],
        );
      });
    }

    test('it points to Move money for money given to someone at home', async function (assert) {
      // GIVEN Rabbi (owner) opens Add expense
      // WHEN  the form shows
      // THEN  it says rent or money given to someone at home is recorded on
      //       Funds, with a link that opens Move money there
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      worker.use(
        choicesApi([internet]),
        billsToPayApi(),
        spendableApi([spends(owner)]),
      );
      this.owner.lookup('service:session').me = me('owner');

      await render(
        <template>
          <AddExpenseDialog
            @kind="groceries"
            @onClose={{noop}}
            @onSaved={{noop}}
            @onAdded={{noop}}
          />
        </template>,
      );

      assert
        .dom('[data-test-expense-use-funds]')
        .hasText('Gave rent or money to someone at home? Use Funds ›');
      assert
        .dom('[data-test-expense-use-funds] a')
        .hasAttribute('href', '/funds?move=put');
    });

    test('opened from money I hold, it starts there; another choice starts at the pocket', async function (assert) {
      // GIVEN Rabbi (owner) holds ৳2,000 of the grocery fund and ৳5,000 of
      //       the home fund
      // WHEN  Add expense opens on groceries from the grocery fund; then he
      //       chooses A bill
      // THEN  groceries' Paid from is the grocery fund; the bill's is his
      //       pocket
      const mine = spends(
        owner,
        cashOf(GROCERY_FUND, { held: '2000.00' }),
        cashOf(HOME_FUND, { held: '5000.00' }),
      );
      worker.use(choicesApi([internet]), billsToPayApi(), spendableApi([mine]));
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      await render(
        <template>
          <AddExpenseDialog
            @kind="groceries"
            @from="grocery"
            @onClose={{noop}}
            @onSaved={{noop}}
            @onAdded={{noop}}
          />
        </template>,
      );
      assert.dom('[data-test-groceries-paid-from]').hasValue(GROCERY_FUND_ID);

      await click('[data-test-expense-for="bill"]');

      assert.dom('[data-test-expense-paid-from]').hasValue('pocket');
    });

    test("when the bills to pay can't be read A bill says so, and Household things can still be used", async function (assert) {
      // GIVEN Rabbi (owner) has Add expense open, and the bills to pay can't
      //       be read
      // WHEN  he chooses A bill, then Household things
      // THEN  A bill says it couldn't be loaded, with Try again; the form
      //       for household things shows
      worker.use(
        choicesApi([internet, household]),
        http.get('*/api/v1/bills/to-pay', () =>
          HttpResponse.json(
            { success: false, message: 'Failed', errors: ['Failed'] },
            { status: 500 },
          ),
        ),
        spendableApi([spends(owner)]),
      );
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      this.owner.lookup('service:session').me = me('owner');
      await render(
        <template>
          <AddExpenseDialog
            @kind="groceries"
            @onClose={{noop}}
            @onSaved={{noop}}
            @onAdded={{noop}}
          />
        </template>,
      );

      await click('[data-test-expense-for="bill"]');
      assert.dom('[data-test-load-error] h2').hasText('A bill');
      assert.dom('[data-test-try-again]').exists();
      await click('[data-test-expense-for="household"]');

      assert.dom('[data-test-load-error]').doesNotExist();
      assert.dom('[data-test-expense-note]').exists();
    });

    /** A save the API refuses, saying `message`. */
    const refused = (message: string) =>
      HttpResponse.json(
        { success: false, message, errors: [message] },
        { status: 400 },
      );

    test('refused as someone else paid the bill, the form keeps what it had and no longer offers the bill', async function (assert) {
      // GIVEN the cook's ৳2,500 is to pay; Rabbi (owner) has it chosen, with
      //       a receipt, and Hijam pays it meanwhile
      // WHEN  he saves
      // THEN  the refusal shows; the amount and the receipt stay; the bill
      //       is no longer in Which bill?, and none is chosen
      const message = "Can't pay more than is left of this bill.";
      worker.use(
        ...uploadsApi(),
        choicesApi([internet]),
        billsToPayApi(billsToPay({ lines: [toPayLine()], total: '2500.00' })),
        spendableApi([spends(owner)]),
        http.post('*/api/v1/entries/bills', () => {
          worker.use(billsToPayApi());
          return refused(message);
        }),
      );
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      await render(
        <template>
          <AddExpenseDialog
            @kind="bill"
            @bill={{COOK_BILL_ID}}
            @onClose={{noop}}
            @onSaved={{noop}}
            @onAdded={{noop}}
          />
        </template>,
      );
      assert.dom('[data-test-expense-bill]').hasValue(COOK_BILL_ID);
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });

      await click('[data-test-save-expense]');

      assert.dom('[data-test-expense-error]').hasText(message);
      assert.dom('[data-test-expense-amount]').hasValue('2500');
      assert.dom('[data-test-receipt]').includesText('receipt.png');
      assert.dom(`option[value="${COOK_BILL_ID}"]`).doesNotExist();
      assert.dom('[data-test-expense-bill]').hasValue('');
    });

    for (const [what, from, startsAt, left, paidFrom, label] of [
      [
        'some of the fund is left',
        'grocery',
        GROCERY_FUND_ID,
        [cashOf(GROCERY_FUND, { held: '500.00' })],
        GROCERY_FUND_ID,
        '৳500',
      ],
      [
        'none of the money given is left',
        'grocery-given',
        `${GROCERY_FUND_ID}-given`,
        [],
        'pocket',
        'pocket',
      ],
    ] as const) {
      test(`refused as the money was spent meanwhile, what was typed stays and Paid from says what is left (${what})`, async function (assert) {
        // GIVEN Rabbi (owner) had ৳2,000 of the grocery fund and ৳2,000
        //       given to him, and typed ৳1,500 of fish from one of them; it
        //       is spent meanwhile
        // WHEN  he saves
        // THEN  the refusal shows; the fish and ৳1,500 stay; Paid from says
        //       what is left, or is his pocket when it is no longer offered
        const message = "Can't save: not enough money.";
        const had = cashOf(GROCERY_FUND, {
          held: '2000.00',
          given: '2000.00',
        });
        worker.use(
          ...uploadsApi(),
          choicesApi([]),
          spendableApi([spends(owner, had)]),
          http.post('*/api/v1/entries/groceries', () => {
            worker.use(spendableApi([spends(owner, ...left)]));
            return refused(message);
          }),
        );
        (this.owner as unknown as { setupRouter(): void }).setupRouter();
        this.owner.lookup('service:session').me = me('owner', { id: owner.id });
        await render(
          <template>
            <AddExpenseDialog
              @kind="groceries"
              @from={{from}}
              @onClose={{noop}}
              @onSaved={{noop}}
              @onAdded={{noop}}
            />
          </template>,
        );
        assert.dom('[data-test-groceries-paid-from]').hasValue(startsAt);
        await fillIn('[data-test-groceries-items]', 'Fish');
        await fillIn('[data-test-groceries-amount]', '1500');
        await triggerEvent('[data-test-receipt] input', 'change', {
          files: [pngFile('receipt.png')],
        });

        await click('[data-test-save-groceries]');

        assert.dom('[data-test-add-groceries]').includesText(message);
        assert.dom('[data-test-groceries-items]').hasValue('Fish');
        assert.dom('[data-test-groceries-amount]').hasValue('1500');
        assert.dom('[data-test-groceries-paid-from]').hasValue(paidFrom);
        assert
          .dom(`[data-test-groceries-paid-from] option[value="${paidFrom}"]`)
          .includesText(label);
        // What the next save would send is what the form shows.
        assert
          .dom('[data-test-groceries-shared-part]')
          .exists({ count: paidFrom === 'pocket' ? 0 : 1 });
      });
    }

    test('an Estimated line whose payment is refused stays chosen, as the bill it became', async function (assert) {
      // GIVEN Rabbi (owner) marks Gas paid, Estimated ৳1,080, at ৳1,000 from
      //       the home fund; its bill is added, then its payment refused, as
      //       the money was spent meanwhile
      // WHEN  he saves again
      // THEN  the bill chosen is the one added; the payment is toward it,
      //       and no second bill is added
      const gas = toPayLine({
        bill_id: null,
        name: 'Gas',
        amount: '1080.00',
        estimated: true,
      });
      const added: BillFields[] = [];
      const paid: BillPaymentFields[] = [];
      worker.use(
        ...uploadsApi(),
        choicesApi([internet]),
        billsToPayApi(billsToPay({ lines: [gas], total: '1080.00' })),
        spendableApi([spends(owner, cashOf(HOME_FUND, { held: '2000.00' }))]),
        addBillApi((fields) => {
          const now = { ...gas, bill_id: fields.id, estimated: false };
          worker.use(billsToPayApi(billsToPay({ lines: [now] })));
          return bill({ id: fields.id, name: 'Gas' });
        }, added),
        http.post(
          '*/api/v1/entries/bills',
          () => refused("Can't save: not enough money."),
          { once: true },
        ),
        payBillApi((fields) => entry({ id: fields.id, kind: 'bill' }), paid),
      );
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      await render(
        <template>
          <AddExpenseDialog
            @kind="bill"
            @bill={{lineId gas}}
            @onClose={{noop}}
            @onSaved={{noop}}
            @onAdded={{noop}}
          />
        </template>,
      );
      await fillIn('[data-test-expense-amount]', '1000');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-expense]');
      assert.dom('[data-test-expense-error]').exists();
      assert.dom('[data-test-expense-bill]').hasValue(added[0]!.id);

      await click('[data-test-save-expense]');

      assert.strictEqual(added.length, 1);
      assert.deepEqual(
        paid.map(({ bill_id, amount }) => ({ bill_id, amount })),
        [{ bill_id: added[0]!.id, amount: '1000' }],
      );
    });
  },
);
