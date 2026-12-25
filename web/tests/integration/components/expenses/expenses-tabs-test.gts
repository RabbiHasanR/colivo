import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import ExpensesTabs from 'colivo-web/components/expenses/expenses-tabs';

module('Integration | Component | expenses/expenses-tabs', function (hooks) {
  setupRenderingTest(hooks);

  test('the tabs read All, Groceries, Bills and household, To pay with how many, then Funds', async function (assert) {
    // GIVEN Expenses' tabs, on the Funds tab; three bills are left to pay
    // WHEN  they are shown
    // THEN  they read All, Groceries, Bills and household, To pay · 3, then
    //       Funds
    await render(
      <template><ExpensesTabs @current="funds" @toPay={{3}} /></template>,
    );

    assert.deepEqual(
      findAll('[data-test-expenses-tab]').map((tab) => tab.textContent?.trim()),
      ['All', 'Groceries', 'Bills and household', 'To pay · 3', 'Funds'],
    );
  });
});
