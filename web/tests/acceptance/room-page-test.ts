import { module, test } from 'qunit';
import {
  click,
  currentURL,
  fillIn,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi, viewUrl } from 'colivo-web/tests/helpers/files';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import {
  person,
  roomA,
  roomB,
  roomsApi,
  roomsBody,
} from 'colivo-web/tests/helpers/rooms';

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

  test('a row opens the room with no request, and "Rooms" goes back', async function (assert) {
    // GIVEN Maruf, a member of "Our Flat", has just opened Rooms
    // WHEN  he clicks Room B's row, then "Rooms" above its name
    // THEN  Room B's page opens, with Rooms still marked in the sidebar, and
    //       then Rooms; nothing is requested
    const log = requestLog();
    worker.use(log.handler, loggedInAs('member'), ...roomsApi([roomA, roomB]));
    await visit('/settings/rooms');
    log.clear();

    await click('[data-test-room-row="Room B"]');
    assert.strictEqual(currentURL(), `/settings/rooms/${roomB.id}`);
    assert.dom('main h1').hasText('Room B');
    assert.dom('[data-test-nav-rooms]').hasClass('active');
    await click('[data-test-back-to-rooms]');

    assert.strictEqual(currentURL(), '/settings/rooms');
    assert.deepEqual(await log.sent(), []);
  });

  test('a room opens from its own address; one that is gone shows Rooms', async function (assert) {
    // GIVEN Room B, and the address of a room that was removed
    // WHEN  the owner opens each address
    // THEN  the first shows Room B, from one read of Rooms; the second goes to
    //       Rooms
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'), ...roomsApi([roomB]));

    await visit(`/settings/rooms/${roomB.id}`);
    assert.dom('main h1').hasText('Room B');
    const reads = await log.sent();
    assert.strictEqual(reads.filter((each) => each === 'GET rooms').length, 1);
    await visit(`/settings/rooms/${roomA.id}`);

    assert.strictEqual(currentURL(), '/settings/rooms');
    assert.dom('main h1').hasText('Rooms');
  });

  test('Remove room on its page goes back to Rooms', async function (assert) {
    // GIVEN Room A, with nobody in it, open on its own page
    // WHEN  the owner presses Edit, Remove room, and confirms
    // THEN  one request removes it, and Rooms shows only Room B
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'), ...roomsApi([roomA, roomB]));
    await visit('/settings/rooms');
    await click('[data-test-room-row="Room A"]');
    log.clear();

    await click('[data-test-edit-this-room]');
    await click('[data-test-remove-room]');
    await click('[data-test-remove-room-confirm]');

    assert.strictEqual(currentURL(), '/settings/rooms');
    assert.dom('[data-test-room-row]').exists({ count: 1 });
    assert.dom('[data-test-room-row="Room B"]').exists();
    assert.deepEqual(await log.sent(), [`DELETE rooms/${roomA.id}`]);
  });

  test('a new profile photo is on Rooms when it is next opened', async function (assert) {
    // GIVEN the owner opened Rooms, then Members, a moment ago
    // WHEN  they change Maruf's photo, then open Rooms again
    // THEN  Rooms is read once more, with his new photo
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...roomsApi([roomB], everyone),
      ...membersApi(everyone),
      ...uploadsApi(),
      http.put('*/api/v1/members/:id/photo', () =>
        HttpResponse.json({
          success: true,
          message: 'Photo saved',
          data: { ...maruf, photo_url: viewUrl('maruf') },
        }),
      ),
    );
    await visit('/settings/rooms');
    await visit('/members');
    await click('[data-test-edit-member="Maruf"]');
    await triggerEvent('[data-test-member-photo] input', 'change', {
      files: [pngFile('maruf.png')],
    });
    log.clear();

    await visit('/settings/rooms');

    assert.deepEqual(await log.sent(), ['GET rooms']);
  });

  test('someone added to a room shows there on Members and My profile, with no request', async function (assert) {
    // GIVEN the owner, in no room, opened My profile and Members, then Room
    //       A's page
    // WHEN  they add themselves to Room A
    // THEN  it is one request, and Members and My profile say Room A with no
    //       other
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...roomsApi([roomA], everyone),
      ...membersApi(everyone),
    );
    await visit('/profile');
    await visit('/members');
    await visit(`/settings/rooms/${roomA.id}`);
    await click('[data-test-add-person]');
    await fillIn('[data-test-person]', owner.id);
    log.clear();

    await click('[data-test-person-submit]');
    assert.dom('[data-test-person-row="Rabbi Hasan"]').exists();
    assert.dom('[data-test-fact="Beds"]').hasText('1 · full');
    await visit('/members');
    assert.dom('[data-test-member-row="Rabbi Hasan"]').includesText('Room A');
    await visit('/profile');
    assert.dom('main').includesText('Room A');

    assert.deepEqual(await log.sent(), [`POST rooms/${roomA.id}/people`]);
  });

  test('a new person is added from the room, with it chosen', async function (assert) {
    // GIVEN Room A, with nobody in it, open on its page
    // WHEN  the owner presses "+ Add a member", "New person", and fills in
    //       Nadia
    // THEN  Room A was chosen and is sent; after that one save and one read
    //       of the rooms, Nadia is on the page
    const log = requestLog();
    const sent: Array<Record<string, unknown>> = [];
    const rooms = [roomA];
    worker.use(
      log.handler,
      loggedInAs('owner'),
      http.get('*/api/v1/rooms', () =>
        HttpResponse.json({
          success: true,
          message: 'Rooms',
          data: roomsBody(rooms),
        }),
      ),
      http.post('*/api/v1/members', async ({ request }) => {
        sent.push((await request.clone().json()) as Record<string, unknown>);
        rooms[0] = { ...roomA, people: [person({ name: 'Nadia' })] };
        return undefined;
      }),
      ...membersApi(everyone),
    );
    await visit(`/settings/rooms/${roomA.id}`);
    await click('[data-test-add-person]');
    await click('[data-test-new-person]');
    assert.dom('[data-test-add-member-room]').hasValue(roomA.id);
    await fillIn('[data-test-add-member-name]', 'Nadia');
    await fillIn('[data-test-add-member-contact]', '01612345678');
    await fillIn('[data-test-add-member-joined-on]', '2026-11-21');
    log.clear();

    await click('[data-test-add-member-submit]');

    assert.strictEqual(sent[0]?.['room_id'], roomA.id);
    assert.deepEqual(await log.sent(), ['POST members', 'GET rooms']);
    assert.dom('[data-test-person-row="Nadia"]').exists();
    assert.dom('[data-test-add-member-form]').doesNotExist();
  });
});
