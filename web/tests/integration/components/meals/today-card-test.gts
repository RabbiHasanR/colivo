import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  DINNER_ID,
  LUNCH_ID,
  confirmMealsApi,
  todaySession,
  todaysMeals,
  type ConfirmFields,
} from 'colivo-web/tests/helpers/meals';
import TodayCard from 'colivo-web/components/meals/today-card';

module('Integration | Component | meals/today-card', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('shows who confirmed each session and when, or Waiting with Confirm, which confirms it', async function (assert) {
    // GIVEN today (21 Nov) Rabbi confirmed lunch at 2:10 pm; dinner waits
    // WHEN  a manager sees the Today card and presses Confirm dinner
    // THEN  lunch reads "Confirmed by Rabbi · 2:10 pm · locked for members",
    //       dinner "Waiting · not counted yet"; only dinner has Confirm,
    //       and pressing it sends dinner today's confirmation
    const sent: ConfirmFields[] = [];
    worker.use(
      confirmMealsApi({ days: [], billable: [], billable_meals: '0' }, sent),
    );
    const today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'lunch', '2', {
          confirmed_by: 'Rabbi Hasan',
          confirmed_at: '2026-11-21T14:10:00+06:00',
        }),
        todaySession(DINNER_ID, 'dinner', '4'),
      ],
    });
    await render(
      <template><TodayCard @today={{today}} @canManage={{true}} /></template>,
    );

    assert
      .dom('[data-test-today-session="lunch"]')
      .hasText('Lunch · cook for 2');
    assert
      .dom('[data-test-today-status="lunch"]')
      .hasText('Confirmed by Rabbi · 2:10 pm · locked for members');
    assert
      .dom('[data-test-today-status="dinner"]')
      .hasText('Waiting · not counted yet');
    assert.dom('[data-test-today-confirm="lunch"]').doesNotExist();

    await click('[data-test-today-confirm="dinner"]');

    assert.deepEqual(sent, [
      { served_on: '2026-11-21', meal_session_ids: [DINNER_ID] },
    ]);
  });
});
