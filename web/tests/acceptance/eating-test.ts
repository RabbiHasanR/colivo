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
  savedMeal,
  todayMember,
  todaysMeals,
  todaysMealsApi,
  undoMealApi,
  type MealPlanFields,
  type TodaysMeals,
  type UndoFields,
} from 'colivo-web/tests/helpers/meals';

/** Today's meals with Maruf's lunch and dinner as given: `[own, marked]`. */
function marufToday(
  lunch: [string, boolean],
  dinner: [string, boolean],
  isDefault = false,
): TodaysMeals {
  const maruf = todayMember(
    MARUF_ID,
    'Maruf',
    [lunch[0], '0'],
    [dinner[0], '0'],
    '0',
  );
  maruf.meals[0] = {
    ...maruf.meals[0]!,
    sure: lunch[1],
    is_default: isDefault,
  };
  maruf.meals[1] = {
    ...maruf.meals[1]!,
    sure: dinner[1],
    is_default: isDefault,
  };
  return todaysMeals({ members: [maruf], my_membership_id: MARUF_ID });
}

module('Acceptance | eating', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: member is not eating today, then eats lunch after all',
    async function (assert) {
      // GIVEN Maruf (a member) is on Home at 10:00; lunch and dinner read
      //       "1 · default"
      // WHEN  he presses Not eating today, then ✓ I'm eating on lunch, then
      //       ✓ I'm eating on lunch again
      // THEN  one plan each time and one undo; lunch and dinner read 0 with ✗
      //       pressed, then lunch reads 1 with ✓ pressed, then "1 · default"
      const plans: MealPlanFields[] = [];
      const undos: UndoFields[] = [];
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('member'),
        todaysMealsApi(marufToday(['1.0', false], ['1.0', false], true)),
        planMealsApi(
          [
            marufToday(['0.0', true], ['0.0', true]),
            marufToday(['1.0', true], ['0.0', true]),
          ],
          plans,
        ),
        undoMealApi(
          savedMeal({
            membership_id: MARUF_ID,
            meal_session_id: LUNCH_ID,
            own: '1.0',
            is_default: true,
          }),
          undos,
        ),
      );
      await visit('/');
      log.clear();

      await click('[data-test-not-eating-today]');
      assert.deepEqual(await log.sent(), ['POST meal-entries/plan']);
      assert.deepEqual(plans[0], {
        served_on: '2026-11-21',
        eating: false,
        sessions: [
          { meal_session_id: LUNCH_ID },
          { meal_session_id: DINNER_ID },
        ],
      });
      for (const id of [LUNCH_ID, DINNER_ID]) {
        assert
          .dom(`[data-test-my-meals] [data-test-count="${id}"]`)
          .hasText('0');
        assert.dom(`[data-test-not-eating="${id}"]`).hasAria('pressed', 'true');
      }

      log.clear();
      await click(`[data-test-sure="${LUNCH_ID}"]`);
      assert.deepEqual(await log.sent(), ['POST meal-entries/plan']);
      assert
        .dom(`[data-test-my-meals] [data-test-count="${LUNCH_ID}"]`)
        .hasText('1');
      assert.dom(`[data-test-sure="${LUNCH_ID}"]`).hasAria('pressed', 'true');

      log.clear();
      await click(`[data-test-sure="${LUNCH_ID}"]`);
      assert.deepEqual(await log.sent(), ['POST meal-entries/undo']);
      assert.deepEqual(undos, [
        { meal_session_id: LUNCH_ID, served_on: '2026-11-21' },
      ]);
      assert.dom(`[data-test-my-default="${LUNCH_ID}"]`).hasText('· default');
      assert.dom(`[data-test-sure="${LUNCH_ID}"]`).hasAria('pressed', 'false');
    },
  );
});
