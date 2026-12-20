import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import ExpensesTabs from 'colivo-web/components/expenses/expenses-tabs';

module('Integration | Component | expenses/expenses-tabs', function (hooks) {
  setupRenderingTest(hooks);

  test('the tabs read Groceries and Funds', async function (assert) {
    // GIVEN Expenses' tabs, on the Funds tab
    // WHEN  they are shown
    // THEN  they read Groceries, then Funds (B55)
    await render(<template><ExpensesTabs @current="funds" /></template>);

    assert.deepEqual(
      findAll('[data-test-expenses-tab]').map((tab) => tab.textContent?.trim()),
      ['Groceries', 'Funds'],
    );
  });
});
