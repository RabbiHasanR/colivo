import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  MARUF_ID,
  REQUEST_ID,
  RABBI_ID,
  approveAwayApi,
  awayChanged,
  awayDay,
  awayDaysApi,
  changeRequest,
  declineAwayApi,
  decideRequestApi,
  refuseAwayApi,
  todayMember,
  todaysMeals,
} from 'colivo-web/tests/helpers/meals';
import ChangeRequests from 'colivo-web/components/meals/change-requests';
import TodaysMeals from 'colivo-web/components/meals/todays-meals';

module('Integration | Component | meals/change-requests', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('shows the number waiting beside its title', async function (assert) {
    // GIVEN Maruf asked to change his lunch on 20 Nov and on 21 Nov
    // WHEN  a manager sees the Change requests card
    // THEN  its title reads "Change requests" with 2 waiting beside it
    const meals = this.owner.lookup('service:meals');
    meals.requests = [
      changeRequest({ id: 'first', served_on: '2026-11-20' }),
      changeRequest(),
    ];
    await render(<template><ChangeRequests /></template>);

    assert.dom('[data-test-change-requests] h2').hasText('Change requests');
    assert.dom('[data-test-waiting]').hasText('2');
  });

  test('Approve sends one approve and the request leaves the card', async function (assert) {
    // GIVEN Maruf asked to change his lunch today from 1 to 2 and 1 guest
    // WHEN  a manager sees the Change requests card and presses Approve
    // THEN  the card lists "Maruf · Lunch, 21 Nov · 1 → 2 · +1 guest"; one
    //       approve is sent and the request leaves the card
    const log = requestLog();
    worker.use(
      log.handler,
      decideRequestApi({
        request: changeRequest({ status: 'approved' }),
        entry: null,
      }),
    );
    const meals = this.owner.lookup('service:meals');
    meals.requests = [changeRequest({ guests: '1.0' })];
    await render(<template><ChangeRequests /></template>);

    assert
      .dom(`[data-test-change-request="${REQUEST_ID}"]`)
      .hasText('Maruf · Lunch, 21 Nov · 1 → 2 · +1 guest Approve Decline');
    await click(`[data-test-approve="${REQUEST_ID}"]`);

    assert.deepEqual(await log.sent(), [
      `POST meal-change-requests/${REQUEST_ID}/approve`,
    ]);
    assert.dom(`[data-test-change-request="${REQUEST_ID}"]`).doesNotExist();
  });

  test('Decline sends one decline and the request leaves the card', async function (assert) {
    // GIVEN Maruf asked to change his lunch today
    // WHEN  a manager presses Decline on it
    // THEN  one decline is sent and the request leaves the card
    const log = requestLog();
    worker.use(
      log.handler,
      decideRequestApi({
        request: changeRequest({ status: 'declined' }),
        entry: null,
      }),
    );
    const meals = this.owner.lookup('service:meals');
    meals.requests = [changeRequest()];
    await render(<template><ChangeRequests /></template>);

    await click(`[data-test-decline="${REQUEST_ID}"]`);

    assert.deepEqual(await log.sent(), [
      `POST meal-change-requests/${REQUEST_ID}/decline`,
    ]);
    assert.dom(`[data-test-change-request="${REQUEST_ID}"]`).doesNotExist();
  });

  test('no card while there are no open requests', async function (assert) {
    // GIVEN nobody has an open change request
    // WHEN  a manager sees Meals
    // THEN  there is no Change requests card
    const meals = this.owner.lookup('service:meals');
    meals.requests = [];

    await render(<template><ChangeRequests /></template>);

    assert.dom('[data-test-change-requests]').doesNotExist();
  });

  test('away requests are listed under meal requests and counted with them', async function (assert) {
    // GIVEN Maruf asked to change his lunch today, and for away days
    //       18–19 Nov, "Visiting family"
    // WHEN  a manager sees the Change requests card
    // THEN  the meal request comes first, then "Maruf · Away 18–19 Nov ·
    //       Visiting family" with Approve and Decline; 2 are waiting
    const meals = this.owner.lookup('service:meals');
    meals.requests = [changeRequest()];
    meals.awayRequests = [
      awayDay('away-1', '2026-11-18', '2026-11-19', {
        status: 'pending',
        note: 'Visiting family',
      }),
    ];
    await render(<template><ChangeRequests /></template>);

    const rows = [
      ...document.querySelectorAll(
        '[data-test-change-request], [data-test-away-request]',
      ),
    ];
    assert.deepEqual(
      rows.map((row) => row.textContent?.replace(/\s+/g, ' ').trim()),
      [
        'Maruf · Lunch, 21 Nov · 1 → 2 Approve Decline',
        'Maruf · Away 18–19 Nov · Visiting family Approve Decline',
      ],
    );
    assert.dom('[data-test-waiting]').hasText('2');
  });

  test('Approve or Decline answers an away request and it leaves the card', async function (assert) {
    // GIVEN Maruf asked for away days 20–22 Nov; today is 21 Nov and
    //       nobody is away
    // WHEN  a manager presses Approve, or Decline, on it
    // THEN  one approve, or decline, is sent and the request leaves the
    //       card; an approval's answer shows "Away today: Maruf, until
    //       22 Nov", with nothing read again; Maruf's away days, read
    //       before, are read again when next asked for
    const asked = awayDay('away-1', '2026-11-20', '2026-11-22', {
      status: 'pending',
    });
    const before = todaysMeals({
      members: [
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
        todayMember(RABBI_ID, 'Rabbi Hasan', ['1.0', '0'], ['1.0', '0'], '2'),
      ],
    });
    const meals = this.owner.lookup('service:meals');
    const cases: Array<['approve' | 'decline', string | null]> = [
      ['approve', 'Away today: Maruf, until 22 Nov'],
      ['decline', null],
    ];
    for (const [answer, awayToday] of cases) {
      const log = requestLog();
      worker.use(
        log.handler,
        awayDaysApi([asked]),
        approveAwayApi(awayChanged({ ...asked, status: 'approved' }, before)),
        declineAwayApi({ ...asked, status: 'declined' }),
      );
      await meals.readAway(MARUF_ID);
      log.clear();
      meals.today = before;
      meals.requests = [];
      meals.awayRequests = [asked];
      await render(
        <template>
          <ChangeRequests />
          {{#if meals.today}}
            <TodaysMeals @today={{meals.today}} />
          {{/if}}
        </template>,
      );

      await click(`[data-test-${answer}-away="away-1"]`);

      assert.deepEqual(
        await log.sent(),
        [`POST away-days/away-1/${answer}`],
        answer,
      );
      assert.dom('[data-test-away-request]').doesNotExist(answer);
      if (awayToday) {
        assert.dom('[data-test-away-today]').hasText(awayToday, answer);
      } else {
        assert.dom('[data-test-away-today]').doesNotExist(answer);
      }
      log.clear();
      await meals.readAway(MARUF_ID);
      assert.deepEqual(
        await log.sent(),
        [`GET away-days?membership_id=${MARUF_ID}`],
        `${answer}: read again`,
      );
    }
  });

  test('a refused Approve shows why and keeps the away request', async function (assert) {
    // GIVEN Maruf's away request was cancelled after the card was shown
    // WHEN  a manager approves it
    // THEN  the card says why it was refused and the request stays on it
    const message = 'This away request was already answered or cancelled.';
    worker.use(refuseAwayApi(409, message));
    const meals = this.owner.lookup('service:meals');
    meals.requests = [];
    meals.awayRequests = [
      awayDay('away-1', '2026-11-18', '2026-11-19', { status: 'pending' }),
    ];
    await render(<template><ChangeRequests /></template>);

    await click('[data-test-approve-away="away-1"]');

    assert.dom('[data-test-away-error]').hasText(message);
    assert.dom('[data-test-away-request="away-1"]').exists();
  });
});
