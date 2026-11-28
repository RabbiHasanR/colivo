import { module, test } from 'qunit';
import { click, fillIn, render, select } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { member, type Member } from 'colivo-web/tests/helpers/members';
import { roomA, roomB, roomsBody } from 'colivo-web/tests/helpers/rooms';
import RoomEditor from 'colivo-web/components/members/room-editor';

module('Integration | Component | members/room-editor', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('the Room and "Moves on" date send the move', async function (assert) {
    // GIVEN Maruf, in no room, and Room A with a free bed
    // WHEN  the owner chooses Room A, moving on 21 Nov 2026, and presses Move
    // THEN  Room A and the date are sent, and the page is told of the move
    const sent: unknown[] = [];
    worker.use(
      http.put('*/api/v1/members/:id/room', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          success: true,
          message: 'Room changed',
          data: member({
            room: { id: roomA.id, name: 'Room A', since: '2026-11-01' },
          }),
        });
      }),
    );
    const maruf = member();
    const rooms = roomsBody([roomA]);
    let moved: Member | null = null;
    const onMoved = (changed: Member) => (moved = changed);
    await render(
      <template>
        <RoomEditor @member={{maruf}} @rooms={{rooms}} @onMoved={{onMoved}} />
      </template>,
    );

    await select('[data-test-member-room]', roomA.id);
    await fillIn('[data-test-member-room-on]', '2026-11-21');
    await click('[data-test-move-member]');

    assert.deepEqual(sent, [{ room_id: roomA.id, on: '2026-11-21' }]);
    assert.strictEqual((moved as Member | null)?.room?.name, 'Room A');
  });

  test('shows "Room B is full: 2 beds." when the API refuses the move', async function (assert) {
    // GIVEN the API refuses a move into Room B (400): it is full
    // WHEN  the owner moves Maruf into Room B
    // THEN  the editor says why
    const refusal = 'Room B is full: 2 beds.';
    worker.use(
      http.put('*/api/v1/members/:id/room', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 400 },
        ),
      ),
    );
    const maruf = member();
    const rooms = roomsBody([{ ...roomB, people: [] }]);
    const onMoved = () => {};
    await render(
      <template>
        <RoomEditor @member={{maruf}} @rooms={{rooms}} @onMoved={{onMoved}} />
      </template>,
    );

    await select('[data-test-member-room]', roomB.id);
    await fillIn('[data-test-member-room-on]', '2026-11-21');
    await click('[data-test-move-member]');

    assert.dom('[data-test-member-room-error]').hasText(refusal);
  });

  test('their own room shows as theirs, not as full', async function (assert) {
    // GIVEN Maruf lives in Room B, whose 2 beds are Hijam's and his
    // WHEN  his Room editor is rendered
    // THEN  Room B is chosen and shown as "Room B", not "Room B (full)"
    const maruf = member({
      room: { id: roomB.id, name: 'Room B', since: '2026-11-01' },
    });
    const rooms = roomsBody([roomB]);
    const onMoved = () => {};
    await render(
      <template>
        <RoomEditor @member={{maruf}} @rooms={{rooms}} @onMoved={{onMoved}} />
      </template>,
    );

    assert.dom('[data-test-member-room]').hasValue(roomB.id);
    assert
      .dom(`[data-test-member-room] option[value="${roomB.id}"]`)
      .hasText('Room B')
      .isNotDisabled();
  });
});
