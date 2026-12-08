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
  planMealsApi,
  todayMember,
  todaysMeals,
  todaysMealsApi,
  type MealPlanFields,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | plan days', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: member plans three days away',
    async function (assert) {
      // GIVEN Maruf (a member) is on Home on 21 Nov; lunch and dinner read 1
      // WHEN  he opens Plan days…, chooses Not eating, Next 3 days from today
      //       with both sessions, and saves
      // THEN  one plan is sent, from 21 to 23 Nov, not eating, in lunch and
      //       dinner; nothing was skipped, so the popup closes, and lunch and
      //       dinner read 0 with ✗ pressed, from its answer
      const plans: MealPlanFields[] = [];
      const log = requestLog();
      const away = todayMember(
        MARUF_ID,
        'Maruf',
        ['0.0', '0'],
        ['0.0', '0'],
        '0',
      );
      away.meals = away.meals.map((meal) => ({ ...meal, sure: true }));
      worker.use(
        log.handler,
        loggedInAs('member'),
        todaysMealsApi(
          todaysMeals({
            members: [
              todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
            ],
            my_membership_id: MARUF_ID,
          }),
        ),
        planMealsApi(
          [todaysMeals({ members: [away], my_membership_id: MARUF_ID })],
          plans,
        ),
      );
      await visit('/');
      log.clear();

      await click('[data-test-plan-days]');
      await click('[data-test-plan-not-eating]');
      await click('[data-test-plan-for="days"]');
      await click('[data-test-plan-save]');

      assert.deepEqual(await log.sent(), ['POST meal-entries/plan']);
      assert.deepEqual(plans, [
        {
          served_on: '2026-11-21',
          until: '2026-11-23',
          eating: false,
          sessions: [
            { meal_session_id: LUNCH_ID },
            { meal_session_id: DINNER_ID },
          ],
        },
      ]);
      assert.dom('[data-test-plan-dialog]').doesNotExist();
      for (const id of [LUNCH_ID, DINNER_ID]) {
        assert
          .dom(`[data-test-my-meals] [data-test-count="${id}"]`)
          .hasText('0');
        assert.dom(`[data-test-not-eating="${id}"]`).hasAria('pressed', 'true');
      }
    },
  );
});
