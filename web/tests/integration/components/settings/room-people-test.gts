import { module, test } from 'qunit';
import { click, findAll, render, select } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { me } from 'colivo-web/tests/helpers/accounts';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import {
  NEXT_MONTH,
  person,
  room,
  roomB,
  roomsApi,
  roomsBody,
  THIS_MONTH,
} from 'colivo-web/tests/helpers/rooms';
import RoomPeople from 'colivo-web/components/settings/room-people';

const inRoomB = {
  id: roomB.id,
  name: 'Room B',
  since: '2026-11-01',
  leaves_on: null,
};
const maruf = member({ room: inRoomB });
/** Back next month: no room before then. */
const hijam = member({
  id: '01a1fd00-0000-7000-8000-000000000011',
  name: 'Hijam',
  room: { ...inRoomB, id: 'other', name: 'Room A' },
  move_from: NEXT_MONTH,
});

module('Integration | Component | settings/room-people', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('adds someone who lives in the home and is not in this room, from the first month allowed', async function (assert) {
    // GIVEN Room B (2 beds) with Maruf; Hijam, of Room A, is back from
    //       December; Rabbi lives in the home in no room; Karim left, and Nadia
    //       doesn't live there
    // WHEN  the owner presses "+ Add a member", chooses Hijam and presses Add
    // THEN  only Hijam and Rabbi were offered; From has December 2026 alone;
    //       it is sent in one request, and the page is given the new table
    const log = requestLog();
    const sent: unknown[] = [];
    const ours = room({ people: [person()] });
    const everyone = [
      owner,
      maruf,
      hijam,
      member({ id: 'karim', name: 'Karim', status: 'inactive' }),
      member({ id: 'nadia', name: 'Nadia', move_from: null }),
    ];
    worker.use(
      log.handler,
      http.post('*/api/v1/rooms/:id/people', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...roomsApi([ours], everyone),
      ...membersApi(everyone),
    );
    const rooms = roomsBody([ours]);
    const tables: string[][] = [];
    const onChanged = (table: typeof rooms) =>
      tables.push(table.rooms[0]!.coming.map(({ name }) => name));
    await render(
      <template>
        <RoomPeople @room={{ours}} @rooms={{rooms}} @onChanged={{onChanged}} />
      </template>,
    );

    await click('[data-test-add-person]');
    assert.deepEqual(
      findAll('[data-test-person] option').map((each) =>
        each.textContent.trim(),
      ),
      ['Choose', 'Hijam · Room A', 'Rabbi Hasan · no room'],
    );
    await select('[data-test-person]', hijam.id);
    assert.dom('[data-test-person-from]').hasValue(NEXT_MONTH);
    assert.dom('[data-test-person-from] option').exists({ count: 1 });
    log.clear();
    await click('[data-test-person-submit]');

    assert.deepEqual(sent, [
      { membership_id: hijam.id, starts_on: NEXT_MONTH },
    ]);
    assert.deepEqual(await log.sent(), [`POST rooms/${ours.id}/people`]);
    assert.deepEqual(tables, [['Hijam']]);
    assert.dom('[data-test-person]').doesNotExist('the form closed');
  });

  test('asks for the person before it sends anything', async function (assert) {
    // GIVEN Room B with a free bed
    // WHEN  the owner presses Add with nobody chosen
    // THEN  it is said under the field, and nothing is sent
    const log = requestLog();
    const ours = room({ people: [person()] });
    worker.use(log.handler, ...membersApi([maruf, hijam]));
    const rooms = roomsBody([ours]);
    const onChanged = () => {};
    await render(
      <template>
        <RoomPeople @room={{ours}} @rooms={{rooms}} @onChanged={{onChanged}} />
      </template>,
    );
    await click('[data-test-add-person]');
    log.clear();

    await click('[data-test-person-submit]');

    assert
      .dom('[data-test-field="membership_id"] [data-test-field-error]')
      .hasText('Member is required.');
    assert.deepEqual(await log.sent(), []);
  });

  test('a full room says so and offers no one', async function (assert) {
    // GIVEN Room B, with Hijam and Maruf in its 2 beds
    // WHEN  it is rendered for the owner
    // THEN  it says it is full, and there is no "+ Add a member"
    const rooms = roomsBody([roomB]);
    const onChanged = () => {};
    await render(
      <template>
        <RoomPeople @room={{roomB}} @rooms={{rooms}} @onChanged={{onChanged}} />
      </template>,
    );

    assert.dom('[data-test-room-full]').hasText('Room B is full: 2 beds.');
    assert.dom('[data-test-add-person]').doesNotExist();
  });

  test('says why when the API refuses, and keeps the form', async function (assert) {
    // GIVEN Room B looks like it has a free bed, but someone just took it
    // WHEN  the owner adds Rabbi
    // THEN  the form says the room is full, and stays open
    const refusal = 'Room B is full: 2 beds.';
    const ours = room({ people: [person()] });
    worker.use(
      http.post('*/api/v1/rooms/:id/people', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 400 },
        ),
      ),
      ...membersApi([owner, maruf]),
    );
    const rooms = roomsBody([ours]);
    const onChanged = () => {};
    await render(
      <template>
        <RoomPeople @room={{ours}} @rooms={{rooms}} @onChanged={{onChanged}} />
      </template>,
    );

    await click('[data-test-add-person]');
    await select('[data-test-person]', owner.id);
    await click('[data-test-person-submit]');

    assert.dom('[data-test-person-error]').hasText(refusal);
    assert.dom('[data-test-person]').hasValue(owner.id);
  });

  /** Room B (3 beds): Hijam there, Maruf leaving, Rabbi coming. */
  const withPlans = room({
    beds: 3,
    people: [
      person({ membership_id: 'hijam', name: 'Hijam' }),
      person({ leaves_on: NEXT_MONTH }),
    ],
    coming: [
      person({
        membership_id: owner.id,
        name: 'Rabbi Hasan',
        since: NEXT_MONTH,
      }),
    ],
  });

  test('says who is leaving and who is coming, with nothing to press for a member', async function (assert) {
    // GIVEN Room B with Hijam, Maruf leaving after November, and Rabbi coming
    //       in December
    // WHEN  a member looks at its people
    // THEN  each says since, until or from when, and there is no button
    const rooms = roomsBody([withPlans]);
    await render(
      <template><RoomPeople @room={{withPlans}} @rooms={{rooms}} /></template>,
    );

    const row = (name: string) => `[data-test-person-row="${name}"]`;
    assert.dom(row('Hijam')).includesText('Hijam since Nov 2026');
    assert.dom(row('Maruf')).includesText('until the end of Nov 2026');
    assert.dom(row('Rabbi Hasan')).includesText('Rabbi Hasan from Dec 2026');
    assert.dom('button').doesNotExist();
  });

  test('Remove asks first, then takes them out from the month chosen', async function (assert) {
    // GIVEN Room B with Hijam and Maruf, rent by room
    // WHEN  the owner presses Remove on Maruf and Cancel; then Remove, from
    //       December, and confirms
    // THEN  Cancel sends nothing; then it is one request with the month, and
    //       the page is given the new table
    this.owner.lookup('service:session').me = me('owner');
    const log = requestLog();
    worker.use(log.handler, ...roomsApi([roomB]));
    const rooms = roomsBody([roomB]);
    const ends: Array<string | null> = [];
    const onChanged = (table: typeof rooms) =>
      ends.push(...table.rooms[0]!.people.map((each) => each.leaves_on));
    await render(
      <template>
        <RoomPeople @room={{roomB}} @rooms={{rooms}} @onChanged={{onChanged}} />
      </template>,
    );

    await click('[data-test-remove-person="Maruf"]');
    assert
      .dom('[data-test-remove-person-dialog] h2')
      .hasText('Remove Maruf from Room B?');
    assert.dom('[data-test-leave-from]').hasValue(THIS_MONTH);
    assert.dom('[data-test-go-on-sharing]').doesNotExist('rent by room');
    await click('[data-test-confirm-cancel]');
    assert.deepEqual(await log.sent(), []);
    await click('[data-test-remove-person="Maruf"]');
    await select('[data-test-leave-from]', NEXT_MONTH);
    await click('[data-test-confirm]');

    assert.deepEqual(await log.sent(), [
      `DELETE rooms/${roomB.id}/people/${maruf.id}?starts_on=${NEXT_MONTH}&shares_rent=false`,
    ]);
    assert.deepEqual(ends, [null, NEXT_MONTH]);
    assert.dom('[data-test-remove-person-dialog]').doesNotExist();
  });

  test('the owner lets someone removed go on sharing an equal rent', async function (assert) {
    // GIVEN rent shared equally, and Maruf in Room B
    // WHEN  a manager, and then the owner, removes him; the owner ticks
    //       "Shares the rent"
    // THEN  the manager has no tick; the owner's is off at first, and is sent
    const session = this.owner.lookup('service:session');
    const log = requestLog();
    worker.use(log.handler, ...roomsApi([roomB]));
    const rooms = roomsBody([roomB], { rent_basis: 'equal' });
    const onChanged = () => {};
    session.me = me('manager');
    await render(
      <template>
        <RoomPeople @room={{roomB}} @rooms={{rooms}} @onChanged={{onChanged}} />
      </template>,
    );
    await click('[data-test-remove-person="Maruf"]');
    assert.dom('[data-test-go-on-sharing]').doesNotExist();
    await click('[data-test-confirm-cancel]');

    session.me = me('owner');
    await click('[data-test-remove-person="Maruf"]');
    assert.dom('[data-test-go-on-sharing]').isNotChecked();
    await click('[data-test-go-on-sharing]');
    await click('[data-test-confirm]');

    assert.deepEqual(await log.sent(), [
      `DELETE rooms/${roomB.id}/people/${maruf.id}?starts_on=${THIS_MONTH}&shares_rent=true`,
    ]);
  });

  test('Keep undoes a leaving; removing someone coming cancels the plan', async function (assert) {
    // GIVEN Room B with Maruf leaving after November and Rabbi coming in
    //       December
    // WHEN  the owner presses Keep on Maruf, then Remove on Rabbi and confirms
    // THEN  Maruf is put in Room B from this month; Rabbi's dialog has no
    //       month to choose, and he is removed
    const log = requestLog();
    const sent: unknown[] = [];
    worker.use(
      log.handler,
      http.post('*/api/v1/rooms/:id/people', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...roomsApi([withPlans], [owner, maruf]),
    );
    const rooms = roomsBody([withPlans]);
    const onChanged = () => {};
    await render(
      <template>
        <RoomPeople
          @room={{withPlans}}
          @rooms={{rooms}}
          @onChanged={{onChanged}}
        />
      </template>,
    );

    await click('[data-test-keep-person="Maruf"]');
    assert.deepEqual(sent, [
      { membership_id: maruf.id, starts_on: THIS_MONTH },
    ]);
    await click('[data-test-remove-person="Rabbi Hasan"]');
    assert.dom('[data-test-leave-from]').doesNotExist();
    await click('[data-test-confirm]');

    assert.strictEqual(
      (await log.sent()).at(-1),
      `DELETE rooms/${withPlans.id}/people/${owner.id}?starts_on=${NEXT_MONTH}&shares_rent=false`,
    );
  });

  test('says why when someone can not be removed or kept', async function (assert) {
    // GIVEN the API refuses: their old bed is promised to someone else
    // WHEN  the owner keeps Maruf, and removes Rabbi, who is coming
    // THEN  the first is said under the people, the second in the dialog
    const refusal = 'Room A is full: 1 bed.';
    const refuse = () =>
      HttpResponse.json(
        { success: false, message: refusal, errors: [refusal] },
        { status: 400 },
      );
    worker.use(
      http.post('*/api/v1/rooms/:id/people', refuse),
      http.delete('*/api/v1/rooms/:id/people/:member', refuse),
    );
    const rooms = roomsBody([withPlans]);
    const onChanged = () => {};
    await render(
      <template>
        <RoomPeople
          @room={{withPlans}}
          @rooms={{rooms}}
          @onChanged={{onChanged}}
        />
      </template>,
    );

    await click('[data-test-keep-person="Maruf"]');
    assert.dom('[data-test-keep-error]').hasText(refusal);
    await click('[data-test-remove-person="Rabbi Hasan"]');
    await click('[data-test-confirm]');

    assert.dom('[data-test-confirm-error]').hasText(refusal);
  });
});
