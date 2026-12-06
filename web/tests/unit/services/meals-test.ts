import { module, test } from 'qunit';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import type MealsService from 'colivo-web/services/meals';
import { mealIn } from 'colivo-web/utils/meals';
import {
  LUNCH_ID,
  MARUF_ID,
  saveMealsApi,
  todayMember,
  todaysMeals,
  todaysMealsApi,
} from 'colivo-web/tests/helpers/meals';

interface Owner {
  lookup(name: string): unknown;
}

function mealsService(owner: Owner): MealsService {
  return owner.lookup('service:meals') as MealsService;
}

module('Unit | Service | meals', function (hooks) {
  setupTest(hooks);
  setupMsw(hooks);

  const days: [string, string, string][] = [
    // [case, the date saved, Maruf's lunch on Home after]
    ['today', '2026-11-21', '1'],
    ['another day', '2026-11-20', '0'],
  ];
  for (const [name, servedOn, lunch] of days) {
    test(`a save from the grid changes Home's meals only for today (${name})`, async function (assert) {
      // GIVEN Home read today's meals (21 Nov): Maruf's lunch is 0
      // WHEN  his lunch is saved as 1 from the grid, for a date
      // THEN  Home shows lunch 1 when the date is today, else still 0
      worker.use(
        todaysMealsApi(
          todaysMeals({
            members: [
              todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0'),
            ],
          }),
        ),
        saveMealsApi({ member_total: '1', cook_for: '1', cook_for_total: '1' }),
      );
      const meals = mealsService(this.owner);
      await meals.readToday();

      await meals.saveMeals({
        membership_id: MARUF_ID,
        meal_session_id: LUNCH_ID,
        served_on: servedOn,
        own: '1',
        guests: '0',
      });

      const maruf = meals.today?.members[0] ?? { meals: [] };
      assert.strictEqual(mealIn(maruf, { id: LUNCH_ID }).own, lunch);
    });
  }
});
