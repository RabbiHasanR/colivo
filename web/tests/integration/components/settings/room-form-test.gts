import { module, test } from 'qunit';
import {
  click,
  fillIn,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { pngFile, uploadLog, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  NEXT_MONTH,
  roomA,
  roomB,
  roomsApi,
  roomsBody,
  THIS_MONTH,
  type Rooms,
} from 'colivo-web/tests/helpers/rooms';
import RoomForm from 'colivo-web/components/settings/room-form';

const MONTHS = [THIS_MONTH, NEXT_MONTH];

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
    // THEN  those are sent, and the page is given the rooms table answered
    const sent: unknown[] = [];
    worker.use(
      http.post('*/api/v1/rooms', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          { success: true, message: 'Room added', data: roomsBody([roomA]) },
          { status: 201 },
        );
      }),
    );
    let saved: Rooms | null = null;
    const onSaved = (rooms: Rooms) => (saved = rooms);
    await render(<template><RoomForm @onSaved={{onSaved}} /></template>);

    await fillInRoomA();
    await click('[data-test-room-submit]');

    assert.deepEqual(sent, [{ name: 'Room A', rent: '6670', beds: 1 }]);
    assert.deepEqual(
      (saved as Rooms | null)?.rooms.map((each) => each.name),
      ['Room A'],
    );
  });

  test('shows "There\'s already a room called Room B." when the name is taken', async function (assert) {
    // GIVEN the home already has Room B; the API refuses the name with 409
    // WHEN  the owner adds "room b"
    // THEN  the form says so, and the page isn't told of a new room
    const refusal = "There's already a room called Room B.";
    worker.use(
      http.post('*/api/v1/rooms', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 409 },
        ),
      ),
    );
    let saved = 0;
    const onSaved = () => (saved += 1);
    await render(<template><RoomForm @onSaved={{onSaved}} /></template>);

    await fillInRoomA();
    await fillIn('[data-test-room-name]', 'room b');
    await click('[data-test-room-submit]');

    assert.dom('[data-test-room-error]').hasText(refusal);
    assert.strictEqual(saved, 0);
  });

  test("shows a field's message from a 422 next to that field", async function (assert) {
    // GIVEN the API refuses 60 beds with 422 (at most 50; the form's own
    //       check only knows "1 or more")
    // WHEN  the owner adds a room with 60 beds
    // THEN  the Beds field shows the API's message
    worker.use(
      http.post('*/api/v1/rooms', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'Validation Error',
            errors: ['body.beds: Input should be less than or equal to 50'],
          },
          { status: 422 },
        ),
      ),
    );
    const onSaved = () => {};
    await render(<template><RoomForm @onSaved={{onSaved}} /></template>);

    await fillInRoomA();
    await fillIn('[data-test-room-beds]', '60');
    await click('[data-test-room-submit]');

    assert
      .dom('[data-test-field="beds"] [data-test-field-error]')
      .hasText('Input should be less than or equal to 50');
  });

  test('photos picked for a new room show, and go with it in its one save', async function (assert) {
    // GIVEN "Add a room", filled in for Room A
    // WHEN  the owner picks three photos together, takes the first off and
    //       presses "Add room"
    // THEN  the other two show and are sent with the room, in order, in one
    //       request
    const uploads = uploadLog();
    const log = requestLog();
    const sent: unknown[] = [];
    worker.use(
      log.handler,
      ...uploadsApi(uploads),
      http.post('*/api/v1/rooms', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          { success: true, message: 'Room added', data: roomsBody([roomA]) },
          { status: 201 },
        );
      }),
    );
    const onSaved = () => {};
    await render(
      <template>
        <RoomForm @photosMax={{5}} @months={{MONTHS}} @onSaved={{onSaved}} />
      </template>,
    );
    await fillInRoomA();
    await triggerEvent('[data-test-add-photo] input', 'change', {
      files: [pngFile('bed.png'), pngFile('window.png'), pngFile('door.png')],
    });
    assert.dom('[data-test-photos-count]').hasText('Room photos · 3 of 5');

    await click(`[data-test-remove-photo="${uploads.started[0]!.id}"]`);
    await click('[data-test-confirm]');
    assert.dom('[data-test-photo]').exists({ count: 2 });
    log.clear();
    await click('[data-test-room-submit]');

    const photo_ids = uploads.started.slice(1).map(({ id }) => id);
    assert.deepEqual(sent, [
      { name: 'Room A', rent: '6670', beds: 1, photo_ids },
    ]);
    assert.deepEqual(await log.sent(), ['POST rooms']);
  });

  /** Pick someone for the new room, from a month. */
  async function pick(id: string, month = THIS_MONTH): Promise<void> {
    await click('[data-test-add-person]');
    await select('[data-test-person]', id);
    await select('[data-test-person-from]', month);
    await click('[data-test-person-submit]');
  }

  test('people picked for a new room go with it, each from their month', async function (assert) {
    // GIVEN "Add a room", filled in for Room A; Rabbi, Maruf and Hijam live in
    //       the home since November
    // WHEN  the owner picks Rabbi, Maruf and Hijam, takes Rabbi off, and
    //       presses "Add room"
    // THEN  someone picked isn't offered again, and Maruf and Hijam are sent
    //       with the room, each with their month, in one request
    const hijam = member({ id: 'hijam', name: 'Hijam' });
    const log = requestLog();
    const sent: unknown[] = [];
    worker.use(
      log.handler,
      http.post('*/api/v1/rooms', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          { success: true, message: 'Room added', data: roomsBody([roomA]) },
          { status: 201 },
        );
      }),
      ...membersApi([owner, member(), hijam]),
    );
    const onSaved = () => {};
    await render(
      <template>
        <RoomForm @photosMax={{5}} @months={{MONTHS}} @onSaved={{onSaved}} />
      </template>,
    );
    await fillInRoomA();

    await pick(owner.id);
    await pick(member().id);
    await click('[data-test-add-person]');
    assert.dom('[data-test-person] option').exists({ count: 2 });
    assert.dom('[data-test-person]').includesText('Hijam');
    await click('[data-test-person-cancel]');
    await pick(hijam.id, NEXT_MONTH);
    await click('[data-test-unpick-person="Rabbi Hasan"]');
    assert.dom('[data-test-picked-person]').exists({ count: 2 });
    log.clear();
    await click('[data-test-room-submit]');

    assert.deepEqual(sent, [
      {
        name: 'Room A',
        rent: '6670',
        beds: 1,
        people: [
          { membership_id: member().id, starts_on: THIS_MONTH },
          { membership_id: hijam.id, starts_on: NEXT_MONTH },
        ],
      },
    ]);
    assert.deepEqual(await log.sent(), ['POST rooms']);
  });

  test('someone chosen but not added yet is not forgotten', async function (assert) {
    // GIVEN "Add a room", filled in for Room A, with Rabbi chosen but "Add"
    //       not pressed
    // WHEN  the owner presses "Add room", then Cancel beside Rabbi and "Add
    //       room" again
    // THEN  the first says to add or cancel Rabbi, and sends nothing; the
    //       second sends the room
    const log = requestLog();
    worker.use(log.handler, ...roomsApi(), ...membersApi([owner]));
    const onSaved = () => {};
    await render(
      <template>
        <RoomForm @photosMax={{5}} @months={{MONTHS}} @onSaved={{onSaved}} />
      </template>,
    );
    await fillInRoomA();
    await click('[data-test-add-person]');
    await select('[data-test-person]', owner.id);
    log.clear();

    await click('[data-test-room-submit]');
    assert
      .dom('[data-test-room-error]')
      .hasText('Press Add for Rabbi Hasan first, or Cancel.');
    assert.deepEqual(await log.sent(), []);
    await click('[data-test-person-cancel]');
    await click('[data-test-room-submit]');

    assert.deepEqual(await log.sent(), ['POST rooms']);
  });

  test('a refused new room says why and keeps its photos and people', async function (assert) {
    // GIVEN Room A with 1 bed, a photo, and Rabbi and Maruf picked; the API
    //       refuses the room: it is full
    // WHEN  the owner presses "Add room"
    // THEN  the form says so, with everything still filled in
    const refusal = 'Room A is full: 1 bed.';
    worker.use(
      http.post('*/api/v1/rooms', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 400 },
        ),
      ),
      ...uploadsApi(),
      ...membersApi([owner, member()]),
    );
    const onSaved = () => {};
    await render(
      <template>
        <RoomForm @photosMax={{5}} @months={{MONTHS}} @onSaved={{onSaved}} />
      </template>,
    );
    await fillInRoomA();
    await triggerEvent('[data-test-add-photo] input', 'change', {
      files: [pngFile('bed.png')],
    });
    await pick(owner.id);
    await pick(member().id);

    await click('[data-test-room-submit]');

    assert.dom('[data-test-room-error]').hasText(refusal);
    assert.dom('[data-test-room-name]').hasValue('Room A');
    assert.dom('[data-test-photo]').exists({ count: 1 });
    assert.dom('[data-test-picked-person]').exists({ count: 2 });
  });

  test('under Everyone equally, Add and Edit neither show nor send a rent', async function (assert) {
    // GIVEN "Our Flat" shares rent equally, and Room B exists
    // WHEN  the owner adds Room C with 2 beds, then edits Room B's beds
    // THEN  neither form has a rent field, and neither sends a rent; the
    //       edit sends only the beds
    const sent: unknown[] = [];
    worker.use(
      http.post('*/api/v1/rooms', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          { success: true, message: 'Room added', data: roomsBody([roomB]) },
          { status: 201 },
        );
      }),
      http.patch('*/api/v1/rooms/:id', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          success: true,
          message: 'Room saved',
          data: roomsBody([roomB]),
        });
      }),
    );
    const onSaved = () => {};
    await render(
      <template><RoomForm @rentBasis="equal" @onSaved={{onSaved}} /></template>,
    );
    assert.dom('[data-test-room-rent]').doesNotExist();
    await fillIn('[data-test-room-name]', 'Room C');
    await fillIn('[data-test-room-beds]', '2');
    await click('[data-test-room-submit]');
    const room = roomB;
    await render(
      <template>
        <RoomForm @room={{room}} @rentBasis="equal" @onSaved={{onSaved}} />
      </template>,
    );
    assert.dom('[data-test-room-rent]').doesNotExist();
    await fillIn('[data-test-room-beds]', '3');
    await click('[data-test-room-submit]');

    assert.deepEqual(sent, [{ name: 'Room C', beds: 2 }, { beds: 3 }]);
  });

  test('on Edit, Save room stays off until a field changes', async function (assert) {
    // GIVEN Room B's edit form
    // WHEN  it opens, then its beds change to 3
    // THEN  Save room is off at first, and on after the change
    const room = roomB;
    const onSaved = () => {};
    await render(
      <template><RoomForm @room={{room}} @onSaved={{onSaved}} /></template>,
    );

    assert.dom('[data-test-room-submit]').isDisabled();
    await fillIn('[data-test-room-beds]', '3');

    assert.dom('[data-test-room-submit]').isEnabled();
  });

  test('on Edit, the same name with a space and the same rent keep Save room off', async function (assert) {
    // GIVEN Room B's edit form: ৳7,775 a month
    // WHEN  a space is typed after its name, and its rent as "7775.00"
    // THEN  Save room stays off: nothing really changed
    const room = { ...roomB, rent: '7775.00' };
    const onSaved = () => {};
    await render(
      <template><RoomForm @room={{room}} @onSaved={{onSaved}} /></template>,
    );

    await fillIn('[data-test-room-name]', `${room.name} `);
    await fillIn('[data-test-room-rent]', '7775.00');

    assert.dom('[data-test-room-submit]').isDisabled();
  });

  test('Add with nothing typed shows what is missing and sends nothing', async function (assert) {
    // GIVEN an empty "Add a room" form
    // WHEN  the owner presses "Add room"
    // THEN  the name and beds say what is wrong, and no request is made
    let sent = 0;
    worker.use(
      http.all('*/api/v1/rooms', () => {
        sent += 1;
        return HttpResponse.json({ success: true, message: 'ok', data: {} });
      }),
    );
    const onSaved = () => {};
    await render(<template><RoomForm @onSaved={{onSaved}} /></template>);

    await click('[data-test-room-submit]');

    assert
      .dom('[data-test-field="name"]')
      .includesText('Room name is required.');
    assert
      .dom('[data-test-field="beds"]')
      .includesText('Beds must be a whole number of 1 or more.');
    assert.strictEqual(sent, 0, 'nothing sent');
  });
});
