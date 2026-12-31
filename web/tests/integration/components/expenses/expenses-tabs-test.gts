import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import ExpensesTabs from 'colivo-web/components/expenses/expenses-tabs';

module('Integration | Component | expenses/expenses-tabs', function (hooks) {
  setupRenderingTest(hooks);

  test('the tabs read All, Groceries, Bills and household, then To pay with how many', async function (assert) {
    // GIVEN Expenses' tabs, on All; three bills are left to pay
    // WHEN  they are shown
    // THEN  they read All, Groceries, Bills and household, then To pay · 3
    await render(
      <template><ExpensesTabs @current="all" @toPay={{3}} /></template>,
    );

    assert.deepEqual(
      findAll('[data-test-expenses-tab]').map((tab) => tab.textContent?.trim()),
      ['All', 'Groceries', 'Bills and household', 'To pay · 3'],
    );
  });
});
