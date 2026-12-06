import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { homeRulesApi } from 'colivo-web/tests/helpers/rooms';
import {
  BREAKFAST_ID,
  DINNER_ID,
  HIJAM_ID,
  LUNCH_ID,
  RABBI_ID,
  mealMonth,
  mealSessionsApi,
  todayMember,
  todaySession,
  todaysMeals,
  todaysMealsApi,
  type MealSessionFields,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | meal sessions', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: owner turns breakfast on and it appears on the grid', async function (assert) {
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
  });

  test.todo(
    'acceptance: manager changes a closing time and a weight',
    async function (assert) {
      // GIVEN Hijam (manager) is logged in on 21 Nov; Lunch closes at 12:00
      //       and Breakfast counts as half a meal
      // WHEN  on Home rules he sets Lunch to close at 12:30 and Breakfast to
      //       count as 0.75, presses Save sessions, then opens Home
      // THEN  one save is sent with both changes, and My meals today shows
      //       "Lunch · closes 12:30 pm"
      const sent: MealSessionFields[][] = [];
      worker.use(
        loggedInAs('manager', { id: HIJAM_ID }),
        ...homeRulesApi(),
        ...mealSessionsApi(undefined, sent),
        http.get('*/api/v1/meals/today', () => {
          const lunch = sent[0]?.find((each) => each.kind === 'lunch');
          return HttpResponse.json({
            success: true,
            message: "Today's meals",
            data: todaysMeals({
              sessions: [
                todaySession(LUNCH_ID, 'lunch', '0', {
                  ...(lunch && { closes_at: `${lunch.closes_at}:00` }),
                }),
                todaySession(DINNER_ID, 'dinner', '0'),
              ],
              members: [
                todayMember(
                  HIJAM_ID,
                  'Hijam Shusil',
                  ['0', '0'],
                  ['0', '0'],
                  '0',
                ),
              ],
              my_membership_id: HIJAM_ID,
            }),
          });
        }),
      );
      await visit('/settings/rules');

      await fillIn('[data-test-closes-at="lunch"]', '12:30');
      await fillIn('[data-test-weight="breakfast"]', '0.75');
      await click('[data-test-save-sessions]');
      await visit('/');

      assert.strictEqual(sent.length, 1);
      const [saved] = sent;
      assert.deepEqual(
        saved?.map(({ kind, weight, closes_at }) => [kind, weight, closes_at]),
        [
          ['breakfast', '0.75', '07:00:00'],
          ['lunch', '1.0', '12:30'],
          ['dinner', '1.0', '18:00:00'],
        ],
      );
      assert
        .dom('[data-test-my-session="lunch"]')
        .hasText('Lunch · closes 12:30 pm');
    },
  );
});
