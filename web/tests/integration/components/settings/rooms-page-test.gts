import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw } from 'colivo-web/tests/helpers/msw';
import { room, roomA, roomB, roomsBody } from 'colivo-web/tests/helpers/rooms';
import RoomsPage from 'colivo-web/components/settings/rooms-page';

module('Integration | Component | settings/rooms-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("lists each room's people, rent and what each pays, and the All rooms row", async function (assert) {
    // GIVEN Room A (৳6,670, Rabbi in it) and Room B (৳7,775, Hijam and Maruf)
    // WHEN  the rooms page is rendered
    // THEN  each row shows its people, rent and each pays as the API sent
    //       them; All rooms shows 3 people and ৳14,445
    const rooms = roomsBody([
      room({
        ...roomA,
        people: [
          {
            membership_id: '01a1fd00-0000-7000-8000-000000000002',
            name: 'Rabbi Hasan',
          },
        ],
        each_pays: '6670.00',
      }),
      roomB,
    ]);

    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    assert.dom('[data-test-room-row]').exists({ count: 2 });
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-people]')
      .hasText('2 · Hijam, Maruf');
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-row-rent]')
      .hasText('৳7,775');
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-each-pays]')
      .hasText('৳3,887.50');
    assert
      .dom('[data-test-room-row="Room A"] [data-test-room-people]')
      .hasText('1 · Rabbi Hasan');
    assert.dom('[data-test-rooms-total-people]').hasText('3');
    assert.dom('[data-test-rooms-total-rent]').hasText('৳14,445');
  });

  test('shows "—" for what each pays in an empty room', async function (assert) {
    // GIVEN Room A, with nobody in it
    // WHEN  the rooms page is rendered
    // THEN  Room A's people say 0 and its each pays is "—"
    const rooms = roomsBody([roomA]);

    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    assert
      .dom('[data-test-room-row="Room A"] [data-test-room-people]')
      .hasText('0');
    assert
      .dom('[data-test-room-row="Room A"] [data-test-room-each-pays]')
      .hasText('—');
  });
});
