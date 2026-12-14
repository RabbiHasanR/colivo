import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { awayDay, changeRequest } from 'colivo-web/tests/helpers/meals';
import {
  ENTRY_ID,
  decideEntryApi,
  entry,
} from 'colivo-web/tests/helpers/entries';
import NeedsYou from 'colivo-web/components/home/needs-you';

module('Integration | Component | home/needs-you', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('lists waiting groceries with the meal and away requests; Confirm takes the row away', async function (assert) {
    // GIVEN Maruf asked to change a lunch and to be away, and sent ৳450 of
    //       groceries
    // WHEN  the owner sees Needs you on Home and presses Confirm on the
    //       groceries
    // THEN  it counts 3 and lists "Maruf · ৳450 · Potatoes, onions, eggs";
    //       one confirm is sent, the row leaves and it counts 2
    const log = requestLog();
    worker.use(
      log.handler,
      decideEntryApi(entry({ status: 'confirmed', decided_by: 'Rabbi Hasan' })),
    );
    const meals = this.owner.lookup('service:meals');
    meals.requests = [changeRequest()];
    meals.awayRequests = [awayDay('away', '2026-12-18', '2026-12-19')];
    this.owner.lookup('service:entries').waiting = [
      entry({ can_confirm: true }),
    ];
    await render(<template><NeedsYou /></template>);

    assert.dom('[data-test-change-requests] h2').hasText('Needs you');
    assert.dom('[data-test-waiting]').hasText('3');
    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Maruf · ৳450 · Potatoes, onions, eggs');
    await click(`[data-test-confirm-entry="${ENTRY_ID}"]`);

    assert.deepEqual(await log.sent(), [`POST entries/${ENTRY_ID}/confirm`]);
    assert.dom(`[data-test-waiting-entry="${ENTRY_ID}"]`).doesNotExist();
    assert.dom('[data-test-waiting]').hasText('2');
  });
});
