import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { roomB, roomsApi } from 'colivo-web/tests/helpers/rooms';

module('Acceptance | rooms', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: owner adds a room and sees what each person pays',
    async function (assert) {
      // GIVEN the owner of "Our Flat"; Room B (৳7,775) has Hijam and Maruf in it
      // WHEN  they open Rooms and add Room A at ৳6,670 with 1 bed
      // THEN  Room B shows ৳3,887.50 each, Room A is listed with nobody in it,
      //       and All rooms shows ৳14,445
      worker.use(loggedInAs('owner'), ...roomsApi([roomB]));

      await visit('/settings/rooms');
      await click('[data-test-add-room]');
      await fillIn('[data-test-room-name]', 'Room A');
      await fillIn('[data-test-room-rent]', '6670');
      await fillIn('[data-test-room-beds]', '1');
      await click('[data-test-room-submit]');

      assert
        .dom('[data-test-room-row="Room B"] [data-test-room-each-pays]')
        .hasText('৳3,887.50');
      assert
        .dom('[data-test-room-row="Room A"] [data-test-room-each-pays]')
        .hasText('—');
      assert.dom('[data-test-rooms-total-rent]').hasText('৳14,445');
    },
  );
});
