import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, findAll, render, select } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  billCategoriesApi,
  billCategory,
  household,
  landlordRent,
} from 'colivo-web/tests/helpers/bill-categories';
import { billsToPayApi } from 'colivo-web/tests/helpers/bills';
import { contactsApi } from 'colivo-web/tests/helpers/contacts';
import { spendableApi, spends } from 'colivo-web/tests/helpers/entries';
import { owner } from 'colivo-web/tests/helpers/members';
import AddExpenseDialog from 'colivo-web/components/expenses/add-expense-dialog';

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
      //       no bill; a bill asks which one, then what it was and whom it
      //       was paid to; Household isn't among the bills; something else
      //       asks what it was, and has no bill or whom it was paid to
      worker.use(
        ...billCategoriesApi([internet, household, landlordRent]),
        ...contactsApi([]),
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
        'Paid to',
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
      ]);
      assert.dom('[data-test-expense-paid]').doesNotExist();
    });

    test('it points to Move money for money given to someone at home', async function (assert) {
      // GIVEN Rabbi (owner) opens Add expense
      // WHEN  the form shows
      // THEN  it says rent or money given to someone at home is recorded on
      //       Funds, with a link that opens Move money there
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      worker.use(
        ...billCategoriesApi([internet]),
        ...contactsApi([]),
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
      const mine = spends(owner, {
        grocery_fund: '2000.00',
        home_fund: '5000.00',
      });
      worker.use(
        ...billCategoriesApi([internet]),
        ...contactsApi([]),
        billsToPayApi(),
        spendableApi([mine]),
      );
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      await render(
        <template>
          <AddExpenseDialog
            @kind="groceries"
            @from="grocery_fund"
            @onClose={{noop}}
            @onSaved={{noop}}
            @onAdded={{noop}}
          />
        </template>,
      );
      assert.dom('[data-test-groceries-paid-from]').hasValue('grocery_fund');

      await click('[data-test-expense-for="bill"]');

      assert.dom('[data-test-expense-paid-from]').hasValue('pocket');
    });

    test("when A bill can't be read it says so, and Groceries can still be used", async function (assert) {
      // GIVEN Rabbi (owner) has Add expense open, and the contacts can't be
      //       read
      // WHEN  he chooses A bill, then Groceries
      // THEN  A bill says it couldn't be loaded, with Try again; the
      //       groceries form shows
      worker.use(
        http.get('*/api/v1/contacts', () =>
          HttpResponse.json(
            { success: false, message: 'Failed', errors: ['Failed'] },
            { status: 500 },
          ),
        ),
        ...billCategoriesApi([internet]),
        billsToPayApi(),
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
      await click('[data-test-expense-for="groceries"]');

      assert.dom('[data-test-load-error]').doesNotExist();
      assert.dom('[data-test-add-groceries]').exists();
    });
  },
);
