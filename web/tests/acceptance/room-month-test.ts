import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import {
  person,
  room,
  roomsBody,
  THIS_MONTH,
} from 'colivo-web/tests/helpers/rooms';

const inRoomB = {
  id: room().id,
  name: 'Room B',
  since: THIS_MONTH,
  leaves_on: null,
};
const rabbi = { ...owner, room: inRoomB };
const maruf = member({ room: inRoomB });

/** Our Flat: ৳20,000 shared equally, by who is in Room B and `without`. */
function table(inRoom: string[], without: string[] = []) {
  const members = inRoom.length + without.length;
  const people = [rabbi, maruf]
    .filter(({ name }) => inRoom.includes(name))
    .map(({ id, name }) => person({ membership_id: id, name }));
  return roomsBody([room({ people, each_pays: null })], {
    rent_basis: 'equal',
    landlord_rent: '20000.00',
    members,
    share: (20000 / members).toFixed(2),
    sharers_without_room: without,
  });
}

/** Leaving a room, and sharing the rent without one (group 16). */
module('Acceptance | rooms by month', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: owner removes a member from a room, then includes them in the rent', async function (assert) {
    // GIVEN Rabbi, the owner, and Maruf in Room B, sharing ৳20,000 equally;
    //       Members and Rooms were just opened
    // WHEN  Rabbi removes Maruf on the room's page, opens Members and ticks
    //       that he shares the rent, then opens Rooms
    // THEN  the removal is one request; Members shows Maruf with no room and
    //       no other; his page reads his stays, the tick is one more, and
    //       Rooms is read once: both pay
    //       ৳10,000, Maruf with no room
    const log = requestLog();
    let rooms = table(['Rabbi Hasan', 'Maruf']);
    const answer = () =>
      HttpResponse.json({ success: true, message: 'Rooms', data: rooms });
    worker.use(
      log.handler,
      loggedInAs('owner', { room: inRoomB }),
      http.get('*/api/v1/rooms', answer),
      http.delete('*/api/v1/rooms/:id/people/:member', () => {
        rooms = table(['Rabbi Hasan']);
        return answer();
      }),
      http.put('*/api/v1/members/:id/rent-share', () => {
        rooms = table(['Rabbi Hasan'], ['Maruf']);
        return HttpResponse.json({
          success: true,
          message: 'Rent share saved',
          data: { ...maruf, room: null, shares_rent: true },
        });
      }),
      ...membersApi([rabbi, maruf]),
    );
    await visit('/members');
    await visit(`/settings/rooms/${inRoomB.id}`);
    log.clear();

    await click('[data-test-remove-person="Maruf"]');
    await click('[data-test-confirm]');
    assert.dom('[data-test-person-row="Maruf"]').doesNotExist();
    await visit('/members');
    const row = '[data-test-member-row="Maruf"] [data-test-member-room-name]';
    assert.dom(row).hasText('—');
    assert.deepEqual(await log.sent(), [
      `DELETE rooms/${inRoomB.id}/people/${maruf.id}?starts_on=${THIS_MONTH}&shares_rent=false`,
    ]);

    log.clear();
    await click('[data-test-member-row="Maruf"]');
    await click('[data-test-change-room]');
    await click('[data-test-shares-rent]');
    await visit('/settings/rooms');

    assert.deepEqual(await log.sent(), [
      `GET members/${maruf.id}/stays`,
      `GET away-days?membership_id=${maruf.id}`,
      `PUT members/${maruf.id}/rent-share`,
      'GET rooms',
    ]);
    assert
      .dom('[data-test-rooms-share]')
      .includesText('shared by 2 members: ৳10,000 each');
  });

  test('a planned move shows on Members', async function (assert) {
    // GIVEN Maruf in Room B until the end of November, coming to Room A in
    //       December; and Sumi, who leaves Room B then
    // WHEN  the owner opens Members
    // THEN  Maruf's room says both, and Sumi's says until when
    const leaving = { ...inRoomB, leaves_on: '2026-12-01' };
    const coming_room = {
      id: 'a',
      name: 'Room A',
      since: '2026-12-01',
      leaves_on: null,
    };
    worker.use(
      loggedInAs('owner'),
      ...membersApi([
        rabbi,
        { ...maruf, room: leaving, coming_room },
        member({ id: 'sumi', name: 'Sumi', room: leaving }),
      ]),
    );

    await visit('/members');

    const room = (name: string) =>
      `[data-test-member-row="${name}"] [data-test-member-room-name]`;
    assert.dom(room('Maruf')).hasText('Room B Room A from Dec 2026');
    assert.dom(room('Sumi')).hasText('Room B until the end of Nov 2026');
  });
});
