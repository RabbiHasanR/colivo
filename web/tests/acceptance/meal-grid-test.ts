import { module, test } from 'qunit';
import { click, currentURL, select, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  HIJAM_ID,
  LUNCH_ID,
  MARUF_ID,
  gridMember,
  mealMonth,
  mealMonthApi,
  saveHomeGuestsApi,
  saveMealsApi,
  type MealDayFields,
  todayMember,
  todaysMeals,
  todaysMealsApi,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | meal grid', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test("acceptance: manager changes a member's past meals from the grid", async function (assert) {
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

    await click(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`);
    await click('[data-test-meal-dialog] [data-test-more="own"]');
    await click('[data-test-meal-dialog] [data-test-more="own"]');
    await click('[data-test-meal-dialog] [data-test-more="guests"]');
    await click('[data-test-meal-dialog] [data-test-more="guests"]');
    await click('[data-test-meal-save]');

    assert.deepEqual(await log.sent(), ['PUT meal-entries']);
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`)
      .hasText('1+1');
    assert.dom('[data-test-day-total="2026-11-20"]').hasText('2');
    assert
      .dom(`[data-test-column-total="${MARUF_ID}:${LUNCH_ID}"]`)
      .hasText('2');
    assert.dom('[data-test-month-total]').hasText('2');
  });

  test("acceptance: manager sets two sessions' home guests in one save", async function (assert) {
    // GIVEN a manager is on Meals on 21 Nov; no home guests yet
    // WHEN  they open 21 Nov's Home guests, add one at lunch and one at
    //       dinner, and save
    // THEN  one save is sent with both sessions and nothing read after it;
    //       the day's Home guests read "1 · 1" and the Month row 2
    const log = requestLog();
    const sent: MealDayFields[] = [];
    worker.use(
      log.handler,
      loggedInAs('manager'),
      mealMonthApi(mealMonth()),
      saveHomeGuestsApi(
        {
          cook_for: '1',
          cook_for_total: '2',
          day_home_guests: 2,
          home_guests_total: 2,
        },
        sent,
      ),
    );
    await visit('/meals');
    log.clear();

    await click('[data-test-home-guests="2026-11-21"]');
    await click(
      `[data-test-home-guests-dialog] [data-test-more="${LUNCH_ID}"]`,
    );
    await click(
      `[data-test-home-guests-dialog] [data-test-more="${DINNER_ID}"]`,
    );
    await click('[data-test-home-guests-save]');

    assert.deepEqual(await log.sent(), ['PUT meal-days']);
    assert.deepEqual(sent, [
      {
        served_on: '2026-11-21',
        sessions: [
          { meal_session_id: LUNCH_ID, home_guests: 1 },
          { meal_session_id: DINNER_ID, home_guests: 1 },
        ],
      },
    ]);
    assert.dom('[data-test-home-guests="2026-11-21"]').hasText('1 · 1');
    assert.dom('[data-test-home-guests-total]').hasText('2');
  });

  test('after changing my lunch on Home, the grid shows it', async function (assert) {
    // GIVEN Maruf (member) saw November's grid on 21 Nov, his lunch today 0
    // WHEN  he sets his lunch to 1 on Home, then opens Meals again
    // THEN  only the save was sent, and Meals read the open requests
    //       (always fresh, B88); the grid shows his lunch 1 and the totals
    //       from its answer
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member', { id: MARUF_ID }),
      todaysMealsApi(
        todaysMeals({
          members: [
            todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0'),
          ],
          my_membership_id: MARUF_ID,
        }),
      ),
      mealMonthApi(mealMonth()),
      saveMealsApi({
        member_total: '1',
        cook_for: '1',
        cook_for_total: '1',
        day_total: '1',
        column_total: '1',
        month_total: '1',
      }),
    );
    await visit('/meals');
    await visit('/');
    log.clear();

    await Promise.all([
      click(`[data-test-my-meals] [data-test-more="${LUNCH_ID}"]`),
      click(`[data-test-my-meals] [data-test-more="${LUNCH_ID}"]`),
    ]);
    await click('[data-test-nav-meals]');

    assert.deepEqual(await log.sent(), [
      'PUT meal-entries',
      'GET meal-change-requests',
    ]);
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-21"]`)
      .hasText('1');
    assert.dom('[data-test-day-total="2026-11-21"]').hasText('1');
    assert
      .dom(`[data-test-column-total="${MARUF_ID}:${LUNCH_ID}"]`)
      .hasText('1');
    assert.dom('[data-test-month-total]').hasText('1');
  });

  test("choosing October on the grid shows October's meals", async function (assert) {
    // GIVEN the home started in October; a manager sees November's grid;
    //       Maruf had lunch on 2 Oct
    // WHEN  they choose October 2026
    // THEN  the grid shows October's days and Maruf's lunch, and the URL
    //       names the month
    const october = Array.from(
      { length: 31 },
      (_, n) => `2026-10-${String(n + 1).padStart(2, '0')}`,
    );
    const months = ['2026-10-01', '2026-11-01'];
    worker.use(
      loggedInAs('manager'),
      mealMonthApi(
        mealMonth({ months }),
        mealMonth({
          month: '2026-10-01',
          months,
          members: [gridMember(MARUF_ID, 'Maruf', undefined, october)],
          entries: [
            {
              membership_id: MARUF_ID,
              meal_session_id: LUNCH_ID,
              served_on: '2026-10-02',
              own: '1.0',
              guests: '0.0',
              sure: false,
              is_default: false,
            },
          ],
          day_totals: october.map((served_on) => ({ served_on, total: '0' })),
        }),
      ),
    );
    await visit('/meals');

    await select('[data-test-meal-month]', '2026-10-01');

    assert.strictEqual(currentURL(), '/meals?month=2026-10-01');
    assert.dom('[data-test-day]').exists({ count: 31 });
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-10-02"]`)
      .hasText('1');
  });

  test("acceptance: member opens only today's open cells", async function (assert) {
    // GIVEN Maruf (a member) is on Meals at 12:30 on 26 Nov; the grid says
    //       his open day is 26 Nov and Lunch has closed today for him
    // WHEN  he presses his 26 Nov dinner cell
    // THEN  its popup opens; his 26 Nov lunch and 27 Nov cells are text
    worker.use(
      loggedInAs('member'),
      mealMonthApi(
        mealMonth({
          today: '2026-11-26',
          sessions: [
            { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: true },
            {
              id: DINNER_ID,
              name: 'Dinner',
              is_on: true,
              closed_today: false,
            },
          ],
          members: [
            gridMember(HIJAM_ID, 'Hijam Shusil', []),
            gridMember(MARUF_ID, 'Maruf', ['2026-11-26']),
          ],
        }),
      ),
    );
    await visit('/meals');

    for (const cell of [
      `${MARUF_ID}:${LUNCH_ID}:2026-11-26`,
      `${MARUF_ID}:${DINNER_ID}:2026-11-27`,
    ]) {
      assert.dom(`button[data-test-cell="${cell}"]`).doesNotExist();
    }
    await click(`[data-test-cell="${MARUF_ID}:${DINNER_ID}:2026-11-26"]`);
    assert.dom('[data-test-meal-dialog]').exists();
  });

  for (const role of ['member', 'manager'] as const) {
    test(`Meals shows Plan days to everyone and Confirm today's meals to the owner and managers, with no Confirm… (${role})`, async function (assert) {
      // GIVEN someone is logged in as a member, or as a manager
      // WHEN  they open Meals
      // THEN  Plan days is at the top right; Confirm today's meals only for
      //       the manager; Confirm… for no one
      worker.use(loggedInAs(role), mealMonthApi(mealMonth()));

      await visit('/meals');

      assert.dom('[data-test-plan-days]').hasText('Plan days');
      assert.dom('[data-test-confirm-all]').exists({
        count: role === 'manager' ? 1 : 0,
      });
      assert.dom('[data-test-confirm-range]').doesNotExist();
    });
  }

  test('Meals uses the whole width beside the sidebar; Home keeps its width', async function (assert) {
    // GIVEN a member is logged in
    // WHEN  they open Home, then Meals
    // THEN  Home's page frame is at most 1180 px wide; Meals' has no cap
    worker.use(loggedInAs('member'), mealMonthApi(mealMonth()));
    const frameCap = () =>
      getComputedStyle(document.querySelector('[data-test-page-frame]')!)
        .maxWidth;

    await visit('/');
    assert.strictEqual(frameCap(), '1180px');

    await visit('/meals');
    assert.strictEqual(frameCap(), 'none');
  });
});
