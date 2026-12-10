import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  gridMember,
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
        todaySession(LUNCH_ID, 'Lunch', '0'),
        todaySession(DINNER_ID, 'Dinner', '0'),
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

  test('the side cards go under a grid too wide to sit beside them, and stay beside a narrow one', async function (assert) {
    // GIVEN November with six members (twelve columns), then with one
    // WHEN  the owner sees Meals
    // THEN  with six the side cards start below the grid; with one they
    //       start level with it
    this.owner.lookup('service:session').me = me('owner');
    const meals = this.owner.lookup('service:meals');
    meals.today = todaysMeals();
    const box = (selector: string) =>
      document.querySelector(selector)!.getBoundingClientRect();
    const names = ['Asif', 'Hijam', 'Maruf', 'Rabbi', 'Sakib', 'Tanvir'];
    meals.month = mealMonth({
      members: names.map((name, n) => gridMember(`member-${n}`, name)),
    });

    await render(<template><MealsPage /></template>);

    assert.true(
      box('[data-test-meals-side]').top >= box('[data-test-meal-grid]').bottom,
      'the side cards are under the wide grid',
    );

    meals.month = mealMonth({ members: [gridMember(MARUF_ID, 'Maruf')] });
    await render(<template><MealsPage /></template>);

    assert.strictEqual(
      box('[data-test-meals-side]').top,
      box('[data-test-meal-grid]').top,
      'the side cards are beside the narrow grid',
    );
  });
});
