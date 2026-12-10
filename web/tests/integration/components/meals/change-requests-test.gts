import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  REQUEST_ID,
  changeRequest,
  decideRequestApi,
} from 'colivo-web/tests/helpers/meals';
import ChangeRequests from 'colivo-web/components/meals/change-requests';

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
});
