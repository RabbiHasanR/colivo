import { module, test } from 'qunit';
import { click, fillIn, findAll, render, select } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import {
  person,
  room,
  roomB,
  roomsApi,
  roomsBody,
} from 'colivo-web/tests/helpers/rooms';
import RoomPeople from 'colivo-web/components/settings/room-people';

const inRoomB = { id: roomB.id, name: 'Room B', since: '2026-11-01' };
const maruf = member({ room: inRoomB });
/** Back from 5 Jan 2099: a move can't be dated before that. */
const hijam = member({
  id: '01a1fd00-0000-7000-8000-000000000011',
  name: 'Hijam',
  room: { ...inRoomB, id: 'other', name: 'Room A' },
  move_from: '2099-01-05',
});

module('Integration | Component | settings/room-people', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('adds someone who lives in the home and is not in this room, from the first day allowed', async function (assert) {
    // GIVEN Room B (2 beds) with Maruf; Hijam is in Room A, back from 5 Jan
    //       2099; Rabbi lives in the home in no room; Karim left, and Nadia
    //       doesn't live there
    // WHEN  the owner presses "+ Add a member", chooses Hijam and presses Add
    // THEN  only Hijam and Rabbi were offered; the date starts on 5 Jan 2099;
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
      tables.push(table.rooms[0]!.people.map(({ name }) => name));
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
    assert.dom('[data-test-person-on]').hasValue('2099-01-05');
    log.clear();
    await click('[data-test-person-submit]');

    assert.deepEqual(sent, [{ membership_id: hijam.id, on: '2099-01-05' }]);
    assert.deepEqual(await log.sent(), [`POST rooms/${ours.id}/people`]);
    assert.deepEqual(tables, [['Maruf', 'Hijam']]);
    assert.dom('[data-test-person]').doesNotExist('the form closed');
  });

  test('asks for the person and a day allowed before it sends anything', async function (assert) {
    // GIVEN Room B with a free bed, and Hijam, back from 5 Jan 2099
    // WHEN  the owner presses Add with nobody chosen, then with Hijam from
    //       4 Jan 2099
    // THEN  each is said under its field, and nothing is sent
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
    await select('[data-test-person]', hijam.id);
    await fillIn('[data-test-person-on]', '2099-01-04');
    await click('[data-test-person-submit]');

    assert
      .dom('[data-test-field="on"] [data-test-field-error]')
      .hasText('Choose 5 Jan 2099 or later.');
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
});
