import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  LUNCH_ID,
  MARUF_ID,
  mealDefaults,
  mealDefaultsApi,
  sessionDefault,
  DINNER_ID,
  BREAKFAST_ID,
  todayMember,
  todaysMeals,
  todaysMealsApi,
  type MealDefaultFields,
  type MyDefaultsFields,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | meal defaults', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: member sets a default and it shows on Home',
    async function (assert) {
      // GIVEN Maruf (a member) is logged in; nobody has default meals
      // WHEN  on My profile he presses + on lunch in My default meals and
      //       Save my defaults, then goes Home
      // THEN  one save is sent with an own default lunch of 1, and My meals
      //       today reads lunch "1 · default"
      const sent: (MyDefaultsFields | MealDefaultFields[])[] = [];
      const log = requestLog();
      const today = todayMember(
        MARUF_ID,
        'Maruf',
        ['1.0', '0.0'],
        ['0', '0'],
        '1',
      );
      today.meals[0]!.is_default = true;
      worker.use(
        log.handler,
        loggedInAs('member'),
        ...mealDefaultsApi(
          mealDefaults(),
          mealDefaults({
            sessions: [
              sessionDefault(BREAKFAST_ID, 'breakfast'),
              sessionDefault(LUNCH_ID, 'lunch', { mine: '1.0' }),
              sessionDefault(DINNER_ID, 'dinner'),
            ],
          }),
          sent,
        ),
        todaysMealsApi(
          todaysMeals({ members: [today], my_membership_id: MARUF_ID }),
        ),
      );
      await visit('/profile');
      log.clear();

      await click('[data-test-my-defaults] [data-test-more="lunch"]');
      await click('[data-test-save-my-defaults]');
      assert.deepEqual(await log.sent(), ['PUT meal-defaults/me']);
      assert.deepEqual(sent, [
        {
          uses_home_default: true,
          defaults: [{ meal_session_id: LUNCH_ID, own: '1' }],
        },
      ]);

      await visit('/');

      assert.dom('[data-test-my-meals] [data-test-count="lunch"]').hasText('1');
      assert.dom('[data-test-my-default="lunch"]').hasText('· default');
    },
  );
});
