import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  todaySession,
  todayMember,
  todaysMeals,
} from 'colivo-web/tests/helpers/meals';
import TodaysMeals from 'colivo-web/components/meals/todays-meals';

module('Integration | Component | meals/todays-meals', function (hooks) {
  setupRenderingTest(hooks);

  test("shows each member's meals, their totals and Cook for per session", async function (assert) {
    // GIVEN today (21 Nov): Maruf has no lunch and dinner with a guest,
    //       Rabbi lunch and half a dinner; the API's totals and Cook for
    // WHEN  Today's meals is rendered
    // THEN  a column per session, a row per member with their meals and
    //       total, and a Cook for row, as the API counted them
    const today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '1.0'),
        todaySession(DINNER_ID, 'Dinner', '2.5'),
      ],
      cook_for_total: '3.5',
      members: [
        todayMember(MARUF_ID, 'Maruf', ['0.0', '0.0'], ['1.0', '1.0'], '2.0'),
        todayMember(
          RABBI_ID,
          'Rabbi Hasan',
          ['1.0', '0.0'],
          ['0.5', '0.0'],
          '1.5',
        ),
      ],
    });

    await render(<template><TodaysMeals @today={{today}} /></template>);

    assert
      .dom('[data-test-todays-meals-title]')
      .hasText("Today's meals · 21 Nov");
    assert.dom('[data-test-session-head]').exists({ count: 2 });
    assert.dom(`[data-test-session-head="${LUNCH_ID}"]`).hasText('Lunch');
    assert.dom(`[data-test-session-head="${DINNER_ID}"]`).hasText('Dinner');
    assert.dom(`[data-test-member-name="${MARUF_ID}"]`).hasText('Maruf');
    assert.dom(`[data-test-meal="${MARUF_ID}:${LUNCH_ID}"]`).hasText('0');
    assert.dom(`[data-test-meal="${MARUF_ID}:${DINNER_ID}"]`).hasText('1+1');
    assert.dom(`[data-test-member-total="${MARUF_ID}"]`).hasText('2');
    assert.dom(`[data-test-meal="${RABBI_ID}:${LUNCH_ID}"]`).hasText('1');
    assert.dom(`[data-test-meal="${RABBI_ID}:${DINNER_ID}"]`).hasText('0.5');
    assert.dom(`[data-test-member-total="${RABBI_ID}"]`).hasText('1.5');
    assert.dom(`[data-test-cook-for="${LUNCH_ID}"]`).hasText('1');
    assert.dom(`[data-test-cook-for="${DINNER_ID}"]`).hasText('2.5');
    assert.dom('[data-test-cook-for-total]').hasText('3.5');
  });

  test('shows the home guests of each session and in all', async function (assert) {
    // GIVEN 1 home guest at dinner today, none at lunch
    // WHEN  Today's meals is rendered
    // THEN  a Home guests row reads 0, 1 and 1 in all
    const today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '0'),
        todaySession(DINNER_ID, 'Dinner', '1', { home_guests: 1 }),
      ],
      home_guests_total: 1,
    });

    await render(<template><TodaysMeals @today={{today}} /></template>);

    assert.dom(`[data-test-home-guests="${LUNCH_ID}"]`).hasText('0');
    assert.dom(`[data-test-home-guests="${DINNER_ID}"]`).hasText('1');
    assert.dom('[data-test-home-guests-total]').hasText('1');
  });

  test("shows which sessions are confirmed, and a manager's link to confirm the waiting one", async function (assert) {
    // GIVEN today Rabbi confirmed lunch; dinner waits
    // WHEN  a manager sees Today's meals on Home
    // THEN  it reads "Lunch confirmed by Rabbi · Dinner waiting", with
    //       "Confirm dinner ›" opening Meals
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '0', {
          confirmed_by: 'Rabbi Hasan',
          confirmed_at: '2026-11-21T14:10:00+06:00',
        }),
        todaySession(DINNER_ID, 'Dinner', '0'),
      ],
    });

    await render(
      <template><TodaysMeals @today={{today}} @canManage={{true}} /></template>,
    );

    assert
      .dom('[data-test-meals-status]')
      .hasText('Lunch confirmed by Rabbi · Dinner waiting');
    assert.dom('[data-test-confirm-link]').hasText('Confirm dinner ›');
    assert.dom('[data-test-confirm-link]').hasAttribute('href', '/meals');
  });

  test('shows when each session closes under its heading', async function (assert) {
    // GIVEN Lunch closes at 12:00 and Dinner at 6:00 pm
    // WHEN  Today's meals is rendered
    // THEN  "closes 12:00 pm" is under Lunch and "closes 6:00 pm" under Dinner
    const today = todaysMeals();

    await render(<template><TodaysMeals @today={{today}} /></template>);

    assert
      .dom(`[data-test-session-closes="${LUNCH_ID}"]`)
      .hasText('closes 12:00 pm');
    assert
      .dom(`[data-test-session-closes="${DINNER_ID}"]`)
      .hasText('closes 6:00 pm');
  });

  test('shows a tick next to the meals of a member who is eating', async function (assert) {
    // GIVEN today Maruf ticked "✓ I'm eating" on his lunch (1); Rabbi
    //       has lunch 1, not ticked
    // WHEN  Today's meals is rendered
    // THEN  Maruf's lunch reads "1 ✓"; Rabbi's reads "1"
    const maruf = todayMember(
      MARUF_ID,
      'Maruf',
      ['1.0', '0.0'],
      ['0', '0'],
      '1',
    );
    const today = todaysMeals({
      members: [
        {
          ...maruf,
          meals: maruf.meals.map((meal) =>
            meal.meal_session_id === LUNCH_ID ? { ...meal, sure: true } : meal,
          ),
        },
        todayMember(RABBI_ID, 'Rabbi Hasan', ['1.0', '0.0'], ['0', '0'], '1'),
      ],
    });

    await render(<template><TodaysMeals @today={{today}} /></template>);

    assert.dom(`[data-test-meal="${MARUF_ID}:${LUNCH_ID}"]`).hasText('1 ✓');
    assert.dom(`[data-test-meal="${RABBI_ID}:${LUNCH_ID}"]`).hasText('1');
  });

  test('shows a cross next to the meals of a member who is not eating', async function (assert) {
    // GIVEN today Maruf said he is not eating lunch (0, marked); Rabbi has
    //       lunch 0, unmarked
    // WHEN  Today's meals is rendered
    // THEN  Maruf's lunch reads "0 ✗", for screen readers "not eating";
    //       Rabbi's reads "0"
    const maruf = todayMember(
      MARUF_ID,
      'Maruf',
      ['0.0', '0.0'],
      ['0', '0'],
      '0',
    );
    maruf.meals[0]!.sure = true;
    const today = todaysMeals({
      members: [
        maruf,
        todayMember(RABBI_ID, 'Rabbi Hasan', ['0.0', '0.0'], ['0', '0'], '0'),
      ],
    });

    await render(<template><TodaysMeals @today={{today}} /></template>);

    assert.dom(`[data-test-meal="${MARUF_ID}:${LUNCH_ID}"]`).hasText('0 ✗');
    assert
      .dom(
        `[data-test-meal="${MARUF_ID}:${LUNCH_ID}"] [data-test-not-eating-mark]`,
      )
      .hasAria('label', 'not eating');
    assert.dom(`[data-test-meal="${RABBI_ID}:${LUNCH_ID}"]`).hasText('0');
  });

  test('a default count reads "1, default"', async function (assert) {
    // GIVEN today Maruf's lunch is his default 1; his dinner 1 was set
    // WHEN  Today's meals is rendered
    // THEN  his lunch reads "1, default" (muted, the words for screen
    //       readers) and his dinner just 1
    const maruf = todayMember(
      MARUF_ID,
      'Maruf',
      ['1.0', '0.0'],
      ['1.0', '0.0'],
      '2.0',
    );
    maruf.meals[0]!.is_default = true;
    const today = todaysMeals({ members: [maruf] });

    await render(<template><TodaysMeals @today={{today}} /></template>);

    assert
      .dom(`[data-test-meal="${MARUF_ID}:${LUNCH_ID}"]`)
      .hasText('1, default');
    assert.dom(`[data-test-meal="${MARUF_ID}:${DINNER_ID}"]`).hasText('1');
  });
});
