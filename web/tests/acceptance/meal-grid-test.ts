import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  MARUF_ID,
  mealMonth,
  mealMonthApi,
  saveMealsApi,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | meal grid', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    "acceptance: manager changes a member's past meals from the grid",
    async function (assert) {
      // GIVEN a manager is logged in; it's 21 Nov; Maruf had no lunch on 20 Nov
      // WHEN  they open Meals from the sidebar, open Maruf's lunch on 20 Nov,
      //       add 1 own meal and 1 guest, and save
      // THEN  one save is sent and nothing read after it; the grid shows
      //       "1+1", the day's 2, Maruf L's Month 2 and the month's 2
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('manager'),
        mealMonthApi(mealMonth()),
        saveMealsApi({
          member_total: '2',
          cook_for: '2',
          cook_for_total: '2',
          day_total: '2',
          column_total: '2',
          month_total: '2',
        }),
      );
      await visit('/');
      await click('[data-test-nav-meals]');
      log.clear();

      await click(`[data-test-cell="${MARUF_ID}:lunch:2026-11-20"]`);
      await click('[data-test-meal-dialog] [data-test-more="own"]');
      await click('[data-test-meal-dialog] [data-test-more="own"]');
      await click('[data-test-meal-dialog] [data-test-more="guests"]');
      await click('[data-test-meal-dialog] [data-test-more="guests"]');
      await click('[data-test-meal-save]');

      assert.deepEqual(await log.sent(), ['PUT meal-entries']);
      assert
        .dom(`[data-test-cell="${MARUF_ID}:lunch:2026-11-20"]`)
        .hasText('1+1');
      assert.dom('[data-test-day-total="2026-11-20"]').hasText('2');
      assert.dom(`[data-test-column-total="${MARUF_ID}:lunch"]`).hasText('2');
      assert.dom('[data-test-month-total]').hasText('2');
    },
  );
});
