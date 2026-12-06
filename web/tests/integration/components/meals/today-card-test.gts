import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  DINNER_ID,
  LUNCH_ID,
  confirmMealsApi,
  saveHomeGuestsApi,
  todaySession,
  todaysMeals,
  type ConfirmFields,
  type MealDayFields,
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

  test("a manager's + Add a home guest opens today's home guests and saves them", async function (assert) {
    // GIVEN today (21 Nov) 1 home guest at dinner
    // WHEN  a manager presses + Add a home guest, + on dinner, and Save
    // THEN  the popup is today's, and one save is sent: dinner, 2 guests
    const sent: MealDayFields[] = [];
    worker.use(
      saveHomeGuestsApi(
        {
          cook_for: '2',
          cook_for_total: '2',
          day_home_guests: 2,
          home_guests_total: 2,
        },
        sent,
      ),
    );
    const today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'lunch', '0'),
        todaySession(DINNER_ID, 'dinner', '1', { home_guests: 1 }),
      ],
    });
    await render(
      <template><TodayCard @today={{today}} @canManage={{true}} /></template>,
    );

    await click('[data-test-add-home-guest]');

    assert.dom('[data-test-home-guests-dialog]').containsText('21 Nov');
    await click('[data-test-home-guests-dialog] [data-test-more="dinner"]');
    await click('[data-test-home-guests-save]');
    assert.deepEqual(sent, [
      { meal_session_id: DINNER_ID, served_on: '2026-11-21', home_guests: 2 },
    ]);
  });
});
