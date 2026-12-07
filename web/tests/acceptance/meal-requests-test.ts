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
  REQUEST_ID,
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

  test.todo(
    'acceptance: member asks to change a locked lunch',
    async function (assert) {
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
              todaySession(LUNCH_ID, 'lunch', '1', { locked: true }),
              todaySession(DINNER_ID, 'dinner', '0'),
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

      await click('[data-test-ask-change="lunch"]');
      await click('[data-test-ask-dialog] [data-test-more="own"]');
      await click('[data-test-ask-send]');

      assert.deepEqual(await log.sent(), ['POST meal-change-requests']);
      assert.dom('[data-test-my-request="lunch"]').hasText('Asked · waiting');
    },
  );

  test.todo(
    'acceptance: manager approves a change request',
    async function (assert) {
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
      assert.dom(`[data-test-cell="${MARUF_ID}:lunch:${TODAY}"]`).hasText('2');
    },
  );
});
