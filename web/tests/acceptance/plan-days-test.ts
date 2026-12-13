import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  HIJAM_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  mealMonth,
  mealMonthApi,
  planMealsApi,
  saveMealsApi,
  plannedMealsApi,
  plannedRun,
  todayMember,
  todaysMeals,
  todaysMealsApi,
  undoMealsApi,
  type MealPlanFields,
  type MealUndoFields,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | plan days', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: member plans three days away', async function (assert) {
    // GIVEN Maruf (a member) is on Home on 21 Nov; lunch and dinner read 1
    // WHEN  he opens Plan days…, chooses Not eating, Next 3 days from today
    //       with both sessions, and saves
    // THEN  one plan is sent, from 21 to 23 Nov, not eating, in lunch and
    //       dinner; nothing was skipped, so the popup closes, and lunch and
    //       dinner read 0 with ✗ pressed, from its answer
    const plans: MealPlanFields[] = [];
    const log = requestLog();
    const away = todayMember(
      MARUF_ID,
      'Maruf',
      ['0.0', '0'],
      ['0.0', '0'],
      '0',
    );
    away.meals = away.meals.map((meal) => ({ ...meal, sure: true }));
    worker.use(
      log.handler,
      loggedInAs('member'),
      todaysMealsApi(
        todaysMeals({
          members: [
            todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
          ],
          my_membership_id: MARUF_ID,
        }),
      ),
      planMealsApi(
        [todaysMeals({ members: [away], my_membership_id: MARUF_ID })],
        plans,
      ),
      plannedMealsApi(),
    );
    await visit('/');
    log.clear();

    await click('[data-test-plan-days]');
    await click('[data-test-plan-not-eating]');
    await click('[data-test-plan-for="days"]');
    await click('[data-test-plan-save]');

    assert.deepEqual(await log.sent(), [
      'GET meal-entries/planned',
      'POST meal-entries/plan',
    ]);
    assert.deepEqual(plans, [
      {
        served_on: '2026-11-21',
        until: '2026-11-23',
        eating: false,
        sessions: [
          { meal_session_id: LUNCH_ID },
          { meal_session_id: DINNER_ID },
        ],
      },
    ]);
    assert.dom('[data-test-plan-dialog]').doesNotExist();
    for (const id of [LUNCH_ID, DINNER_ID]) {
      assert.dom(`[data-test-my-meals] [data-test-count="${id}"]`).hasText('0');
      assert.dom(`[data-test-not-eating="${id}"]`).hasAria('pressed', 'true');
    }
  });

  test('acceptance: member changes a planned run', async function (assert) {
    // GIVEN Maruf (a member) is on Home on 21 Nov, not eating lunch and
    //       dinner planned for 27–29 Nov
    // WHEN  he opens Plan days…, edits that run to eating lunch only and
    //       saves; then opens Plan days… again and clears the dinner run
    // THEN  the list is read when the popup opens and after each change;
    //       Edit fills the form with the run; Save sends one plan for lunch;
    //       Clear sends one undo for dinner over the run's days
    const plans: MealPlanFields[] = [];
    const undos: MealUndoFields[] = [];
    const log = requestLog();
    const away = plannedRun('2026-11-27', '2026-11-29', [
      [LUNCH_ID, '0.0'],
      [DINNER_ID, '0.0'],
    ]);
    const lunchOnly = plannedRun('2026-11-27', '2026-11-29', [
      [LUNCH_ID, '1.0'],
    ]);
    const dinnerAway = plannedRun('2026-11-27', '2026-11-29', [
      [DINNER_ID, '0.0'],
    ]);
    const today = todaysMeals({
      members: [
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
      ],
      my_membership_id: MARUF_ID,
    });
    worker.use(
      log.handler,
      loggedInAs('member'),
      todaysMealsApi(today),
      plannedMealsApi([away], [lunchOnly, dinnerAway], [lunchOnly]),
      planMealsApi([today], plans),
      undoMealsApi([today], undos),
    );
    await visit('/');
    log.clear();

    await click('[data-test-plan-days]');
    assert
      .dom(`[data-test-planned-run="${away.id}"]`)
      .hasText('✗ Not eating · 27–29 Nov · Lunch, Dinner Edit Clear');
    await click(`[data-test-planned-edit="${away.id}"]`);
    assert.dom('[data-test-plan-not-eating]').hasAria('pressed', 'true');
    assert.dom(`[data-test-plan-session="${LUNCH_ID}"]`).isChecked();
    assert.dom(`[data-test-plan-session="${DINNER_ID}"]`).isChecked();
    assert.dom('[data-test-plan-from]').hasValue('2026-11-27');
    assert.dom('[data-test-plan-for="days"]').hasAria('pressed', 'true');
    assert.dom('[data-test-plan-days-count]').hasValue('3');
    await click(`[data-test-plan-session="${DINNER_ID}"]`);
    await click('[data-test-plan-eating]');
    await click('[data-test-plan-save]');
    assert.deepEqual(plans, [
      {
        served_on: '2026-11-27',
        until: '2026-11-29',
        eating: true,
        sessions: [{ meal_session_id: LUNCH_ID }],
      },
    ]);
    assert.dom('[data-test-plan-dialog]').doesNotExist();

    await click('[data-test-plan-days]');
    assert
      .dom(`[data-test-planned-run="${lunchOnly.id}"]`)
      .includesText('✓ Eating · 27–29 Nov · Lunch');
    assert
      .dom(`[data-test-planned-run="${dinnerAway.id}"]`)
      .includesText('✗ Not eating · 27–29 Nov · Dinner');
    await click(`[data-test-planned-clear="${dinnerAway.id}"]`);
    assert.deepEqual(undos, [
      {
        served_on: '2026-11-27',
        until: '2026-11-29',
        meal_session_ids: [DINNER_ID],
      },
    ]);
    assert.dom(`[data-test-planned-run="${dinnerAway.id}"]`).doesNotExist();
    assert.deepEqual(await log.sent(), [
      'GET meal-entries/planned',
      'POST meal-entries/plan',
      'GET meal-entries/planned',
      'POST meal-entries/undo',
      'GET meal-entries/planned',
    ]);
  });
  test("acceptance: a plan stops at the month's end", async function (assert) {
    // GIVEN Maruf (a member) is on Home on 26 Nov; the API sets meals up to
    //       30 Nov
    // WHEN  he opens Plan days…, chooses Next N days, types 10, and saves
    // THEN  From can't pass 30 Nov; the days read 5; one plan is sent from
    //       26 to 30 Nov
    const plans: MealPlanFields[] = [];
    const today = todaysMeals({
      date: '2026-11-26',
      last_day: '2026-11-30',
      members: [
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
      ],
      my_membership_id: MARUF_ID,
    });
    worker.use(
      loggedInAs('member'),
      todaysMealsApi(today),
      planMealsApi([today], plans),
      plannedMealsApi(),
    );
    await visit('/');

    await click('[data-test-plan-days]');
    await click('[data-test-plan-for="days"]');
    await fillIn('[data-test-plan-days-count]', '10');

    assert.dom('[data-test-plan-from]').hasAttribute('max', '2026-11-30');
    assert.dom('[data-test-plan-days-count]').hasValue('5');
    await click('[data-test-plan-save]');
    assert.deepEqual(
      plans.map((plan) => [plan.served_on, plan.until]),
      [['2026-11-26', '2026-11-30']],
    );
  });

  test('acceptance: manager plans for chosen members from Meals', async function (assert) {
    // GIVEN Hijam (manager) is on Meals on 26 Nov; today's lunch is
    //       confirmed
    // WHEN  he opens Plan days, chooses Chosen members, ticks Maruf and
    //       Rabbi, Not eating, Next 3 days, and saves
    // THEN  one plan is sent with both ids; the popup stays open with the
    //       confirmed lunch skipped for each, by name, and the Planned list
    //       (read again after the plan, B83); the grid shows ✗ for both at
    //       dinner from the answer; the grid and today are not read again
    const plans: MealPlanFields[] = [];
    const log = requestLog();
    const today = todaysMeals({
      date: '2026-11-26',
      members: [
        todayMember(HIJAM_ID, 'Hijam Shusil', ['1.0', '0'], ['1.0', '0'], '2'),
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
        todayMember(RABBI_ID, 'Rabbi Hasan', ['1.0', '0'], ['1.0', '0'], '2'),
      ],
      my_membership_id: HIJAM_ID,
    });
    const notEating = (membership_id: string) => ({
      membership_id,
      meal_session_id: DINNER_ID,
      served_on: '2026-11-26',
      own: '0.0',
      guests: '0.0',
      sure: true,
      is_default: false,
    });
    worker.use(
      log.handler,
      loggedInAs('manager'),
      todaysMealsApi(today),
      mealMonthApi(mealMonth({ today: '2026-11-26' })),
      planMealsApi([today], plans, {
        saved: 10,
        skipped: [MARUF_ID, RABBI_ID].map((membership_id) => ({
          membership_id,
          meal_session_id: LUNCH_ID,
          served_on: '2026-11-26',
          reason: 'confirmed' as const,
        })),
        month: {
          month: '2026-11-01',
          cells: [notEating(MARUF_ID), notEating(RABBI_ID)],
          day_totals: [{ served_on: '2026-11-26', total: '1.0' }],
          column_totals: [],
          total: '1.0',
        },
      }),
      plannedMealsApi(),
    );
    await visit('/meals');
    log.clear();

    await click('[data-test-plan-days]');
    await click('[data-test-plan-whose="chosen"]');
    await click(`[data-test-plan-member="${MARUF_ID}"]`);
    await click(`[data-test-plan-member="${RABBI_ID}"]`);
    await click('[data-test-plan-not-eating]');
    await click('[data-test-plan-for="days"]');
    await click('[data-test-plan-save]');

    assert.deepEqual(plans, [
      {
        served_on: '2026-11-26',
        until: '2026-11-28',
        eating: false,
        sessions: [
          { meal_session_id: LUNCH_ID },
          { meal_session_id: DINNER_ID },
        ],
        membership_ids: [MARUF_ID, RABBI_ID],
      },
    ]);
    assert
      .dom('[data-test-plan-skipped]')
      .hasText(
        'Saved 10. Skipped: Maruf, Lunch, 26 Nov, confirmed · Rabbi Hasan, Lunch, 26 Nov, confirmed',
      );
    assert.dom('[data-test-planned-none]').exists();
    for (const id of [MARUF_ID, RABBI_ID]) {
      assert
        .dom(
          `[data-test-cell="${id}:${DINNER_ID}:2026-11-26"] [data-test-not-eating-mark]`,
        )
        .exists();
    }
    assert.deepEqual(await log.sent(), [
      'GET meal-entries/planned',
      'POST meal-entries/plan',
      'GET meal-entries/planned',
    ]);
  });

  test('acceptance: a plan updates the grid with nothing read again', async function (assert) {
    // GIVEN Hijam (manager) is on Meals on 21 Nov
    // WHEN  he plans Maruf not eating lunch and dinner for the next 3 days
    // THEN  Maruf's cells show ✗, and the day totals, his Month row and the
    //       month's total are the answer's; the only request is the POST
    const log = requestLog();
    const today = todaysMeals({
      members: [
        todayMember(HIJAM_ID, 'Hijam Shusil', ['1.0', '0'], ['1.0', '0'], '2'),
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
      ],
      my_membership_id: HIJAM_ID,
    });
    const days = ['2026-11-21', '2026-11-22', '2026-11-23'];
    const sessions = [LUNCH_ID, DINNER_ID];
    worker.use(
      log.handler,
      loggedInAs('manager'),
      todaysMealsApi(today),
      mealMonthApi(mealMonth()),
      planMealsApi([today], [], {
        saved: 6,
        month: {
          month: '2026-11-01',
          cells: days.flatMap((served_on) =>
            sessions.map((meal_session_id) => ({
              membership_id: MARUF_ID,
              meal_session_id,
              served_on,
              own: '0.0',
              guests: '0.0',
              sure: true,
              is_default: false,
            })),
          ),
          day_totals: [
            { served_on: '2026-11-21', total: '4.0' },
            { served_on: '2026-11-22', total: '0' },
            { served_on: '2026-11-23', total: '0' },
          ],
          column_totals: sessions.map((meal_session_id) => ({
            membership_id: MARUF_ID,
            meal_session_id,
            total: '20.0',
          })),
          total: '120.0',
        },
      }),
      plannedMealsApi(),
    );
    await visit('/meals');
    log.clear();

    await click('[data-test-plan-days]');
    await click('[data-test-plan-whose="chosen"]');
    await click(`[data-test-plan-member="${MARUF_ID}"]`);
    await click('[data-test-plan-not-eating]');
    await click('[data-test-plan-for="days"]');
    await click('[data-test-plan-save]');

    for (const day of days) {
      for (const session of sessions) {
        assert
          .dom(
            `[data-test-cell="${MARUF_ID}:${session}:${day}"] [data-test-not-eating-mark]`,
          )
          .exists();
      }
    }
    assert.dom('[data-test-day-total="2026-11-21"]').hasText('4');
    assert
      .dom(`[data-test-column-total="${MARUF_ID}:${LUNCH_ID}"]`)
      .hasText('20');
    assert.dom('[data-test-month-total]').hasText('120');
    assert.deepEqual(await log.sent(), [
      'GET meal-entries/planned',
      'POST meal-entries/plan',
    ]);
  });

  test("acceptance: manager clears a member's plan from Meals", async function (assert) {
    // GIVEN Hijam (manager) is on Meals on 21 Nov; Maruf planned not eating
    //       lunch 27–28 Nov
    // WHEN  he opens Plan days, chooses Everyone, and clears Maruf's run
    // THEN  "Maruf" heads his ✗ run; one undo is sent naming Maruf for the
    //       run's days and lunch; the run leaves the list
    const undos: MealUndoFields[] = [];
    const away = plannedRun('2026-11-27', '2026-11-28', [[LUNCH_ID, '0.0']]);
    const today = todaysMeals({
      members: [
        todayMember(HIJAM_ID, 'Hijam Shusil', ['1.0', '0'], ['1.0', '0'], '2'),
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
      ],
      my_membership_id: HIJAM_ID,
    });
    worker.use(
      loggedInAs('manager'),
      todaysMealsApi(today),
      mealMonthApi(mealMonth()),
      plannedMealsApi([away], []),
      undoMealsApi([today], undos),
    );
    await visit('/meals');

    await click('[data-test-plan-days]');
    await click('[data-test-plan-whose="everyone"]');
    assert
      .dom(`[data-test-planned-member="${MARUF_ID}"]`)
      .includesText('Maruf');
    assert
      .dom(
        `[data-test-planned-member="${MARUF_ID}"] [data-test-planned-run="${away.id}"]`,
      )
      .includesText('✗ Not eating · 27–28 Nov · Lunch');
    await click(`[data-test-planned-clear="${away.id}"]`);

    assert.deepEqual(undos, [
      {
        served_on: '2026-11-27',
        until: '2026-11-28',
        meal_session_ids: [LUNCH_ID],
        membership_ids: [MARUF_ID],
      },
    ]);
    assert.dom(`[data-test-planned-run="${away.id}"]`).doesNotExist();
  });

  test("after I change my own later day on the grid, Home reads today's meals again", async function (assert) {
    // GIVEN Rabbi (owner) opened Home, then Meals, on 21 Nov
    // WHEN  he sets his own lunch on 23 Nov, or Maruf's, on the grid, then
    //       goes back to Home
    // THEN  after his own, today's meals are read again (its last planned
    //       day may have changed); after Maruf's, they aren't
    const cases: Array<[string, boolean]> = [
      [RABBI_ID, true],
      [MARUF_ID, false],
    ];
    for (const [whose, readAgain] of cases) {
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('owner'),
        mealMonthApi(mealMonth()),
        saveMealsApi({ member_total: '1', cook_for: '0', cook_for_total: '0' }),
      );
      await visit('/');
      await click('[data-test-nav-meals]');
      log.clear();

      await click(`[data-test-cell="${whose}:${LUNCH_ID}:2026-11-23"]`);
      await click('[data-test-meal-dialog] [data-test-more="own"]');
      await click('[data-test-meal-save]');
      await click('[data-test-nav-home]');

      assert.strictEqual(
        (await log.sent()).includes('GET meals/today'),
        readAgain,
        whose,
      );
    }
  });
});
