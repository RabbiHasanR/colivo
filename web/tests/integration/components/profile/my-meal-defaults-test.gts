import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  BREAKFAST_ID,
  DINNER_ID,
  LUNCH_ID,
  mealDefaults,
  mealDefaultsApi,
  sessionDefault,
  type MealDefaultFields,
  type MyDefaultsFields,
} from 'colivo-web/tests/helpers/meals';
import MyMealDefaults from 'colivo-web/components/profile/my-meal-defaults';

/** The home's default lunch is 1; my own dinner is 2; breakfast is off. */
const defaults = mealDefaults({
  sessions: [
    sessionDefault(BREAKFAST_ID, 'Breakfast'),
    sessionDefault(LUNCH_ID, 'Lunch', { home: '1.0' }),
    sessionDefault(DINNER_ID, 'Dinner', { mine: '2.0' }),
  ],
});

module('Integration | Component | profile/my-meal-defaults', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('member changes a default and saves their defaults once', async function (assert) {
    // GIVEN the home's default lunch is 1 and my own dinner 2; breakfast off
    // WHEN  My default meals shows, and I press + on lunch and Save my
    //       defaults
    // THEN  lunch shows the home's 1 and dinner my 2, with no breakfast; one
    //       save is sent with lunch 1.5 and dinner 2, using the home's
    const sent: (MyDefaultsFields | MealDefaultFields[])[] = [];
    worker.use(...mealDefaultsApi(defaults, defaults, sent));
    await render(
      <template><MyMealDefaults @defaults={{defaults}} /></template>,
    );

    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('1');
    assert.dom(`[data-test-count="${DINNER_ID}"]`).hasText('2');
    assert.dom(`[data-test-count="${BREAKFAST_ID}"]`).doesNotExist();
    await click(`[data-test-more="${LUNCH_ID}"]`);
    await click('[data-test-save-my-defaults]');

    assert.deepEqual(sent, [
      {
        uses_home_default: true,
        defaults: [
          { meal_session_id: LUNCH_ID, own: '1.5' },
          { meal_session_id: DINNER_ID, own: '2' },
        ],
      },
    ]);
  });

  test("a refused save shows the API's message and keeps the counts", async function (assert) {
    // GIVEN My default meals, and the API refuses the save
    // WHEN  I press + on lunch and Save my defaults
    // THEN  the card shows the API's message, and lunch still shows 1.5
    const message = 'Meal session not found.';
    worker.use(
      http.put('*/api/v1/meal-defaults/me', () =>
        HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 404 },
        ),
      ),
    );
    await render(
      <template><MyMealDefaults @defaults={{defaults}} /></template>,
    );

    await click(`[data-test-more="${LUNCH_ID}"]`);
    await click('[data-test-save-my-defaults]');

    assert.dom('[data-test-defaults-error]').hasText(message);
    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('1.5');
  });

  test("turning off the home's default shows only mine and saves it off", async function (assert) {
    // GIVEN the home's default lunch is 1 and my own dinner 2; I use the
    //       home's default
    // WHEN  I turn "Use the home's default" off and Save my defaults
    // THEN  the switch was on and is now off, lunch shows 0, and one save is
    //       sent with the home's default off, lunch 0 and dinner 2
    const sent: (MyDefaultsFields | MealDefaultFields[])[] = [];
    worker.use(...mealDefaultsApi(defaults, defaults, sent));
    await render(
      <template><MyMealDefaults @defaults={{defaults}} /></template>,
    );

    assert.dom('[data-test-use-home-default]').isChecked();
    await click('[data-test-use-home-default]');
    assert.dom('[data-test-use-home-default]').isNotChecked();
    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('0');
    await click('[data-test-save-my-defaults]');

    assert.deepEqual(sent, [
      {
        uses_home_default: false,
        defaults: [
          { meal_session_id: LUNCH_ID, own: '0' },
          { meal_session_id: DINNER_ID, own: '2' },
        ],
      },
    ]);
  });
});
