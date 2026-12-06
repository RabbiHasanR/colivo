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
  RABBI_ID,
  saveMealsApi,
  todayMember,
  todaysMeals,
  todaysMealsApi,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | today’s meals', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: member sets their lunch on Home and sees Cook for',
    async function (assert) {
      // GIVEN Maruf (member) is logged in; today Rabbi has lunch 1, Maruf 0
      // WHEN  he presses + on lunch in My meals today
      // THEN  one save is sent and nothing read after it; Today's meals shows
      //       his lunch 1, his total 2 and lunch's Cook for 2, from its answer
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('member', { id: MARUF_ID }),
        todaysMealsApi(
          todaysMeals({
            sessions: [
              { id: LUNCH_ID, kind: 'lunch', cook_for: '1' },
              { id: DINNER_ID, kind: 'dinner', cook_for: '2' },
            ],
            cook_for_total: '3',
            members: [
              todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['1', '0'], '1'),
              todayMember(RABBI_ID, 'Rabbi Hasan', ['1', '0'], ['1', '0'], '2'),
            ],
            my_membership_id: MARUF_ID,
          }),
        ),
        saveMealsApi({ member_total: '2', cook_for: '2', cook_for_total: '4' }),
      );
      await visit('/');
      log.clear();

      await click('[data-test-my-meals] [data-test-more="lunch"]');

      assert.deepEqual(await log.sent(), ['PUT meal-entries']);
      assert.dom(`[data-test-meal="${MARUF_ID}:lunch"]`).hasText('1');
      assert.dom(`[data-test-member-total="${MARUF_ID}"]`).hasText('2');
      assert.dom('[data-test-cook-for="lunch"]').hasText('2');
      assert.dom('[data-test-cook-for-total]').hasText('4');
    },
  );
});
