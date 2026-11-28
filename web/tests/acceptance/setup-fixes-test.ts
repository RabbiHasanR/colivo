import { module, test } from 'qunit';
import { click, currentURL, fillIn, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  loggedInAs,
  newHomeSetup,
  newHomeSetupBody,
} from 'colivo-web/tests/helpers/accounts';
import { homeDetails } from 'colivo-web/tests/helpers/contacts';
import { homeApi } from 'colivo-web/tests/helpers/files';
import { roomB, roomsApi } from 'colivo-web/tests/helpers/rooms';

module('Acceptance | setup fixes', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    "acceptance: owner adds the landlord's rent from the checklist and a room, and sees Beds",
    async function (assert) {
      // GIVEN the owner of a new home: the landlord step isn't done; Room B
      //       (2 beds) exists
      // WHEN  they start "Add the landlord and rent" from Home, then add
      //       Room A with 1 bed on Rooms
      // THEN  the step opens Home & landlord; adding the room asks for no
      //       rooms list again, and both rooms show their beds
      let roomsLists = 0;
      worker.use(
        loggedInAs('owner'),
        http.get('*/api/v1/home/setup', () =>
          HttpResponse.json({
            ...newHomeSetupBody,
            data: {
              steps: [
                { key: 'home_created', done: true },
                { key: 'landlord', done: false },
                ...(newHomeSetupBody.data?.steps.slice(1) ?? []),
              ],
            },
          }),
        ),
        ...homeApi(homeDetails()),
        http.get('*/api/v1/rooms', () => {
          roomsLists += 1;
          return undefined;
        }),
        ...roomsApi([roomB]),
      );

      await visit('/');
      await click('[data-test-setup-start="landlord"]');
      assert.strictEqual(currentURL(), '/settings/home');
      await visit('/settings/rooms');
      const listsBefore = roomsLists;
      await click('[data-test-add-room]');
      await fillIn('[data-test-room-name]', 'Room A');
      await fillIn('[data-test-room-rent]', '6670');
      await fillIn('[data-test-room-beds]', '1');
      await click('[data-test-room-submit]');

      assert.strictEqual(roomsLists, listsBefore, 'no rooms list after adding');
      assert
        .dom('[data-test-room-row="Room A"] [data-test-room-beds]')
        .hasText('1');
      assert
        .dom('[data-test-room-row="Room B"] [data-test-room-beds]')
        .hasText('2');
    },
  );
});
