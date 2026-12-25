import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import ExpensesTabs from 'colivo-web/components/expenses/expenses-tabs';

module('Integration | Component | expenses/expenses-tabs', function (hooks) {
  setupRenderingTest(hooks);

  test('the tabs read All, Groceries, Bills and household, then Funds', async function (assert) {
    // GIVEN Expenses' tabs, on the Funds tab
    // WHEN  they are shown
    // THEN  they read All, Groceries, Bills and household, then Funds
    await render(<template><ExpensesTabs @current="funds" /></template>);

    assert.deepEqual(
      findAll('[data-test-expenses-tab]').map((tab) => tab.textContent?.trim()),
      ['All', 'Groceries', 'Bills and household', 'Funds'],
    );
  });
});
