import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { viewUrl } from 'colivo-web/tests/helpers/files';
import {
  person,
  room,
  roomB,
  roomsApi,
  roomsBody,
} from 'colivo-web/tests/helpers/rooms';
import RoomPage from 'colivo-web/components/settings/room-page';

module('Integration | Component | settings/room-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("shows the room's beds, rent, share, photos and people", async function (assert) {
    // GIVEN Room B (৳7,775, 3 beds) with one photo, and Maruf in it since
    //       November 2026
    // WHEN  its page is rendered, for rent by room and for Everyone equally
    // THEN  it shows 2 beds free, its photo, Maruf and since when, and what he
    //       pays; its rent only by room
    const ours = room({
      beds: 3,
      people: [person()],
      each_pays: '7775.00',
      photos: [{ id: 'bed', url: viewUrl('bed') }],
    });
    const byRoom = roomsBody([ours]);
    const equally = roomsBody([{ ...ours, each_pays: '3911.25' }], {
      rent_basis: 'equal',
    });
    await render(
      <template><RoomPage @rooms={{byRoom}} @roomId={{ours.id}} /></template>,
    );

    assert.dom('h1').hasText('Room B');
    assert.dom('[data-test-fact="Beds"]').hasText('3 · 2 free');
    assert.dom('[data-test-fact="Rent"]').hasText('৳7,775');
    assert.dom('[data-test-fact="Each pays"]').hasText('৳7,775');
    assert.dom('[data-test-photo]').hasAttribute('src', viewUrl('bed'));
    assert
      .dom('[data-test-person-row="Maruf"]')
      .includesText('Maruf since Nov 2026');

    await render(
      <template><RoomPage @rooms={{equally}} @roomId={{ours.id}} /></template>,
    );
    assert.dom('[data-test-fact="Rent"]').doesNotExist();
    assert.dom('[data-test-fact="Each pays"]').hasText('৳3,911.25');
  });

  test('a member sees the room with nothing to change', async function (assert) {
    // GIVEN Room B with a photo, and Hijam and Maruf in its 2 beds
    // WHEN  a member opens its page
    // THEN  the beds are full and both are listed; the only button opens the
    //       photo
    const ours = { ...roomB, photos: [{ id: 'bed', url: viewUrl('bed') }] };
    const rooms = roomsBody([ours]);
    await render(
      <template>
        <RoomPage @rooms={{rooms}} @roomId={{ours.id}} @readOnly={{true}} />
      </template>,
    );

    assert.dom('[data-test-fact="Beds"]').hasText('2 · full');
    assert.dom('[data-test-person-row]').exists({ count: 2 });
    assert.dom('button').exists({ count: 1 });
    assert.dom('[data-test-view-photo="bed"]').exists();
  });

  test('Edit saves only what changed, in one request; Cancel drops what was typed', async function (assert) {
    // GIVEN Room B's page
    // WHEN  the owner presses Edit, types a name and Cancel; then Edit, 3 beds
    //       and Save
    // THEN  Cancel keeps Room B; Save sends only the beds, and the page is
    //       text again with the new beds
    const log = requestLog();
    const sent: unknown[] = [];
    worker.use(
      log.handler,
      http.patch('*/api/v1/rooms/:id', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...roomsApi([roomB]),
    );
    const rooms = roomsBody([roomB]);
    await render(
      <template><RoomPage @rooms={{rooms}} @roomId={{roomB.id}} /></template>,
    );

    await click('[data-test-edit-this-room]');
    await fillIn('[data-test-room-name]', 'Big room');
    await click('[data-test-form-cancel]');
    assert.dom('h1').hasText('Room B');
    assert.dom('[data-test-room-form]').doesNotExist();

    await click('[data-test-edit-this-room]');
    assert.dom('[data-test-room-name]').hasValue('Room B');
    await fillIn('[data-test-room-beds]', '3');
    await click('[data-test-room-submit]');

    assert.deepEqual(sent, [{ beds: 3 }]);
    assert.deepEqual(await log.sent(), [`PATCH rooms/${roomB.id}`]);
    assert.dom('[data-test-fact="Beds"]').hasText('3 · 1 free');
    assert.dom('[data-test-room-form]').doesNotExist();
  });
});
