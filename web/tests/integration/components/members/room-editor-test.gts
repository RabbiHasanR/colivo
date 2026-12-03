import { module, test } from 'qunit';
import { click, findAll, render, select } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { member, type Member } from 'colivo-web/tests/helpers/members';
import {
  NEXT_MONTH,
  person,
  room,
  roomA,
  roomB,
  roomsBody,
  THIS_MONTH,
} from 'colivo-web/tests/helpers/rooms';
import RoomEditor from 'colivo-web/components/members/room-editor';

/** The months offered in From, as people read them. */
function months(): string[] {
  return findAll('[data-test-member-room-from] option').map((each) =>
    each.textContent.trim(),
  );
}

module('Integration | Component | members/room-editor', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('Room and From send the move, from this month at first', async function (assert) {
    // GIVEN Maruf, in no room, and Room A with a free bed, in November 2026
    // WHEN  the owner chooses Room A and presses Move; then Room A from
    //       December
    // THEN  this month and the next are offered, November chosen; Room A and
    //       the month are sent each time, and the page is told of the move
    const sent: unknown[] = [];
    worker.use(
      http.put('*/api/v1/members/:id/room', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          success: true,
          message: 'Room changed',
          data: member({
            room: {
              id: roomA.id,
              name: 'Room A',
              since: THIS_MONTH,
              leaves_on: null,
            },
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

    assert.deepEqual(months(), ['November 2026', 'December 2026']);
    await select('[data-test-member-room]', roomA.id);
    await click('[data-test-move-member]');
    await select('[data-test-member-room-from]', NEXT_MONTH);
    await click('[data-test-move-member]');

    assert.deepEqual(sent, [
      { room_id: roomA.id, starts_on: THIS_MONTH },
      { room_id: roomA.id, starts_on: NEXT_MONTH },
    ]);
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
    await click('[data-test-move-member]');

    assert.dom('[data-test-member-room-error]').hasText(refusal);
  });

  test('their own room shows as theirs, not as full', async function (assert) {
    // GIVEN Maruf lives in Room B, whose 2 beds are Hijam's and his
    // WHEN  his Room editor is rendered
    // THEN  Room B is chosen and shown as "Room B", not "Room B (full)"
    const maruf = member({
      room: {
        id: roomB.id,
        name: 'Room B',
        since: THIS_MONTH,
        leaves_on: null,
      },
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

  test('someone joining next month has only that month', async function (assert) {
    // GIVEN Maruf, who lives here from 10 Dec 2026, in November
    // WHEN  his Room editor is rendered
    // THEN  From has only December 2026
    const maruf = member({ joined_on: '2026-12-10', move_from: NEXT_MONTH });
    const rooms = roomsBody([roomA]);
    const onMoved = () => {};

    await render(
      <template>
        <RoomEditor @member={{maruf}} @rooms={{rooms}} @onMoved={{onMoved}} />
      </template>,
    );

    assert.deepEqual(months(), ['December 2026']);
  });

  test('a room whose bed frees next month can be chosen from then', async function (assert) {
    // GIVEN Room C (1 bed), which Hijam leaves after November, and Room D
    //       (1 bed), free now but promised to Sumi from December
    // WHEN  the owner chooses Room C for Maruf
    // THEN  From has only December 2026, and Room D is full
    const hijam = { membership_id: 'hijam', name: 'Hijam' };
    const sumi = { membership_id: 'sumi', name: 'Sumi' };
    const rooms = roomsBody([
      room({
        id: 'c',
        name: 'Room C',
        beds: 1,
        people: [person({ ...hijam, leaves_on: NEXT_MONTH })],
      }),
      room({
        id: 'd',
        name: 'Room D',
        beds: 1,
        coming: [person({ ...sumi, since: NEXT_MONTH })],
      }),
    ]);
    const maruf = member();
    const onMoved = () => {};
    await render(
      <template>
        <RoomEditor @member={{maruf}} @rooms={{rooms}} @onMoved={{onMoved}} />
      </template>,
    );

    await select('[data-test-member-room]', 'c');

    assert.deepEqual(months(), ['December 2026']);
    assert
      .dom('[data-test-member-room] option[value="d"]')
      .hasText('Room D (full)')
      .isDisabled();
  });
});
