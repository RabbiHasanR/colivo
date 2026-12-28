import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import type MembersService from 'colivo-web/services/members';
import { spendableApi, spends } from 'colivo-web/tests/helpers/entries';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import { requestLog } from 'colivo-web/tests/helpers/requests';

const maruf = member();
const STAY_ID = '01a1fd00-0000-7000-8000-0000000005a1';

/** Maruf's leaving undone: he lives here again. */
const undoLeavingApi = http.post(
  '*/api/v1/members/:id/stays/:stayId/undo-leaving',
  () =>
    HttpResponse.json({
      success: true,
      message: 'Leaving undone',
      data: {
        editable: true,
        stays: [{ id: STAY_ID, starts_on: '2026-11-21', ends_on: null }],
        meals_written: '0',
        meals_removed: '0',
        member: maruf,
      },
    }),
);

module('Unit | Service | members', function (hooks) {
  setupTest(hooks);
  setupMsw(hooks);

  for (const [what, change] of [
    [
      'added',
      (members) =>
        members.add({
          name: 'Babu',
          contact: '+8801812345679',
          joined_on: '2026-12-01',
          role: 'member',
        }),
    ],
    ['renamed', (members) => members.update(maruf.id, { name: 'Maruf Khan' })],
    ['deactivated', (members) => members.deactivate(maruf.id, '2026-12-12')],
    ['reactivated', (members) => members.reactivate(maruf.id, '2026-12-12')],
    [
      'back, as their leaving is undone',
      (members) => members.undoLeaving(maruf.id, STAY_ID, { meals: [] }),
    ],
  ] as Array<[string, (members: MembersService) => Promise<unknown>]>) {
    test(`who can pay is read again once a member is ${what}`, async function (assert) {
      // GIVEN who can pay was read for Add expense less than a minute ago
      // WHEN  a member is added, renamed, deactivated or back, then who can
      //       pay is asked for again
      // THEN  it is read again, as it names the current members
      const log = requestLog();
      worker.use(
        log.handler,
        spendableApi([spends(owner)]),
        undoLeavingApi,
        ...membersApi([owner, maruf]),
      );
      const entries = this.owner.lookup('service:entries');
      await entries.spendableBy();
      await change(this.owner.lookup('service:members'));
      log.clear();

      await entries.spendableBy();

      assert.deepEqual(await log.sent(), ['GET entries/spendable']);
    });
  }
});
