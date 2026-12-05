import { module, test } from 'qunit';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { membersApi, owner } from 'colivo-web/tests/helpers/members';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  NEXT_MONTH,
  person,
  room,
  roomA,
  roomB,
  roomsApi,
  roomsBody,
} from 'colivo-web/tests/helpers/rooms';
import RoomsPage from 'colivo-web/components/settings/rooms-page';

module('Integration | Component | settings/rooms-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("lists each room's people, rent and what each pays, and the All rooms row", async function (assert) {
    // GIVEN Room A (৳6,670, Rabbi in it) and Room B (৳7,775, Hijam and Maruf)
    // WHEN  the rooms page is rendered
    // THEN  each row shows its people, rent and each pays as the API sent
    //       them; All rooms shows 3 people and ৳14,445
    const rooms = roomsBody([
      room({
        ...roomA,
        people: [
          person({
            membership_id: '01a1fd00-0000-7000-8000-000000000002',
            name: 'Rabbi Hasan',
          }),
        ],
        each_pays: '6670.00',
      }),
      roomB,
    ]);

    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    assert.dom('[data-test-room-row]').exists({ count: 2 });
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-people]')
      .hasText('2 · Hijam, Maruf');
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-row-rent]')
      .hasText('৳7,775');
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-each-pays]')
      .hasText('৳3,887.50');
    assert
      .dom('[data-test-room-row="Room A"] [data-test-room-people]')
      .hasText('1 · Rabbi Hasan');
    assert.dom('[data-test-rooms-total-people]').hasText('3');
    assert.dom('[data-test-rooms-total-rent]').hasText('৳14,445');
  });

  test('shows "—" for what each pays in an empty room', async function (assert) {
    // GIVEN Room A, with nobody in it
    // WHEN  the rooms page is rendered
    // THEN  Room A's people say 0 and its each pays is "—"
    const rooms = roomsBody([roomA]);

    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    assert
      .dom('[data-test-room-row="Room A"] [data-test-room-people]')
      .hasText('0');
    assert
      .dom('[data-test-room-row="Room A"] [data-test-room-each-pays]')
      .hasText('—');
  });

  test('"Edit Room B" shows the room\'s values and saves the changes', async function (assert) {
    // GIVEN Room B at ৳7,775 with 2 beds
    // WHEN  the owner presses Edit on Room B, changes its rent to 8000 and saves
    // THEN  the form showed Room B's values, the change was sent, and the
    //       list shows ৳8,000
    const sent: unknown[] = [];
    worker.use(
      http.patch('*/api/v1/rooms/:id', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...roomsApi([roomB]),
    );
    const rooms = roomsBody([roomB]);
    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    await click('[data-test-edit-room="Room B"]');
    assert.dom('[data-test-room-form-title]').hasText('Edit Room B');
    assert.dom('[data-test-room-name]').hasValue('Room B');
    assert.dom('[data-test-room-rent]').hasValue('7775');
    assert.dom('[data-test-room-beds]').hasValue('2');
    await fillIn('[data-test-room-rent]', '8000');
    await click('[data-test-room-submit]');

    assert.deepEqual(sent, [{ rent: '8000' }], 'only what changed');
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-row-rent]')
      .hasText('৳8,000');
  });

  test('on Edit, a photo is saved as it is picked, and what was typed stays', async function (assert) {
    // GIVEN Room B open for editing, with "3" typed in Beds
    // WHEN  the owner adds a photo with the "+" tile, then saves the room
    // THEN  the photo is saved at once and Beds still says 3; Save sends only
    //       the beds
    const log = requestLog();
    const sent: unknown[] = [];
    worker.use(
      log.handler,
      http.patch('*/api/v1/rooms/:id', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...uploadsApi(),
      ...roomsApi([roomB]),
    );
    const rooms = roomsBody([roomB]);
    await render(<template><RoomsPage @rooms={{rooms}} /></template>);
    await click('[data-test-edit-room="Room B"]');
    await fillIn('[data-test-room-beds]', '3');

    await triggerEvent('[data-test-add-photo] input', 'change', {
      files: [pngFile('bed.png')],
    });

    assert.strictEqual(
      (await log.sent()).at(-1),
      `POST rooms/${roomB.id}/photos`,
    );
    assert.dom('[data-test-photo]').exists({ count: 1 });
    assert.dom('[data-test-room-beds]').hasValue('3');
    await click('[data-test-room-submit]');
    assert.deepEqual(sent, [{ beds: 3 }]);
  });

  test('on Edit, someone is added at once, and what was typed stays', async function (assert) {
    // GIVEN Room B (3 beds) with Hijam and Maruf, open for editing, with
    //       "8000" typed as its rent; Rabbi is in no room
    // WHEN  the owner adds Rabbi from the form
    // THEN  it is one save; the table and the form list the three, and the
    //       rent still says 8000
    const log = requestLog();
    const ours = { ...roomB, beds: 3 };
    worker.use(
      log.handler,
      ...roomsApi([ours], [owner]),
      ...membersApi([owner]),
    );
    const rooms = roomsBody([ours]);
    await render(<template><RoomsPage @rooms={{rooms}} /></template>);
    await click('[data-test-edit-room="Room B"]');
    await fillIn('[data-test-room-rent]', '8000');
    await click('[data-test-add-person]');
    await fillIn('[data-test-person]', owner.id);
    log.clear();

    await click('[data-test-person-submit]');

    assert.deepEqual(await log.sent(), [`POST rooms/${ours.id}/people`]);
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-people]')
      .hasText('3 · Hijam, Maruf, Rabbi Hasan');
    assert.dom('[data-test-person-row]').exists({ count: 3 });
    assert.dom('[data-test-room-rent]').hasValue('8000');
  });

  test('Remove room asks to confirm, then the room leaves the list', async function (assert) {
    // GIVEN Room A, with nobody in it
    // WHEN  the owner opens Edit on Room A, presses Remove room and confirms
    // THEN  a dialog asked "Remove Room A?", and Room A is no longer listed
    worker.use(...roomsApi([roomA]));
    const rooms = roomsBody([roomA]);
    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    await click('[data-test-edit-room="Room A"]');
    await click('[data-test-remove-room]');
    assert
      .dom('[data-test-remove-room-dialog]')
      .hasAttribute('aria-label', 'Remove Room A?');
    await click('[data-test-remove-room-confirm]');

    assert.dom('[data-test-remove-room-dialog]').doesNotExist();
    assert.dom('[data-test-room-row]').doesNotExist();
  });

  test('a room with people in it stays, and the dialog says why', async function (assert) {
    // GIVEN Room B, with Hijam and Maruf; the API refuses to remove it (400)
    // WHEN  the owner tries to remove Room B
    // THEN  the dialog shows "Move its people to another room first." and
    //       Room B is still listed
    const refusal = 'Move its people to another room first.';
    worker.use(
      http.delete('*/api/v1/rooms/:id', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 400 },
        ),
      ),
      ...roomsApi([roomB]),
    );
    const rooms = roomsBody([roomB]);
    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    await click('[data-test-edit-room="Room B"]');
    await click('[data-test-remove-room]');
    await click('[data-test-remove-room-confirm]');

    assert.dom('[data-test-remove-room-error]').hasText(refusal);
    assert.dom('[data-test-room-row="Room B"]').exists();
  });

  test("the All rooms row compares the rooms' total with the landlord's rent", async function (assert) {
    // GIVEN Room A and Room B, ৳14,445 in all, against a landlord's ৳15,645;
    //       and then the same rooms with no landlord rent set
    // WHEN  the rooms page is rendered for each
    // THEN  the first says "৳1,200 short of landlord"; the second says nothing
    const short = {
      ...roomsBody([roomA, roomB]),
      landlord_rent: '15645.00',
      rent_gap: '-1200.00',
    };
    const unset = roomsBody([roomA, roomB]);

    await render(<template><RoomsPage @rooms={{short}} /></template>);
    assert.dom('[data-test-rooms-gap]').hasText('৳1,200 short of landlord');

    await render(<template><RoomsPage @rooms={{unset}} /></template>);
    assert.dom('[data-test-rooms-gap]').hasNoText();
  });

  test('Cancel closes the Add and Edit forms without saving', async function (assert) {
    // GIVEN Room A and Room B
    // WHEN  the owner opens "Add a room", types a name and presses Cancel,
    //       then opens "Edit Room B", changes its name and presses Cancel
    // THEN  each form closes, nothing was sent, and "+ Add a room" is back
    const sent: string[] = [];
    worker.use(
      http.post('*/api/v1/rooms', () => {
        sent.push('POST');
        return undefined;
      }),
      http.patch('*/api/v1/rooms/:id', () => {
        sent.push('PATCH');
        return undefined;
      }),
      ...roomsApi([roomA, roomB]),
    );
    const rooms = roomsBody([roomA, roomB]);
    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    await click('[data-test-add-room]');
    assert.dom('dialog').hasAttribute('aria-label', 'Add a room');
    await fillIn('[data-test-room-name]', 'Room C');
    await click('[data-test-dialog-close]');
    assert.dom('dialog').doesNotExist();
    await click('[data-test-edit-room="Room B"]');
    await fillIn('[data-test-room-name]', 'Room Z');
    await click('[data-test-form-cancel]');

    assert.dom('[data-test-room-form]').doesNotExist();
    assert.dom('[data-test-add-room]').exists();
    assert.dom('[data-test-room-row="Room B"]').exists();
    assert.deepEqual(sent, []);
  });

  test('under Everyone equally, shows each share and no room rent or gap', async function (assert) {
    // GIVEN "Our Flat" shares the landlord's ৳15,645 equally among 4
    //       members; Room B has Hijam and Maruf
    // WHEN  the rooms page is rendered
    // THEN  it says "Landlord rent ৳15,645 shared by 4 members: ৳3,911.25
    //       each"; Room B's people pay ৳3,911.25; there is no Rent column,
    //       rent total or gap
    const rooms = roomsBody([{ ...roomB, each_pays: '3911.25' }], {
      rent_basis: 'equal',
      members: 4,
      share: '3911.25',
      landlord_rent: '15645.00',
    });

    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    assert
      .dom('[data-test-rooms-share]')
      .hasText('Landlord rent ৳15,645 shared by 4 members: ৳3,911.25 each');
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-each-pays]')
      .hasText('৳3,911.25');
    assert.dom('[data-test-room-row-rent]').doesNotExist();
    assert.dom('[data-test-rooms-total-rent]').doesNotExist();
    assert.dom('[data-test-rooms-gap]').doesNotExist();
  });

  test('under Everyone equally without the landlord rent, shows "—" and where to set it', async function (assert) {
    // GIVEN "Our Flat" shares rent equally among 4 members, and the
    //       landlord's rent isn't set
    // WHEN  the rooms page is rendered
    // THEN  each pays "—", with a link to Home & landlord to set the rent
    const rooms = roomsBody([roomB], {
      rent_basis: 'equal',
      members: 4,
    });
    (this.owner as unknown as { setupRouter(): void }).setupRouter();

    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    assert
      .dom('[data-test-rooms-share]')
      .hasText("Each pays —. Set the landlord's rent on Home & landlord.");
    assert
      .dom('[data-test-rooms-share] a')
      .hasAttribute('href', '/settings/home');
  });

  test('under Everyone equally, names who shares with no room, or says nobody has one', async function (assert) {
    // GIVEN the landlord's ৳20,000 shared equally by Rabbi, in a room, and
    //       Maruf, included with none; and then nobody in a room
    // WHEN  the rooms page is rendered for each
    // THEN  the first names Maruf; the second says nobody has a room yet
    const equal = { rent_basis: 'equal', landlord_rent: '20000.00' } as const;
    const withMaruf = roomsBody([roomA], {
      ...equal,
      members: 2,
      share: '10000.00',
      sharers_without_room: ['Maruf'],
    });
    const nobody = roomsBody([roomA], { ...equal, members: 0 });

    await render(<template><RoomsPage @rooms={{withMaruf}} /></template>);
    assert
      .dom('[data-test-rooms-share]')
      .hasText(
        'Landlord rent ৳20,000 shared by 2 members: ৳10,000 each. Maruf shares it with no room.',
      );

    await render(<template><RoomsPage @rooms={{nobody}} /></template>);
    assert
      .dom('[data-test-rooms-share]')
      .hasText('Each pays —. Nobody has a room yet.');
  });

  test('the table says who is coming to a room', async function (assert) {
    // GIVEN Room A, with nobody in it and Maruf coming in December
    // WHEN  the rooms page is rendered
    // THEN  its people say 0 now, and Maruf from Dec 2026
    const rooms = roomsBody([
      { ...roomA, coming: [person({ since: NEXT_MONTH })] },
    ]);

    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    assert.dom('[data-test-room-people]').hasText('0 · Maruf from Dec 2026');
  });

  test('says when a new way of sharing rent starts', async function (assert) {
    // GIVEN "Our Flat" shares rent by room this month, and Everyone equally
    //       was saved for 1 Dec 2026
    // WHEN  the rooms page is rendered
    // THEN  it says "From 1 Dec 2026, rent is shared equally."
    const rooms = roomsBody([roomB], {
      rent_basis_change: { rent_basis: 'equal', starts_on: '2026-12-01' },
    });

    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    assert
      .dom('[data-test-rent-basis-change]')
      .hasText('From 1 Dec 2026, rent is shared equally.');
  });

  test('adding a room makes one request and shows the table it answers', async function (assert) {
    // GIVEN Room B
    // WHEN  the owner adds Room A (৳6,670, 1 bed)
    // THEN  only the POST is sent (no rooms list), and the table shows both
    //       rooms and the new total
    const sent: string[] = [];
    worker.use(
      http.all('*/api/v1/rooms', ({ request }) => {
        sent.push(request.method);
        return undefined;
      }),
      ...roomsApi([roomB]),
    );
    const rooms = roomsBody([roomB]);
    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    await click('[data-test-add-room]');
    await fillIn('[data-test-room-name]', 'Room A');
    await fillIn('[data-test-room-rent]', '6670');
    await fillIn('[data-test-room-beds]', '1');
    await click('[data-test-room-submit]');

    assert.deepEqual(sent, ['POST']);
    assert.dom('[data-test-room-row]').exists({ count: 2 });
    assert.dom('[data-test-rooms-total-rent]').hasText('৳14,445');
  });

  test('read-only: shows the rooms with no Edit and no Add a room', async function (assert) {
    // GIVEN Room B with Hijam and Maruf, for someone who can't change rooms
    // WHEN  the rooms page is rendered read-only
    // THEN  Room B shows its people, rent and each pays, and there is no button
    const rooms = roomsBody([roomB]);

    await render(
      <template><RoomsPage @rooms={{rooms}} @readOnly={{true}} /></template>,
    );

    assert
      .dom('[data-test-room-row="Room B"]')
      .includesText('2 · Hijam, Maruf')
      .includesText('৳7,775')
      .includesText('৳3,887.50');
    assert.dom('button').doesNotExist();
  });

  test("read-only: says the landlord's rent isn't set, with nothing to do about it", async function (assert) {
    // GIVEN rent shared equally, and no landlord's rent yet
    // WHEN  the rooms page is rendered read-only
    // THEN  it says the rent isn't set, with no link to set it
    const rooms = roomsBody([roomB], { rent_basis: 'equal' });

    await render(
      <template><RoomsPage @rooms={{rooms}} @readOnly={{true}} /></template>,
    );

    assert
      .dom('[data-test-rooms-share]')
      .hasText("Each pays —. The landlord's rent isn't set yet.");
  });

  test("shows each room's beds", async function (assert) {
    // GIVEN Room B, with 2 beds
    // WHEN  the rooms page is rendered
    // THEN  Room B's row shows 2 under Beds
    const rooms = roomsBody([roomB]);

    await render(<template><RoomsPage @rooms={{rooms}} /></template>);

    assert.dom('[data-test-rooms-beds-head]').hasText('Beds');
    assert
      .dom('[data-test-room-row="Room B"] [data-test-room-row-beds]')
      .hasText('2');
  });
});
