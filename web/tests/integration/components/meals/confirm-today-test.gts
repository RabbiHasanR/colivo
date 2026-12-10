import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { http, HttpResponse } from 'msw';
import {
  DINNER_ID,
  LUNCH_ID,
  confirmMealsApi,
  todaySession,
  todaysMeals,
  type ConfirmFields,
} from 'colivo-web/tests/helpers/meals';
import ConfirmToday from 'colivo-web/components/meals/confirm-today';

const CONFIRMED = {
  confirmed_by: 'Rabbi Hasan',
  confirmed_at: '2026-11-21T14:10:00+06:00',
};

module('Integration | Component | meals/confirm-today', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("Confirm today's meals confirms every waiting session of today in one request", async function (assert) {
    // GIVEN today (21 Nov) breakfast is confirmed; lunch and dinner wait
    // WHEN  a manager presses Confirm today's meals
    // THEN  one confirmation is sent, for lunch and dinner today
    const sent: ConfirmFields[] = [];
    worker.use(
      confirmMealsApi({ days: [], billable: [], billable_meals: '0' }, sent),
    );
    const today = todaysMeals({
      sessions: [
        todaySession('breakfast-id', 'breakfast', '0', CONFIRMED),
        todaySession(LUNCH_ID, 'Lunch', '0'),
        todaySession(DINNER_ID, 'Dinner', '0'),
      ],
    });
    await render(<template><ConfirmToday @today={{today}} /></template>);

    await click('[data-test-confirm-all]');

    assert.deepEqual(sent, [
      { served_on: '2026-11-21', meal_session_ids: [LUNCH_ID, DINNER_ID] },
    ]);
  });

  test("Confirm today's meals is hidden when no session of today is waiting", async function (assert) {
    // GIVEN today's lunch and dinner are both confirmed
    // WHEN  the button is rendered
    // THEN  it isn't there
    const today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '0', CONFIRMED),
        todaySession(DINNER_ID, 'Dinner', '0', CONFIRMED),
      ],
    });
    await render(<template><ConfirmToday @today={{today}} /></template>);

    assert.dom('[data-test-confirm-all]').doesNotExist();
  });
  test("Confirm today's meals is off while its request is out", async function (assert) {
    // GIVEN today's lunch and dinner wait
    // WHEN  a manager presses Confirm today's meals twice, quickly
    // THEN  one confirmation is sent
    const sent: ConfirmFields[] = [];
    worker.use(
      confirmMealsApi({ days: [], billable: [], billable_meals: '0' }, sent),
    );
    const today = todaysMeals();
    await render(<template><ConfirmToday @today={{today}} /></template>);

    await Promise.all([
      click('[data-test-confirm-all]'),
      click('[data-test-confirm-all]'),
    ]);

    assert.strictEqual(sent.length, 1);
  });
  test("a refused confirm shows the API's message", async function (assert) {
    // GIVEN today's lunch and dinner wait; the API refuses: lunch was
    //       turned off meanwhile
    // WHEN  a manager presses Confirm today's meals
    // THEN  the API's message shows under the button
    const message = 'Lunch is off.';
    worker.use(
      http.post('*/api/v1/meal-days/confirm', () =>
        HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 400 },
        ),
      ),
    );
    const today = todaysMeals();
    await render(<template><ConfirmToday @today={{today}} /></template>);

    await click('[data-test-confirm-all]');

    assert.dom('[data-test-confirm-refusal]').hasText(message);
  });
});
