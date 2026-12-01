import { module, test } from 'qunit';
import {
  click,
  fillIn,
  settled,
  visit,
  waitFor,
  waitUntil,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  GREEN_HOUSE_ID,
  homesApi,
  loggedInAs,
  newHomeSetup,
  ourFlat,
} from 'colivo-web/tests/helpers/accounts';
import { TAB_HOME_KEY } from 'colivo-web/services/current-home';
import { billsApi } from 'colivo-web/tests/helpers/bills';
import {
  contactsApi,
  homeDetails,
  rahima,
} from 'colivo-web/tests/helpers/contacts';
import { homeApi } from 'colivo-web/tests/helpers/files';
import { membersApi } from 'colivo-web/tests/helpers/members';
import {
  roomA,
  roomB,
  roomsApi,
  roomsBody,
} from 'colivo-web/tests/helpers/rooms';

module('Acceptance | WarpDrive cache', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: owner moves between Rooms and Members and adds a room with only the requests needed',
    async function (assert) {
      // GIVEN Rabbi owns Our Flat (Room B) and Green House, in this tab Our Flat
      // WHEN  he opens Rooms, Members, Rooms again, adds Room A, then switches
      //       to Green House and opens Rooms
      // THEN  Rooms is read once and Members once in Our Flat, adding makes
      //       only its POST, and Green House's rooms are read afresh
      const homes = [
        ourFlat,
        {
          id: GREEN_HOUSE_ID,
          name: 'Green House',
          area: null,
          role: 'owner' as const,
        },
      ];
      const reads: string[] = [];
      const count =
        (name: string) =>
        ({ request }: { request: Request }) => {
          reads.push(`${name} ${request.headers.get('X-Colivo-Home')}`);
          return undefined;
        };
      worker.use(
        ...homesApi(homes, { loggedIn: true }),
        http.get('*/api/v1/rooms', count('rooms')),
        http.get('*/api/v1/members', count('members')),
        http.post('*/api/v1/rooms', count('add room')),
        ...roomsApi([roomB]),
        ...membersApi(),
      );
      sessionStorage.setItem(TAB_HOME_KEY, ourFlat.id);

      await visit('/settings/rooms');
      await visit('/members');
      await visit('/settings/rooms');
      await click('[data-test-add-room]');
      await fillIn('[data-test-room-name]', 'Room A');
      await fillIn('[data-test-room-rent]', '6670');
      await fillIn('[data-test-room-beds]', '1');
      await click('[data-test-room-submit]');
      assert.dom('[data-test-room-row="Room A"]').exists();

      await click('[data-test-home-switcher]');
      await click('[data-test-home-switch="Green House"]');
      await visit('/settings/rooms');

      assert.deepEqual(reads, [
        `rooms ${ourFlat.id}`,
        `members ${ourFlat.id}`,
        `add room ${ourFlat.id}`,
        `rooms ${GREEN_HOUSE_ID}`,
      ]);
    },
  );

  test('each screen reads its data once: leaving and opening it again makes no request', async function (assert) {
    // GIVEN the owner of Our Flat, with a room, a contact and the bills
    // WHEN  they open Rooms, Members, Contacts, Bills and Home & landlord,
    //       go Home, then open each again
    // THEN  each kind of data was read once
    const reads: string[] = [];
    worker.use(
      loggedInAs('owner'),
      http.get('*/api/v1/*', ({ request }) => {
        const url = new URL(request.url);
        reads.push(url.pathname.replace('/api/v1/', '') + url.search);
        return undefined;
      }),
      ...roomsApi([roomB]),
      ...membersApi(),
      ...contactsApi([rahima]),
      ...billsApi(),
      ...homeApi(homeDetails()),
    );
    const screens = [
      '/settings/rooms',
      '/members',
      '/contacts',
      '/settings/bills',
      '/settings/home',
    ];

    for (const screen of screens) await visit(screen);
    await visit('/');
    for (const screen of screens) await visit(screen);

    const data = reads.filter(
      (read) => !['me', 'home/setup', 'contacts/summary'].includes(read),
    );
    assert.deepEqual(data.sort(), [
      'bill-categories',
      'contacts?status=current',
      'home',
      'members',
      'rooms',
    ]);
  });

  /**
   * Rooms answered `minutesAgo` minutes ago with Room B, then (held until
   * `release`) with Room A and Room B; counts the reads.
   */
  function agedRooms(minutesAgo: number) {
    let reads = 0;
    let release = () => {};
    const held = new Promise<void>((resolve) => (release = resolve));
    const handler = http.get('*/api/v1/rooms', async () => {
      reads += 1;
      if (reads === 1) {
        return HttpResponse.json(
          { success: true, message: 'Rooms', data: roomsBody([roomB]) },
          {
            headers: {
              Date: new Date(Date.now() - minutesAgo * 60_000).toUTCString(),
            },
          },
        );
      }
      await held;
      return HttpResponse.json({
        success: true,
        message: 'Rooms',
        data: roomsBody([roomA, roomB]),
      });
    });
    return { handler, reads: () => reads, release: () => release() };
  }

  test('rooms read 2 minutes ago show at once and are read again in the background', async function (assert) {
    // GIVEN the owner read Rooms 2 minutes ago (Room B); Room A was added since
    // WHEN  they open Rooms again
    // THEN  Room B shows at once while one new read runs, then Room A and
    //       the new total (৳6,670 + ৳7,775) show
    const rooms = agedRooms(2);
    worker.use(loggedInAs('owner'), rooms.handler);
    await visit('/settings/rooms');
    await visit('/');

    void visit('/settings/rooms');
    await waitFor('[data-test-room-row="Room B"]');
    await waitUntil(() => rooms.reads() === 2);
    assert.dom('[data-test-room-row="Room A"]').doesNotExist();

    rooms.release();
    // A background read isn't one test waiters track: wait for its answer.
    await waitFor('[data-test-room-row="Room A"]', { timeout: 2000 });
    assert.dom('[data-test-rooms-total-rent]').hasText('৳14,445');
  });

  test('rooms read 11 minutes ago wait for a new read', async function (assert) {
    // GIVEN the owner read Rooms 11 minutes ago (Room B); Room A was added since
    // WHEN  they open Rooms again
    // THEN  nothing old shows while the new read runs; then both rooms show
    const rooms = agedRooms(11);
    worker.use(loggedInAs('owner'), rooms.handler);
    await visit('/settings/rooms');
    await visit('/');

    void visit('/settings/rooms');
    await waitUntil(() => rooms.reads() === 2);
    assert.dom('[data-test-room-row="Room B"]').doesNotExist();

    rooms.release();
    await settled();
    assert.dom('[data-test-room-row="Room A"]').exists();
    assert.dom('[data-test-room-row="Room B"]').exists();
  });
});
