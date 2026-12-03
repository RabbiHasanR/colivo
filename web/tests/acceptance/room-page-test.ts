import { module, test } from 'qunit';
import { click, fillIn, triggerEvent, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import { roomB, roomsApi } from 'colivo-web/tests/helpers/rooms';

const inRoomB = { id: roomB.id, name: roomB.name, since: '2026-11-01' };
const maruf = member({ room: inRoomB, move_from: '2026-11-01' });
const hijam = member({
  id: '01a1fd00-0000-7000-8000-000000000011',
  name: 'Hijam',
  room: inRoomB,
  move_from: '2026-11-01',
});
const everyone = [owner, hijam, maruf];

/** A room's own page, and adding rooms with photos and people (group 15). */
module('Acceptance | a room', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: owner adds a room with photos and a member, then opens its page',
    async function (assert) {
      // GIVEN the owner of "Our Flat"; Hijam and Maruf are in Room B
      // WHEN  they add Room A with two photos and Hijam, then click its row
      // THEN  it was one save with no read after it, Hijam has left Room B,
      //       and Room A's page opens with no request, showing both photos
      //       and Hijam
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('owner'),
        ...roomsApi([roomB], everyone),
        ...membersApi(everyone),
        ...uploadsApi(),
      );
      await visit('/settings/rooms');
      await click('[data-test-add-room]');
      await fillIn('[data-test-room-name]', 'Room A');
      await fillIn('[data-test-room-rent]', '6670');
      await fillIn('[data-test-room-beds]', '1');
      await triggerEvent('[data-test-add-photo] input', 'change', {
        files: [pngFile('bed.png'), pngFile('window.png')],
      });
      await click('[data-test-add-person]');
      await fillIn('[data-test-person]', hijam.id);
      await click('[data-test-person-submit]');
      log.clear();

      await click('[data-test-room-submit]');
      assert.deepEqual(await log.sent(), ['POST rooms']);
      assert
        .dom('[data-test-room-row="Room B"] [data-test-room-people]')
        .hasText('1 · Maruf');

      log.clear();
      await click('[data-test-room-row="Room A"]');

      assert.deepEqual(await log.sent(), []);
      assert.dom('h1').hasText('Room A');
      assert.dom('[data-test-photo]').exists({ count: 2 });
      assert.dom('[data-test-person-row]').exists({ count: 1 });
      assert.dom('[data-test-person-row="Hijam"]').exists();
    },
  );
});
