import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  HIJAM_ID,
  LUNCH_ID,
  MARUF_ID,
  confirmMealsApi,
  type ConfirmFields,
  gridMember,
  mealDay,
  mealMonth,
  mealMonthApi,
  saveHomeGuestsApi,
  sessionDay,
  todayMember,
  todaySession,
  todaysMeals,
  todaysMealsApi,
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
            sure: false,
            is_default: false,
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
    await click(
      `[data-test-home-guests-dialog] [data-test-more="${DINNER_ID}"]`,
    );
    await click('[data-test-home-guests-save]');
    await click(`[data-test-confirm="${DINNER_ID}:${TODAY}"]`);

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

  test('acceptance: manager confirms today from Home', async function (assert) {
    // GIVEN Hijam (manager) is on Home on 21 Nov at 14:35: lunch has
    //       closed, dinner hasn't, both are waiting; Maruf's dinner is his
    //       default 1
    // WHEN  he presses Confirm today's meals in Today's meals
    // THEN  one confirm of today with lunch and dinner is sent and nothing
    //       read again; the status line names Hijam for both, the button
    //       is gone and Maruf's dinner reads 1, no longer a default
    const sent: ConfirmFields[] = [];
    const maruf = todayMember(MARUF_ID, 'Maruf', ['1', '0'], ['1', '0'], '2');
    maruf.meals[1] = { ...maruf.meals[1]!, is_default: true };
    const confirmed = {
      confirmed_by: 'Hijam Shusil',
      confirmed_at: '2026-11-21T14:35:00+06:00',
    };
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('manager', { id: HIJAM_ID }),
      todaysMealsApi(
        todaysMeals({
          sessions: [
            todaySession(LUNCH_ID, 'Lunch', '2'),
            todaySession(DINNER_ID, 'Dinner', '2'),
          ],
          cook_for_total: '4',
          members: [
            todayMember(HIJAM_ID, 'Hijam Shusil', ['1', '0'], ['1', '0'], '2'),
            maruf,
          ],
          my_membership_id: HIJAM_ID,
        }),
      ),
      confirmMealsApi(
        {
          days: [
            mealDay(LUNCH_ID, TODAY, confirmed),
            mealDay(DINNER_ID, TODAY, { ...confirmed, can_undo: true }),
          ],
          written: [
            {
              membership_id: MARUF_ID,
              meal_session_id: DINNER_ID,
              served_on: TODAY,
            },
          ],
          billable: [],
          billable_meals: '4',
        },
        sent,
      ),
    );
    await visit('/');
    log.clear();

    await click('[data-test-todays-meals] [data-test-confirm-all]');

    assert.deepEqual(await log.sent(), ['POST meal-days/confirm']);
    assert.deepEqual(sent, [
      { served_on: TODAY, meal_session_ids: [LUNCH_ID, DINNER_ID] },
    ]);
    assert
      .dom('[data-test-meals-status]')
      .hasText('Lunch confirmed by Hijam · Dinner confirmed by Hijam');
    assert
      .dom('[data-test-todays-meals] [data-test-confirm-all]')
      .doesNotExist();
    assert.dom(`[data-test-meal="${MARUF_ID}:${DINNER_ID}"]`).hasText('1');
  });
});
