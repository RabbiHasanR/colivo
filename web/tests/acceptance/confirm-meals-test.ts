import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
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
  mealMonth,
  mealMonthApi,
  saveHomeGuestsApi,
  sessionDay,
} from 'colivo-web/tests/helpers/meals';

const TODAY = '2026-11-21';

module('Acceptance | confirm meals', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: manager adds a home guest and confirms dinner on Meals',
    async function (assert) {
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
    },
  );
});
