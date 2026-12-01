import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { http } from 'msw';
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
import { roomB, roomsApi } from 'colivo-web/tests/helpers/rooms';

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
});
