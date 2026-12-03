import { module, test } from 'qunit';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  roomA,
  roomB,
  roomsBody,
  type Rooms,
} from 'colivo-web/tests/helpers/rooms';
import {
  pngFile,
  uploadLog,
  uploadsApi,
  viewUrl,
} from 'colivo-web/tests/helpers/files';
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

  test('adds a room photo, shows it, and removes it', async function (assert) {
    // GIVEN Room A's edit form, with no photo; the API takes uploads and photos
    // WHEN  the owner adds a photo, then presses Remove
    // THEN  the photo was sent and showed; then null was sent and it is gone
    const log = uploadLog();
    const sent: unknown[] = [];
    worker.use(
      ...uploadsApi(log),
      http.put('*/api/v1/rooms/:id/photo', async ({ request }) => {
        const { attachment_id } = (await request.json()) as {
          attachment_id: string | null;
        };
        sent.push(attachment_id);
        return HttpResponse.json({
          success: true,
          message: 'Photo saved',
          data: {
            ...roomA,
            photo_url: attachment_id && viewUrl(attachment_id),
          },
        });
      }),
    );
    const onSaved = () => {};
    await render(
      <template><RoomForm @room={{roomA}} @onSaved={{onSaved}} /></template>,
    );

    assert
      .dom('[data-test-room-photo]')
      .includesText('+ Room photo (optional)');
    await triggerEvent('[data-test-room-photo] input', 'change', {
      files: [pngFile('room-a.png')],
    });
    assert
      .dom('[data-test-room-photo] img')
      .hasAttribute('src', viewUrl(log.uploaded[0]!));
    await click('[data-test-remove-room-photo]');

    assert.deepEqual(sent, [log.uploaded[0], null]);
    assert.dom('[data-test-room-photo] img').doesNotExist();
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
