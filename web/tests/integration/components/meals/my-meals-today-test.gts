import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  refuseMealsApi,
  saveMealsApi,
  todayMember,
  todaysMeals,
  type MealEntryFields,
} from 'colivo-web/tests/helpers/meals';
import MyMealsToday from 'colivo-web/components/meals/my-meals-today';

/** Today (21 Nov) as Maruf sees it: no lunch, dinner 1. */
const marufsDay = todaysMeals({
  members: [
    todayMember(MARUF_ID, 'Maruf', ['0.0', '0.0'], ['1.0', '0.0'], '1.0'),
    todayMember(RABBI_ID, 'Rabbi Hasan', ['1.0', '0.0'], ['1.0', '0.0'], '2.0'),
  ],
  my_membership_id: MARUF_ID,
});

module('Integration | Component | meals/my-meals-today', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('tapping + twice on lunch saves once, with own 1', async function (assert) {
    // GIVEN Maruf lives here; his lunch today is 0
    // WHEN  he taps + on lunch twice, quickly
    // THEN  one save is sent, with own 1, and his lunch shows 1
    const sent: MealEntryFields[] = [];
    worker.use(
      saveMealsApi(
        { member_total: '2.0', cook_for: '2.0', cook_for_total: '4.0' },
        sent,
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;
    await render(<template><MyMealsToday /></template>);

    await Promise.all([
      click('[data-test-more="lunch"]'),
      click('[data-test-more="lunch"]'),
    ]);

    assert.deepEqual(sent, [
      {
        membership_id: MARUF_ID,
        meal_session_id: LUNCH_ID,
        served_on: '2026-11-21',
        own: '1',
        guests: '0.0',
      },
    ]);
    assert.dom('[data-test-count="lunch"]').hasText('1');
  });

  test("a refused save shows the API's message and puts the old count back", async function (assert) {
    // GIVEN Maruf's lunch today is 0; the API refuses the save
    // WHEN  he taps + on lunch
    // THEN  the API's message shows, and his lunch is 0 again
    const ended =
      'This day has ended. Ask the owner or a manager to change it.';
    worker.use(refuseMealsApi(400, ended));
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;
    await render(<template><MyMealsToday /></template>);

    await click('[data-test-more="lunch"]');

    assert.dom('[data-test-meals-refusal]').hasText(ended);
    assert.dom('[data-test-count="lunch"]').hasText('0');
  });
});
