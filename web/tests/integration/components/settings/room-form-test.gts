import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { roomA, type Room } from 'colivo-web/tests/helpers/rooms';
import RoomForm from 'colivo-web/components/settings/room-form';

/** Fill in Room A: ৳6,670 and 1 bed. */
async function fillInRoomA(): Promise<void> {
  await fillIn('[data-test-room-name]', 'Room A');
  await fillIn('[data-test-room-rent]', '6670');
  await fillIn('[data-test-room-beds]', '1');
}

module('Integration | Component | settings/room-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('"Add a room" sends the name, rent and beds, then tells the page', async function (assert) {
    // GIVEN the API adds rooms
    // WHEN  the owner fills in Room A, ৳6,670, 1 bed, and presses "Add room"
    // THEN  those are sent, and the page is told which room was added
    const sent: unknown[] = [];
    worker.use(
      http.post('*/api/v1/rooms', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          { success: true, message: 'Room added', data: roomA },
          { status: 201 },
        );
      }),
    );
    let saved: Room | null = null;
    const onSaved = (room: Room) => (saved = room);
    await render(<template><RoomForm @onSaved={{onSaved}} /></template>);

    await fillInRoomA();
    await click('[data-test-room-submit]');

    assert.deepEqual(sent, [{ name: 'Room A', rent: '6670', beds: 1 }]);
    assert.strictEqual((saved as Room | null)?.name, 'Room A');
  });
});
