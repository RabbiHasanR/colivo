import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  confirmMealsApi,
  gridMember,
  mealDay,
  mealMonth,
  mealMonthApi,
  saveHomeGuestsApi,
  sessionDay,
  todaySession,
  todaysMeals,
  todaysMealsApi,
  undoConfirmApi,
} from 'colivo-web/tests/helpers/meals';

const TODAY = '2026-11-21';

module('Acceptance | confirm meals', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: manager adds a home guest and confirms dinner on Meals', async function (assert) {
    // GIVEN a manager is logged in on 21 Nov; Maruf has lunch and dinner
    //       today; lunch is confirmed (1 billable meal), dinner waiting
    // WHEN  they open Meals, add 1 home guest at dinner today and save,
    //       then press Confirm dinner on today's row
    // THEN  only the two saves are sent, nothing read again; today's row
    //       shows "0 · 1" home guests and "✓ Lunch · ✓ Dinner", and By
    //       member shows Maruf's 2 billable meals and All 2
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('manager'),
      mealMonthApi(
        mealMonth({
          members: [{ ...gridMember(MARUF_ID, 'Maruf'), billable: '1' }],
          entries: [LUNCH_ID, DINNER_ID].map((meal_session_id) => ({
            membership_id: MARUF_ID,
            meal_session_id,
            served_on: TODAY,
            own: '1.0',
            guests: '0.0',
          })),
          days: [
            sessionDay(LUNCH_ID, TODAY, {
              confirmed_by: 'Hijam Shusil',
              confirmed_at: '2026-11-21T14:10:00+06:00',
            }),
          ],
          billable_meals: '1',
        }),
      ),
      saveHomeGuestsApi({
        cook_for: '2',
        cook_for_total: '3',
        day_home_guests: 1,
        home_guests_total: 1,
      }),
      confirmMealsApi({
        days: [
          {
            ...sessionDay(DINNER_ID, TODAY, {
              home_guests: 1,
              confirmed_by: 'Hijam Shusil',
              confirmed_at: '2026-11-21T20:10:00+06:00',
            }),
            cook_for: '2',
            cook_for_total: '3',
            day_home_guests: 1,
            home_guests_total: 1,
            can_undo: true,
          },
        ],
        billable: [{ membership_id: MARUF_ID, billable: '2' }],
        billable_meals: '2',
      }),
    );
    await visit('/meals');
    log.clear();

    await click(`[data-test-home-guests="${TODAY}"]`);
    await click('[data-test-home-guests-dialog] [data-test-more="dinner"]');
    await click('[data-test-home-guests-save]');
    await click(`[data-test-confirm="dinner:${TODAY}"]`);

    assert.deepEqual(await log.sent(), [
      'PUT meal-days',
      'POST meal-days/confirm',
    ]);
    assert.dom(`[data-test-home-guests="${TODAY}"]`).hasText('0 · 1');
    assert
      .dom(`[data-test-confirmed="${TODAY}"]`)
      .hasText('✓ Lunch · ✓ Dinner');
    assert.dom(`[data-test-billable="${MARUF_ID}"]`).hasText('2');
    assert.dom('[data-test-billable-all]').hasText('2');
  });

  test.todo(
    'acceptance: manager confirms a range and undoes dinner',
    async function (assert) {
      // GIVEN a manager is logged in at 10 am on 21 Nov; nothing is confirmed
      // WHEN  on Meals they press Confirm…, choose From – to, 15 to 21 Nov
      //       and Confirm, then press Undo on dinner in the Today card
      // THEN  one confirm and one undo are sent, nothing read again; the grid
      //       shows 15 Nov confirmed and dinner on 21 Nov to confirm again,
      //       and the Today card reads dinner "Waiting · not counted yet"
      const confirmedAt = '2026-11-21T10:00:00+06:00';
      const week = ['15', '16', '17', '18', '19', '20', '21'].map(
        (day) => `2026-11-${day}`,
      );
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('manager'),
        mealMonthApi(mealMonth()),
        todaysMealsApi(
          todaysMeals({
            sessions: [
              todaySession(LUNCH_ID, 'lunch', '0'),
              todaySession(DINNER_ID, 'dinner', '0'),
            ],
          }),
        ),
        confirmMealsApi({
          days: week.flatMap((served_on) =>
            [LUNCH_ID, DINNER_ID].map((id) =>
              mealDay(id, served_on, {
                confirmed_by: 'Hijam Shusil',
                confirmed_at: confirmedAt,
                can_undo: served_on === TODAY,
              }),
            ),
          ),
          billable: [],
          billable_meals: '0',
        }),
        undoConfirmApi({
          days: [mealDay(DINNER_ID, TODAY)],
          billable: [],
          billable_meals: '0',
        }),
      );
      await visit('/meals');
      log.clear();

      await click('[data-test-confirm-range]');
      await click('[data-test-confirm-choice="range"]');
      await fillIn('[data-test-confirm-from]', '2026-11-15');
      await fillIn('[data-test-confirm-to]', TODAY);
      await click('[data-test-confirm-range-submit]');
      await click('[data-test-today-undo="dinner"]');

      assert.deepEqual(await log.sent(), [
        'POST meal-days/confirm',
        'POST meal-days/undo-confirm',
      ]);
      assert
        .dom('[data-test-confirmed="2026-11-15"]')
        .hasText('✓ Lunch · ✓ Dinner');
      assert.dom(`[data-test-confirm="dinner:${TODAY}"]`).exists();
      assert
        .dom('[data-test-today-status="dinner"]')
        .hasText('Waiting · not counted yet');
    },
  );
});
