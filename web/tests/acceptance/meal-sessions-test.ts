import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { homeRulesApi } from 'colivo-web/tests/helpers/rooms';
import {
  BREAKFAST_ID,
  DINNER_ID,
  LUNCH_ID,
  RABBI_ID,
  mealMonth,
  mealSessionsApi,
  todaysMealsApi,
  type MealSessionFields,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | meal sessions', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: owner turns breakfast on and it appears on the grid',
    async function (assert) {
      // GIVEN the owner is logged in on 21 Nov and has seen Meals; Breakfast
      //       is off
      // WHEN  they open Home rules, press Breakfast and Save sessions, then
      //       open Meals again
      // THEN  one save is sent, Meals reads the grid and today's meals again
      //       (both stale), and the grid shows the Breakfast column
      const log = requestLog();
      const sent: MealSessionFields[][] = [];
      worker.use(
        log.handler,
        loggedInAs('owner'),
        ...homeRulesApi(),
        ...mealSessionsApi(undefined, sent),
        todaysMealsApi(),
        http.get('*/api/v1/meals', () => {
          const breakfast = { id: BREAKFAST_ID, kind: 'breakfast' as const };
          const sessions = [
            ...(sent.length ? [{ ...breakfast, is_on: true }] : []),
            { id: LUNCH_ID, kind: 'lunch' as const, is_on: true },
            { id: DINNER_ID, kind: 'dinner' as const, is_on: true },
          ];
          return HttpResponse.json({
            success: true,
            message: 'Meals',
            data: mealMonth({ sessions }),
          });
        }),
      );
      await visit('/meals');
      await visit('/settings/rules');
      log.clear();

      await click('[data-test-session="breakfast"]');
      await click('[data-test-save-sessions]');
      await visit('/meals');

      assert.deepEqual((await log.sent()).sort(), [
        'GET meals',
        'GET meals/today',
        'PUT meal-sessions',
      ]);
      assert.dom(`[data-test-column="${RABBI_ID}:breakfast"]`).exists();
    },
  );
});
