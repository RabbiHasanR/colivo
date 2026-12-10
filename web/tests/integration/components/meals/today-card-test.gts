import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  DINNER_ID,
  LUNCH_ID,
  confirmMealsApi,
  mealDay,
  saveHomeGuestsApi,
  todaySession,
  todaysMeals,
  undoConfirmApi,
  type ConfirmFields,
  type MealDayFields,
  type TodaysMeals,
  type UndoFields,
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
        todaySession(LUNCH_ID, 'Lunch', '2', {
          confirmed_by: 'Rabbi Hasan',
          confirmed_at: '2026-11-21T14:10:00+06:00',
        }),
        todaySession(DINNER_ID, 'Dinner', '4'),
      ],
    });
    await render(
      <template><TodayCard @today={{today}} @canManage={{true}} /></template>,
    );

    assert
      .dom(`[data-test-today-session="${LUNCH_ID}"]`)
      .hasText('Lunch · cook for 2');
    assert
      .dom(`[data-test-today-status="${LUNCH_ID}"]`)
      .hasText('Confirmed by Rabbi · 2:10 pm · locked for members');
    assert
      .dom(`[data-test-today-status="${DINNER_ID}"]`)
      .hasText('Waiting · not counted yet');
    assert.dom(`[data-test-today-confirm="${LUNCH_ID}"]`).doesNotExist();

    await click(`[data-test-today-confirm="${DINNER_ID}"]`);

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
        todaySession(LUNCH_ID, 'Lunch', '0'),
        todaySession(DINNER_ID, 'Dinner', '1', { home_guests: 1 }),
      ],
    });
    await render(
      <template><TodayCard @today={{today}} @canManage={{true}} /></template>,
    );

    await click('[data-test-add-home-guest]');

    assert.dom('[data-test-home-guests-dialog]').containsText('21 Nov');
    await click(
      `[data-test-home-guests-dialog] [data-test-more="${DINNER_ID}"]`,
    );
    await click('[data-test-home-guests-save]');
    assert.deepEqual(sent, [
      {
        served_on: '2026-11-21',
        sessions: [{ meal_session_id: DINNER_ID, home_guests: 2 }],
      },
    ]);
  });

  test('Undo on a session that can be undone sends one undo, and it waits again', async function (assert) {
    // GIVEN today (21 Nov) Hijam confirmed dinner at 10 am, before it
    //       closes, so it can be undone; lunch waits
    // WHEN  a manager presses Undo on dinner
    // THEN  one undo is sent for dinner today, and dinner reads "Waiting ·
    //       not counted yet"
    const sent: UndoFields[] = [];
    worker.use(
      undoConfirmApi(
        {
          days: [mealDay(DINNER_ID, '2026-11-21')],
          billable: [],
          billable_meals: '0',
        },
        sent,
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '0'),
        todaySession(DINNER_ID, 'Dinner', '1', {
          confirmed_by: 'Hijam Shusil',
          confirmed_at: '2026-11-21T10:00:00+06:00',
          can_undo: true,
        }),
      ],
    });
    const page = {
      get today(): TodaysMeals {
        return meals.today as TodaysMeals;
      },
    };
    await render(
      <template>
        <TodayCard @today={{page.today}} @canManage={{true}} />
      </template>,
    );

    await click(`[data-test-today-undo="${DINNER_ID}"]`);

    assert.deepEqual(sent, [
      { meal_session_id: DINNER_ID, served_on: '2026-11-21' },
    ]);
    assert
      .dom(`[data-test-today-status="${DINNER_ID}"]`)
      .hasText('Waiting · not counted yet');
  });

  test('a confirmed session that can no longer be undone has no Undo', async function (assert) {
    // GIVEN today (21 Nov) Hijam confirmed lunch, and lunch has closed, so
    //       it can't be undone
    // WHEN  a manager sees the Today card
    // THEN  lunch has no Undo, and no Confirm
    const today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '2', {
          confirmed_by: 'Hijam Shusil',
          confirmed_at: '2026-11-21T10:00:00+06:00',
          can_undo: false,
        }),
      ],
    });

    await render(
      <template><TodayCard @today={{today}} @canManage={{true}} /></template>,
    );

    assert.dom(`[data-test-today-undo="${LUNCH_ID}"]`).doesNotExist();
    assert.dom(`[data-test-today-confirm="${LUNCH_ID}"]`).doesNotExist();
  });
});
