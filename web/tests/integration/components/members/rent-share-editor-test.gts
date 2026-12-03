import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { member } from 'colivo-web/tests/helpers/members';
import {
  NEXT_MONTH,
  roomB,
  roomsBody,
  THIS_MONTH,
} from 'colivo-web/tests/helpers/rooms';
import MemberPage from 'colivo-web/components/members/member-page';

const TICK = '[data-test-shares-rent]';
const equally = roomsBody([roomB], { rent_basis: 'equal' });
const byRoom = roomsBody([roomB]);
const equallySoon = roomsBody([roomB], {
  rent_basis_change: { rent_basis: 'equal', starts_on: NEXT_MONTH },
});

/** The API answers these rooms, read when Change room is pressed. */
function roomsAre(rooms: typeof equally) {
  worker.use(
    http.get('*/api/v1/rooms', () =>
      HttpResponse.json({ success: true, message: 'Rooms', data: rooms }),
    ),
  );
}

module('Integration | Component | members/rent-share-editor', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('the owner includes a member with no room in the rent, and takes them out', async function (assert) {
    // GIVEN rent shared equally, and Maruf in no room
    // WHEN  the owner ticks "Shares the rent", and then unticks it
    // THEN  each is sent, and the tick follows the answer
    this.owner.lookup('service:session').me = me('owner');
    const sent: unknown[] = [];
    let maruf = member();
    roomsAre(equally);
    worker.use(
      http.put('*/api/v1/members/:id/rent-share', async ({ request }) => {
        const body = (await request.json()) as { shares_rent: boolean };
        sent.push(body);
        maruf = { ...maruf, ...body };
        return HttpResponse.json({
          success: true,
          message: 'Rent share saved',
          data: maruf,
        });
      }),
    );
    const shown = member();
    const members = [shown];
    await render(
      <template>
        <MemberPage @members={{members}} @memberId={{shown.id}} />
      </template>,
    );

    await click('[data-test-change-room]');
    assert.dom(TICK).isNotChecked();
    await click(TICK);
    assert.dom(TICK).isChecked();
    await click(TICK);

    assert.dom(TICK).isNotChecked();
    assert.deepEqual(sent, [{ shares_rent: true }, { shares_rent: false }]);
  });

  test('only the owner sees it, under Everyone equally, for someone with no room', async function (assert) {
    // GIVEN Maruf, with and without a room, and each way of sharing rent
    // WHEN  the owner, or a manager, presses Change room on his page
    // THEN  the tick is there only for the owner, with no room, while rent is
    //       shared equally, or will be from next month
    const session = this.owner.lookup('service:session');
    const store = this.owner.lookup('service:store');
    const inRoomB = {
      id: roomB.id,
      name: 'Room B',
      since: THIS_MONTH,
      leaves_on: null,
    };
    const cases = [
      { role: 'owner', maruf: member(), rooms: equally, seen: 1 },
      { role: 'owner', maruf: member(), rooms: equallySoon, seen: 1 },
      { role: 'owner', maruf: member(), rooms: byRoom, seen: 0 },
      {
        role: 'owner',
        maruf: member({ room: inRoomB }),
        rooms: equally,
        seen: 0,
      },
      { role: 'manager', maruf: member(), rooms: equally, seen: 0 },
    ] as const;

    for (const { role, maruf, rooms, seen } of cases) {
      session.me = me(role);
      roomsAre(rooms);
      store.clearCache();
      const members = [maruf];
      await render(
        <template>
          <MemberPage @members={{members}} @memberId={{maruf.id}} />
        </template>,
      );
      await click('[data-test-change-room]');
      assert.dom(TICK).exists({ count: seen });
    }
  });
});
