import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  REQUEST_ID,
  type ChangeRequest,
  type ChangeRequestFields,
  askChangeApi,
  changeRequest,
  changeRequestsApi,
  decideRequestApi,
  gridMember,
  mealMonth,
  mealMonthApi,
  todayMember,
  todaySession,
  todaysMeals,
  todaysMealsApi,
} from 'colivo-web/tests/helpers/meals';

const TODAY = '2026-11-21';

module('Acceptance | meal requests', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: member asks to change a locked lunch', async function (assert) {
    // GIVEN Maruf (a member) is logged in at 12:30 pm; his lunch (1) has
    //       closed, his dinner is open
    // WHEN  on Home he presses Ask to change on lunch, + once and Send
    // THEN  one request is sent, nothing read again, and lunch reads
    //       "Asked · waiting"
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member'),
      todaysMealsApi(
        todaysMeals({
          sessions: [
            todaySession(LUNCH_ID, 'Lunch', '1', { locked: true }),
            todaySession(DINNER_ID, 'Dinner', '0'),
          ],
          members: [
            todayMember(MARUF_ID, 'Maruf', ['1.0', '0.0'], ['0', '0'], '1'),
          ],
          my_membership_id: MARUF_ID,
        }),
      ),
      askChangeApi(),
    );
    await visit('/');
    log.clear();

    await click(`[data-test-ask-change="${LUNCH_ID}"]`);
    await click('[data-test-ask-dialog] [data-test-more="own"]');
    await click('[data-test-ask-send]');

    assert.deepEqual(await log.sent(), ['POST meal-change-requests']);
    assert
      .dom(`[data-test-my-request="${LUNCH_ID}"]`)
      .hasText('Asked · waiting');
  });

  test('acceptance: manager approves a change request', async function (assert) {
    // GIVEN a manager is logged in on 21 Nov; Maruf has 1 lunch today and
    //       asked for 2
    // WHEN  on Meals they press Approve on his request
    // THEN  one approve is sent, nothing read again; the request leaves the
    //       Change requests card and Maruf's lunch today reads 2
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('manager'),
      mealMonthApi(
        mealMonth({
          members: [gridMember(MARUF_ID, 'Maruf')],
          entries: [
            {
              membership_id: MARUF_ID,
              meal_session_id: LUNCH_ID,
              served_on: TODAY,
              own: '1.0',
              guests: '0.0',
              sure: false,
              is_default: false,
            },
          ],
        }),
      ),
      changeRequestsApi([changeRequest()]),
      decideRequestApi({
        request: changeRequest({ status: 'approved', was_own: '2.0' }),
        entry: {
          membership_id: MARUF_ID,
          meal_session_id: LUNCH_ID,
          served_on: TODAY,
          own: '2.0',
          guests: '0.0',
          sure: false,
          is_default: false,
          member_total: '2',
          cook_for: '2',
          cook_for_total: '2',
          day_total: '2',
          column_total: '2',
          month_total: '2',
          billable: '0',
          billable_meals: '0',
        },
      }),
    );
    await visit('/meals');
    log.clear();

    await click(`[data-test-approve="${REQUEST_ID}"]`);

    assert.deepEqual(await log.sent(), [
      `POST meal-change-requests/${REQUEST_ID}/approve`,
    ]);
    assert.dom(`[data-test-change-request="${REQUEST_ID}"]`).doesNotExist();
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:${TODAY}"]`)
      .hasText('2');
  });

  test('acceptance: member asks to change an earlier day from the grid', async function (assert) {
    // GIVEN Maruf (a member) is logged in on 21 Nov; yesterday's lunch
    //       (20 Nov) can't be changed by him any more
    // WHEN  on Meals he clicks his 20 Nov lunch, presses + Own once (0.5) and Send
    // THEN  one request for 20 Nov lunch is sent, nothing read again, and
    //       the cell reads "Asked" and no longer opens
    const log = requestLog();
    const sent: ChangeRequestFields[] = [];
    worker.use(
      log.handler,
      loggedInAs('member'),
      mealMonthApi(
        mealMonth({
          members: [
            gridMember(MARUF_ID, 'Maruf', [TODAY]),
            gridMember(RABBI_ID, 'Rabbi Hasan', []),
          ],
        }),
      ),
      todaysMealsApi(todaysMeals({ my_membership_id: MARUF_ID })),
      changeRequestsApi([]),
      askChangeApi(sent),
    );
    await visit('/meals');
    log.clear();

    await click(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`);
    await click('[data-test-ask-dialog] [data-test-more="own"]');
    await click('[data-test-ask-send]');

    assert.deepEqual(await log.sent(), ['POST meal-change-requests']);
    assert.deepEqual(sent, [
      {
        meal_session_id: LUNCH_ID,
        served_on: '2026-11-20',
        own: '0.5',
        guests: '0',
      },
    ]);
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`)
      .includesText('Asked')
      .doesNotMatchSelector('button');
  });

  test.todo(
    'acceptance: manager sees a new request on Home',
    async function (assert) {
      // GIVEN a manager is logged in on 21 Nov; nobody has asked for a change
      // WHEN  they open Home; Maruf asks to change his 20 Nov lunch to 1; the
      //       manager opens Meals, comes back to Home and presses Approve
      // THEN  Home first reads "All caught up"; Meals and Home each read the
      //       requests again; Home then shows Needs you with 1 and Maruf's
      //       request; Approve sends one approve and "All caught up" is back
      const log = requestLog();
      const asked = changeRequest({
        served_on: '2026-11-20',
        was_own: '0.0',
        own: '1.0',
      });
      let waiting: ChangeRequest[] = [];
      worker.use(
        log.handler,
        loggedInAs('manager'),
        mealMonthApi(mealMonth()),
        http.get('*/api/v1/meal-change-requests', () =>
          HttpResponse.json({
            success: true,
            message: 'Change requests',
            data: waiting,
          }),
        ),
        decideRequestApi({
          request: { ...asked, status: 'approved' },
          entry: null,
        }),
      );
      await visit('/');
      assert.dom('[data-test-empty-state="inbox"]').exists();

      waiting = [asked];
      log.clear();
      await click('[data-test-nav-meals]');
      await click('[data-test-nav-home]');

      assert.strictEqual(
        (await log.sent()).filter((each) => each === 'GET meal-change-requests')
          .length,
        2,
      );
      assert.dom('[data-test-change-requests] h2').hasText('Needs you 1');
      assert
        .dom(`[data-test-change-request="${REQUEST_ID}"]`)
        .includesText('Maruf · Lunch, 20 Nov · 0 → 1');
      assert.dom('[data-test-empty-state="inbox"]').doesNotExist();

      log.clear();
      await click(`[data-test-approve="${REQUEST_ID}"]`);

      assert.deepEqual(await log.sent(), [
        `POST meal-change-requests/${REQUEST_ID}/approve`,
      ]);
      assert.dom('[data-test-empty-state="inbox"]').exists();
    },
  );
});
