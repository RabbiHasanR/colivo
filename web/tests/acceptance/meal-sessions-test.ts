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
  SNACK_ID,
  mealMonth,
  mealSessionsApi,
  todayMember,
  todaySession,
  todaysMeals,
  todaysMealsApi,
  type MealSessionFields,
  type NewMealSessionFields,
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
    //       (both stale) and the open requests (always fresh, B88), and the
    //       grid shows the Breakfast column
    const log = requestLog();
    const sent: MealSessionFields[][] = [];
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...homeRulesApi(),
      ...mealSessionsApi(undefined, sent),
      todaysMealsApi(),
      http.get('*/api/v1/meals', () => {
        const breakfast = { id: BREAKFAST_ID, name: 'Breakfast' };
        const sessions = [
          ...(sent.length
            ? [{ ...breakfast, is_on: true, closed_today: false }]
            : []),
          { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: false },
          { id: DINNER_ID, name: 'Dinner', is_on: true, closed_today: false },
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

    await click(`[data-test-session="${BREAKFAST_ID}"]`);
    await click('[data-test-save-sessions]');
    await visit('/meals');

    assert.deepEqual((await log.sent()).sort(), [
      'GET away-days/requests',
      'GET meal-change-requests',
      'GET meals',
      'GET meals/today',
      'PUT meal-sessions',
    ]);
    assert.dom(`[data-test-column="${RABBI_ID}:${BREAKFAST_ID}"]`).exists();
  });

  test('acceptance: manager changes a closing time and a weight', async function (assert) {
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
        const lunch = sent[0]?.find((each) => each.id === LUNCH_ID);
        return HttpResponse.json({
          success: true,
          message: "Today's meals",
          data: todaysMeals({
            sessions: [
              todaySession(LUNCH_ID, 'Lunch', '0', {
                ...(lunch && { closes_at: `${lunch.closes_at}:00` }),
              }),
              todaySession(DINNER_ID, 'Dinner', '0'),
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

    await fillIn(`[data-test-closes-at="${LUNCH_ID}"]`, '12:30');
    await fillIn(`[data-test-weight="${BREAKFAST_ID}"]`, '0.75');
    await click('[data-test-save-sessions]');
    await visit('/');

    assert.strictEqual(sent.length, 1);
    const [saved] = sent;
    assert.deepEqual(
      saved?.map(({ name, weight, closes_at }) => [name, weight, closes_at]),
      [
        ['Breakfast', '0.75', '07:00:00'],
        ['Lunch', '1.0', '12:30'],
        ['Dinner', '1.0', '18:00:00'],
      ],
    );
    assert
      .dom(`[data-test-my-session="${LUNCH_ID}"]`)
      .hasText('Lunch · closes 12:30 pm');
  });

  test('acceptance: manager adds a session and it appears on the grid', async function (assert) {
    // GIVEN Hijam (manager) is logged in on 21 Nov, on Home rules
    // WHEN  he presses + Add a session, enters "Evening snack", half a meal,
    //       closing at 17:00, presses Add, then opens Meals
    // THEN  one add is sent with those values, the card lists the snack
    //       last, and the grid has an Evening snack column
    const added: NewMealSessionFields[] = [];
    worker.use(
      loggedInAs('manager', { id: HIJAM_ID }),
      ...homeRulesApi(),
      ...mealSessionsApi(undefined, [], added),
      todaysMealsApi(),
      http.get('*/api/v1/meals', () => {
        const sessions = [
          { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: false },
          { id: DINNER_ID, name: 'Dinner', is_on: true, closed_today: false },
          ...(added.length
            ? [
                {
                  id: SNACK_ID,
                  name: 'Evening snack',
                  is_on: true,
                  closed_today: false,
                },
              ]
            : []),
        ];
        return HttpResponse.json({
          success: true,
          message: 'Meals',
          data: mealMonth({ sessions }),
        });
      }),
    );
    await visit('/settings/rules');

    await click('[data-test-add-session]');
    await fillIn('[data-test-new-session-name]', 'Evening snack');
    await fillIn('[data-test-new-session-weight]', '0.5');
    await fillIn('[data-test-new-session-closes-at]', '17:00');
    await click('[data-test-new-session-save]');

    assert.deepEqual(added, [
      { name: 'Evening snack', weight: '0.5', closes_at: '17:00' },
    ]);
    const rows = [...document.querySelectorAll('[data-test-session]')];
    assert.strictEqual(
      rows.at(-1)?.getAttribute('data-test-session'),
      SNACK_ID,
    );
    await visit('/meals');
    assert.dom(`[data-test-column="${HIJAM_ID}:${SNACK_ID}"]`).exists();
  });
});
