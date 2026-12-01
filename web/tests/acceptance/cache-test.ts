import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { http } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  GREEN_HOUSE_ID,
  homesApi,
  newHomeSetup,
  ourFlat,
} from 'colivo-web/tests/helpers/accounts';
import { TAB_HOME_KEY } from 'colivo-web/services/current-home';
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
});
