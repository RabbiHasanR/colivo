import { module, test } from 'qunit';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import type EntriesService from 'colivo-web/services/entries';
import {
  ENTRY_ID,
  HIJAM,
  entriesApi,
  entriesMonth,
  entry,
  groceries,
  saveGroceriesApi,
} from 'colivo-web/tests/helpers/entries';

interface Owner {
  lookup(name: string): unknown;
}

function entriesService(owner: Owner): EntriesService {
  return owner.lookup('service:entries') as EntriesService;
}

const HIJAMS_ID = '01a1fd00-0000-7000-8000-0000000e0002';
/** Hijam's ৳620 of 10 Dec, confirmed. */
const hijams = entry({
  id: HIJAMS_ID,
  occurred_on: '2026-12-10',
  amount: '620.00',
  pocket_part: '620.00',
  member: HIJAM,
  status: 'confirmed',
});

module('Unit | Service | entries', function (hooks) {
  setupTest(hooks);
  setupMsw(hooks);

  test("a member's waiting save is added to the month read, with no second read", async function (assert) {
    // GIVEN December's groceries, Hijam's ৳620 of 10 Dec, were read
    // WHEN  Maruf saves ৳450 bought on 12 Dec, which waits, and the month
    //       is shown again
    // THEN  only the save is sent, and the month lists his entry first
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [hijams], total: '620.00' })),
      saveGroceriesApi(() => entry()),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    log.clear();

    await entries.saveGroceries(groceries());
    await entries.readMonth();

    assert.deepEqual(await log.sent(), ['POST entries/groceries']);
    assert.deepEqual(
      entries.month?.entries.map((each) => each.id),
      [ENTRY_ID, HIJAMS_ID],
    );
  });
});
