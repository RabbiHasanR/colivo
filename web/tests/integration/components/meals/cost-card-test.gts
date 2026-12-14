import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { mealMonth } from 'colivo-web/tests/helpers/meals';
import CostCard from 'colivo-web/components/meals/cost-card';

module('Integration | Component | meals/cost-card', function (hooks) {
  setupRenderingTest(hooks);

  test('until groceries, the cost per meal is "—" with the billable meals', async function (assert) {
    // GIVEN 107 billable meals and no groceries yet (Phase 4)
    // WHEN  the Live cost per meal card is rendered
    // THEN  it shows "—", "Shows after the first groceries" and
    //       "107 billable meals"
    const grid = mealMonth({ billable_meals: '107.0', cost_per_meal: null });

    await render(<template><CostCard @grid={{grid}} /></template>);

    assert.dom('[data-test-cost-per-meal]').hasText('—');
    assert
      .dom('[data-test-cost-note]')
      .hasText('Shows after the first groceries');
    assert.dom('[data-test-cost-meals]').hasText('107 billable meals');
  });

  test('with confirmed groceries, the cost per meal is groceries ÷ billable meals', async function (assert) {
    // GIVEN ৳500 of confirmed groceries and 3 billable meals (Phase 4)
    // WHEN  the Live cost per meal card is rendered
    // THEN  it shows the API's ৳166.67 and "৳500 groceries ÷ 3 billable meals"
    const grid = mealMonth({
      billable_meals: '3.0',
      groceries: '500.00',
      cost_per_meal: '166.67',
      cost_total: '500.01',
    });

    await render(<template><CostCard @grid={{grid}} /></template>);

    assert.dom('[data-test-cost-per-meal]').hasText('৳166.67');
    assert
      .dom('[data-test-cost-note]')
      .hasText('৳500 groceries ÷ 3 billable meals');
  });
});
