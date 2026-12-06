import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  gridMember,
  mealMonth,
  novemberDays,
} from 'colivo-web/tests/helpers/meals';
import MealGrid from 'colivo-web/components/meals/meal-grid';

/** November with Maruf's lunch and guest on 20 Nov, Rabbi's half dinner today. */
const november = mealMonth({
  entries: [
    {
      membership_id: MARUF_ID,
      meal_session_id: LUNCH_ID,
      served_on: '2026-11-20',
      own: '1.0',
      guests: '1.0',
    },
    {
      membership_id: RABBI_ID,
      meal_session_id: DINNER_ID,
      served_on: '2026-11-21',
      own: '0.5',
      guests: '0.0',
    },
  ],
  day_totals: novemberDays().map((served_on) => ({
    served_on,
    total: { '2026-11-20': '2.0', '2026-11-21': '0.5' }[served_on] ?? '0.0',
  })),
  column_totals: [
    { membership_id: MARUF_ID, meal_session_id: LUNCH_ID, total: '2.0' },
    { membership_id: RABBI_ID, meal_session_id: DINNER_ID, total: '0.5' },
  ],
  total: '2.5',
});

module('Integration | Component | meals/meal-grid', function (hooks) {
  setupRenderingTest(hooks);

  test("shows a row per date, a column per member and session, each cell's meals and the totals", async function (assert) {
    // GIVEN November: Maruf had lunch with a guest on 20 Nov; Rabbi has half
    //       a dinner today (21 Nov); the API's totals
    // WHEN  the meal grid is rendered
    // THEN  30 dates ("21 Nov · today"), columns "Maruf L" …, cells "1+1",
    //       "0.5" and "0", the day totals, the Month row and the month's total
    await render(<template><MealGrid @grid={{november}} /></template>);

    assert.dom('[data-test-day]').exists({ count: 30 });
    assert.dom('[data-test-day="2026-11-20"]').hasText('20 Nov');
    assert.dom('[data-test-day="2026-11-21"]').hasText('21 Nov · today');
    assert.dom('[data-test-column]').exists({ count: 6 });
    assert.dom(`[data-test-column="${MARUF_ID}:lunch"]`).hasText('Maruf L');
    assert.dom(`[data-test-column="${RABBI_ID}:dinner"]`).hasText('Rabbi D');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:lunch:2026-11-20"]`)
      .hasText('1+1');
    assert
      .dom(`[data-test-cell="${RABBI_ID}:dinner:2026-11-21"]`)
      .hasText('0.5');
    assert.dom(`[data-test-cell="${MARUF_ID}:dinner:2026-11-20"]`).hasText('0');
    assert.dom('[data-test-day-total="2026-11-20"]').hasText('2');
    assert.dom(`[data-test-column-total="${MARUF_ID}:lunch"]`).hasText('2');
    assert.dom(`[data-test-column-total="${MARUF_ID}:dinner"]`).hasText('0');
    assert.dom('[data-test-month-total]').hasText('2.5');
  });

  test("shows — on a day a member didn't live in the home, and it doesn't open", async function (assert) {
    // GIVEN Maruf moved in on 10 Nov
    // WHEN  November's grid is rendered
    // THEN  his cells on 9 Nov show "—" and can't be opened; 10 Nov shows 0
    const movedIn = mealMonth({
      members: [gridMember(MARUF_ID, 'Maruf', undefined, novemberDays(10))],
    });

    await render(<template><MealGrid @grid={{movedIn}} /></template>);

    assert.dom(`[data-test-cell="${MARUF_ID}:lunch:2026-11-09"]`).hasText('—');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:lunch:2026-11-09"]`)
      .doesNotMatchSelector('button');
    assert.dom(`[data-test-cell="${MARUF_ID}:lunch:2026-11-10"]`).hasText('0');
  });
});
