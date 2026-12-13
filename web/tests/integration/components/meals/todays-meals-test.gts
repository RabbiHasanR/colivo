import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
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

  test("shows which sessions are confirmed, and a manager's button to confirm today", async function (assert) {
    // GIVEN today Rabbi confirmed lunch; dinner waits
    // WHEN  a manager sees Today's meals on Home
    // THEN  it reads "Lunch confirmed by Rabbi · Dinner waiting", with
    //       Confirm today's meals beside it (B68)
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
    assert
      .dom('[data-test-todays-meals] [data-test-confirm-all]')
      .hasText("Confirm today's meals");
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
  test("a manager's member cell opens the meal popup for today with its counts", async function (assert) {
    // GIVEN today (21 Nov) Maruf has dinner 1 with a guest
    // WHEN  a manager clicks his dinner in Today's meals
    // THEN  the meal popup opens for Maruf's dinner today, at Own 1 and
    //       Guests 1
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const today = todaysMeals({
      members: [todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['1', '1'], '2')],
    });
    await render(
      <template><TodaysMeals @today={{today}} @canManage={{true}} /></template>,
    );

    await click(`[data-test-meal-open="${MARUF_ID}:${DINNER_ID}"]`);

    assert
      .dom('[data-test-meal-dialog]')
      .containsText('Maruf · Dinner · 21 Nov');
    assert.dom('[data-test-meal-dialog] [data-test-count="own"]').hasText('1');
    assert
      .dom('[data-test-meal-dialog] [data-test-count="guests"]')
      .hasText('1');
  });
  test("a member's Today's meals opens nothing", async function (assert) {
    // GIVEN today Maruf has dinner 1 and dinner has a home guest
    // WHEN  a member sees Today's meals
    // THEN  no meal and no home guests cell opens: they use My meals today
    const today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '0'),
        todaySession(DINNER_ID, 'Dinner', '2', { home_guests: 1 }),
      ],
      members: [todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['1', '0'], '1')],
    });

    await render(<template><TodaysMeals @today={{today}} /></template>);

    assert.dom('[data-test-meal-open]').doesNotExist();
    assert.dom('[data-test-home-guests-open]').doesNotExist();
  });
  test("a manager's Home guests cell opens today's home guests popup with each session's count", async function (assert) {
    // GIVEN today (21 Nov) lunch has no home guests and dinner has 1
    // WHEN  a manager clicks dinner's Home guests in Today's meals
    // THEN  the home guests popup opens for today, at lunch 0 and dinner 1
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '0'),
        todaySession(DINNER_ID, 'Dinner', '1', { home_guests: 1 }),
      ],
      members: [todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0')],
    });
    await render(
      <template><TodaysMeals @today={{today}} @canManage={{true}} /></template>,
    );

    await click(`[data-test-home-guests-open="${DINNER_ID}"]`);

    assert
      .dom('[data-test-home-guests-dialog]')
      .containsText('Home guests · 21 Nov');
    assert
      .dom(`[data-test-home-guests-dialog] [data-test-count="${LUNCH_ID}"]`)
      .hasText('0');
    assert
      .dom(`[data-test-home-guests-dialog] [data-test-count="${DINNER_ID}"]`)
      .hasText('1');
  });

  test('says who is away from today, and nothing when nobody is', async function (assert) {
    // GIVEN Maruf is away 20-23 Nov, today included, and Rabbi isn't; or
    //       nobody is
    // WHEN  Today's meals is rendered
    // THEN  it says "Away: Maruf, 20–23 Nov"; with nobody away, no line
    const maruf = todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0');
    const rabbi = todayMember(
      RABBI_ID,
      'Rabbi Hasan',
      ['1', '0'],
      ['1', '0'],
      '2',
    );
    const away = todaysMeals({
      members: [{ ...maruf, away_until: '2026-11-23' }, rabbi],
      away: [
        {
          id: 'away-1',
          membership_id: MARUF_ID,
          first_day: '2026-11-20',
          last_day: '2026-11-23',
        },
      ],
    });
    const home = todaysMeals({ members: [maruf, rabbi] });

    await render(<template><TodaysMeals @today={{away}} /></template>);
    assert.dom('[data-test-away-today]').hasText('Away: Maruf, 20–23 Nov');

    await render(<template><TodaysMeals @today={{home}} /></template>);
    assert.dom('[data-test-away-today]').doesNotExist();
  });
});
