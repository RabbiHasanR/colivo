import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  LUNCH_ID,
  mealMonth,
  todaySession,
  todaysMeals,
} from 'colivo-web/tests/helpers/meals';
import MealsPage from 'colivo-web/templates/authenticated/meals';

module('Integration | Template | meals', function (hooks) {
  setupRenderingTest(hooks);

  test("a member sees no Confirm buttons and can't open home guests", async function (assert) {
    // GIVEN today (21 Nov) lunch and dinner wait, so the owner or a
    //       manager would see every Confirm and home guests control
    // WHEN  Maruf, a member, sees Meals
    // THEN  no Confirm in the grid or Today card, no Confirm today's
    //       meals, no + Add a home guest, and Home guests cells don't open
    this.owner.lookup('service:session').me = me('member');
    const meals = this.owner.lookup('service:meals');
    meals.month = mealMonth();
    meals.today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'lunch', '0'),
        todaySession(DINNER_ID, 'dinner', '0'),
      ],
    });

    await render(<template><MealsPage /></template>);

    assert.dom('[data-test-confirm]').doesNotExist();
    assert.dom('[data-test-today-confirm]').doesNotExist();
    assert.dom('[data-test-confirm-all]').doesNotExist();
    assert.dom('[data-test-add-home-guest]').doesNotExist();
    assert
      .dom('[data-test-home-guests="2026-11-21"]')
      .doesNotMatchSelector('button');
  });
});
