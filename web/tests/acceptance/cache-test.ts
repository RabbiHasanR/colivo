import { module, test } from 'qunit';
import {
  click,
  fillIn,
  select,
  settled,
  triggerEvent,
  visit,
  waitFor,
  waitUntil,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  GREEN_HOUSE_ID,
  homesApi,
  loggedInAs,
  myIdDocumentApi,
  newHomeSetup,
  ourFlat,
} from 'colivo-web/tests/helpers/accounts';
import { TAB_HOME_KEY } from 'colivo-web/services/current-home';
import {
  billsApi as billsWith,
  household,
} from 'colivo-web/tests/helpers/bills';
import {
  contactsApi,
  homeDetails,
  nurul,
  rahima,
  salma,
  speedNet,
} from 'colivo-web/tests/helpers/contacts';
import {
  contactFilesApi,
  homeApi,
  pngFile,
  uploadLog,
  uploadsApi,
} from 'colivo-web/tests/helpers/files';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import {
  roomA,
  roomB,
  roomsApi,
  roomsBody,
} from 'colivo-web/tests/helpers/rooms';

module('Acceptance | WarpDrive cache', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: owner moves between Rooms and Members and adds a room with only the requests needed', async function (assert) {
    // GIVEN Rabbi owns Our Flat (Room B) and Green House, in this tab Our Flat
    // WHEN  he opens Rooms, Members, Rooms again, adds Room A, then switches
    //       to Green House and opens Rooms
    // THEN  Rooms is read once and Members once in Our Flat, adding makes
    //       only its POST, and Green House's rooms are read afresh
    const homes = [
      ourFlat,
      {
        id: GREEN_HOUSE_ID,
        name: 'Green House',
        area: null,
        role: 'owner' as const,
      },
    ];
    const reads: string[] = [];
    const count =
      (name: string) =>
      ({ request }: { request: Request }) => {
        reads.push(`${name} ${request.headers.get('X-Colivo-Home')}`);
        return undefined;
      };
    worker.use(
      ...homesApi(homes, { loggedIn: true }),
      http.get('*/api/v1/rooms', count('rooms')),
      http.get('*/api/v1/members', count('members')),
      http.post('*/api/v1/rooms', count('add room')),
      ...roomsApi([roomB]),
      ...membersApi(),
    );
    sessionStorage.setItem(TAB_HOME_KEY, ourFlat.id);

    await visit('/settings/rooms');
    await visit('/members');
    await visit('/settings/rooms');
    await click('[data-test-add-room]');
    await fillIn('[data-test-room-name]', 'Room A');
    await fillIn('[data-test-room-rent]', '6670');
    await fillIn('[data-test-room-beds]', '1');
    await click('[data-test-room-submit]');
    assert.dom('[data-test-room-row="Room A"]').exists();

    await click('[data-test-home-switcher]');
    await click('[data-test-home-switch="Green House"]');
    await visit('/settings/rooms');

    assert.deepEqual(reads, [
      `rooms ${ourFlat.id}`,
      `members ${ourFlat.id}`,
      `add room ${ourFlat.id}`,
      `rooms ${GREEN_HOUSE_ID}`,
    ]);
  });

  test('each screen reads its data once: leaving and opening it again makes no request', async function (assert) {
    // GIVEN the owner of Our Flat, with a room, a contact and the bills
    // WHEN  they open Rooms, Members, Contacts, Bills and Home & landlord,
    //       go Home, then open each again
    // THEN  each kind of data was read once
    const reads: string[] = [];
    worker.use(
      loggedInAs('owner'),
      http.get('*/api/v1/*', ({ request }) => {
        const url = new URL(request.url);
        reads.push(url.pathname.replace('/api/v1/', '') + url.search);
        return undefined;
      }),
      ...roomsApi([roomB]),
      ...membersApi(),
      ...contactsApi([rahima]),
      ...billsWith(),
      ...homeApi(homeDetails()),
    );
    const screens = [
      '/settings/rooms',
      '/members',
      '/contacts',
      '/settings/bills',
      '/settings/home',
    ];

    for (const screen of screens) await visit(screen);
    await visit('/');
    for (const screen of screens) await visit(screen);

    const data = reads.filter(
      (read) => !['me', 'home/setup', 'contacts/summary'].includes(read),
    );
    assert.deepEqual(data.sort(), [
      'bill-categories',
      'contacts?status=current',
      'home',
      'members',
      'rooms',
    ]);
  });

  /**
   * Rooms answered `minutesAgo` minutes ago with Room B, then (held until
   * `release`) with Room A and Room B; counts the reads.
   */
  function agedRooms(minutesAgo: number) {
    let reads = 0;
    let release = () => {};
    const held = new Promise<void>((resolve) => (release = resolve));
    const handler = http.get('*/api/v1/rooms', async () => {
      reads += 1;
      if (reads === 1) {
        return HttpResponse.json(
          { success: true, message: 'Rooms', data: roomsBody([roomB]) },
          {
            headers: {
              Date: new Date(Date.now() - minutesAgo * 60_000).toUTCString(),
            },
          },
        );
      }
      await held;
      return HttpResponse.json({
        success: true,
        message: 'Rooms',
        data: roomsBody([roomA, roomB]),
      });
    });
    return { handler, reads: () => reads, release: () => release() };
  }

  test('rooms read 2 minutes ago show at once and are read again in the background', async function (assert) {
    // GIVEN the owner read Rooms 2 minutes ago (Room B); Room A was added since
    // WHEN  they open Rooms again
    // THEN  Room B shows at once while one new read runs, then Room A and
    //       the new total (৳6,670 + ৳7,775) show
    const rooms = agedRooms(2);
    worker.use(loggedInAs('owner'), rooms.handler);
    await visit('/settings/rooms');
    await visit('/');

    void visit('/settings/rooms');
    await waitFor('[data-test-room-row="Room B"]');
    await waitUntil(() => rooms.reads() === 2);
    assert.dom('[data-test-room-row="Room A"]').doesNotExist();

    rooms.release();
    // A background read isn't one test waiters track: wait for its answer.
    await waitFor('[data-test-room-row="Room A"]', { timeout: 2000 });
    assert.dom('[data-test-rooms-total-rent]').hasText('৳14,445');
  });

  test('rooms read 11 minutes ago wait for a new read', async function (assert) {
    // GIVEN the owner read Rooms 11 minutes ago (Room B); Room A was added since
    // WHEN  they open Rooms again
    // THEN  nothing old shows while the new read runs; then both rooms show
    const rooms = agedRooms(11);
    worker.use(loggedInAs('owner'), rooms.handler);
    await visit('/settings/rooms');
    await visit('/');

    void visit('/settings/rooms');
    await waitUntil(() => rooms.reads() === 2);
    assert.dom('[data-test-room-row="Room B"]').doesNotExist();

    rooms.release();
    await settled();
    assert.dom('[data-test-room-row="Room A"]').exists();
    assert.dom('[data-test-room-row="Room B"]').exists();
  });

  /**
   * Open a page whose own read is refused: the refusal rejects the visit,
   * but what follows it (log-in, the new role) is what a test checks.
   */
  async function visitRefused(url: string): Promise<void> {
    await visit(url).catch(() => undefined);
    await settled();
  }

  /** Every GET to the API, as `path?query`. */
  function readLog() {
    const reads: string[] = [];
    const handler = http.get('*/api/v1/*', ({ request }) => {
      const url = new URL(request.url);
      reads.push(url.pathname.replace('/api/v1/', '') + url.search);
      return undefined;
    });
    return {
      handler,
      reads: (path: string) => reads.filter((read) => read === path).length,
    };
  }

  test("editing a member's name shows it in the list with no members request", async function (assert) {
    // GIVEN the owner and Maruf on Members
    // WHEN  the owner renames Maruf to Maruf Hossain
    // THEN  the list shows Maruf Hossain, and members were read only once
    const log = readLog();
    worker.use(
      loggedInAs('owner'),
      log.handler,
      ...membersApi([owner, member()]),
      http.patch('*/api/v1/members/:id', () =>
        HttpResponse.json({
          success: true,
          message: 'Member changed',
          data: member({ name: 'Maruf Hossain' }),
        }),
      ),
    );

    await visit('/members');
    await click('[data-test-edit-member="Maruf"]');
    await fillIn('[data-test-edit-member-name]', 'Maruf Hossain');
    await click('[data-test-edit-member-submit]');

    assert.dom('[data-test-member-row="Maruf Hossain"]').exists();
    assert.strictEqual(log.reads('members'), 1);
  });

  test('adding and removing a bill change the list with no bills request', async function (assert) {
    // GIVEN the owner on Bills, with Household and Landlord rent
    // WHEN  they add Cook, then remove it
    // THEN  Cook shows, then goes, and bills were read only once
    const log = readLog();
    worker.use(
      loggedInAs('owner'),
      log.handler,
      ...billsWith(),
      ...contactsApi(),
    );

    await visit('/settings/bills');
    await click('[data-test-add-bill]');
    await fillIn('[data-test-bill-name]', 'Cook');
    await select('[data-test-bill-class]', 'postpaid');
    await click('[data-test-bill-submit]');
    assert.dom('[data-test-bill-row="Cook"]').exists();
    await click('[data-test-edit-bill="Cook"]');
    await click('[data-test-remove-bill]');
    await click('[data-test-remove-bill-confirm]');

    assert.dom('[data-test-bill-row="Cook"]').doesNotExist();
    assert.dom(`[data-test-bill-row="${household.name}"]`).exists();
    assert.strictEqual(log.reads('bill-categories'), 1);
  });

  test('marking a contact as left moves them to the loaded Past tab with no list request', async function (assert) {
    // GIVEN the owner on Contacts: Rahima and SpeedNet now, Salma left; Past
    //       was opened once
    // WHEN  they mark Rahima as left on 20 Nov 2026
    // THEN  Rahima is under Past, not Current; each list was read once, and
    //       the sidebar card read again once
    const log = readLog();
    worker.use(
      loggedInAs('owner'),
      log.handler,
      ...contactsApi([rahima, speedNet, salma]),
    );

    await visit('/contacts');
    await click('[data-test-contacts-tab="past"]');
    await click('[data-test-contacts-tab="current"]');
    const summaries = log.reads('contacts/summary');
    await click('[data-test-end-contact="Rahima Begum"]');
    await fillIn('[data-test-end-contact-on]', '2026-11-20');
    await click('[data-test-end-contact-confirm]');
    await click('[data-test-contacts-tab="past"]');

    assert
      .dom('[data-test-contacts-past] [data-test-contact-row="Rahima Begum"]')
      .exists();
    await click('[data-test-contacts-tab="current"]');
    assert
      .dom(
        '[data-test-contacts-current] [data-test-contact-row="Rahima Begum"]',
      )
      .doesNotExist();
    assert.strictEqual(log.reads('contacts?status=current'), 1);
    assert.strictEqual(log.reads('contacts?status=past'), 1);
    assert.strictEqual(log.reads('contacts/summary'), summaries + 1);
  });

  test("after moving a member to another room, the rooms are read once for Members' picker, and Rooms opens from the cache", async function (assert) {
    // GIVEN the owner read Rooms (Room A, Room B), and Maruf is in no room
    // WHEN  they move Maruf into Room A on Members
    // THEN  the rooms are read once more, for the Room picker's "(full)"
    //       on Members; opening Rooms then makes no request
    const log = readLog();
    const maruf = member();
    worker.use(
      loggedInAs('owner'),
      log.handler,
      ...roomsApi([roomA, roomB]),
      ...membersApi([owner, maruf]),
      http.put('*/api/v1/members/:id/room', () =>
        HttpResponse.json({
          success: true,
          message: 'Room changed',
          data: member({
            room: { id: roomA.id, name: roomA.name, since: '2026-12-01' },
          }),
        }),
      ),
    );

    await visit('/settings/rooms');
    await visit('/members');
    await click('[data-test-edit-member="Maruf"]');
    await select('[data-test-member-room]', roomA.id);
    await click('[data-test-move-member]');
    assert.strictEqual(log.reads('rooms'), 2, 'read again for the picker');

    await visit('/settings/rooms');
    assert.strictEqual(log.reads('rooms'), 2, 'Rooms opens from the cache');
  });

  test("changing the landlord's photo shows it on Home & landlord with no home request", async function (assert) {
    // GIVEN the owner on Home & landlord; the landlord Nurul has no photo
    // WHEN  they add his photo
    // THEN  it shows, and the home was read only once
    const log = readLog();
    const files = uploadLog();
    const landlord = structuredClone(nurul);
    worker.use(
      loggedInAs('owner'),
      log.handler,
      ...uploadsApi(files),
      ...homeApi(homeDetails({ landlord })),
      ...contactFilesApi([landlord], files),
    );

    await visit('/settings/home');
    await triggerEvent('[data-test-landlord-photo] input', 'change', {
      files: [pngFile('nurul.png')],
    });

    assert.dom('[data-test-landlord-photo] img').exists();
    assert.strictEqual(log.reads('home'), 1);
  });

  test("after switching home, Contacts shows the second home's contacts, never the first's", async function (assert) {
    // GIVEN Rabbi owns Our Flat (Rahima) and Green House (SpeedNet), and
    //       opened Contacts in Our Flat
    // WHEN  he switches to Green House and opens Contacts
    // THEN  SpeedNet shows, and Rahima doesn't
    const homes = [
      ourFlat,
      {
        id: GREEN_HOUSE_ID,
        name: 'Green House',
        area: null,
        role: 'owner' as const,
      },
    ];
    worker.use(
      ...homesApi(homes, { loggedIn: true }),
      http.get('*/api/v1/contacts', ({ request }) => {
        const inOurFlat = request.headers.get('X-Colivo-Home') === ourFlat.id;
        return HttpResponse.json({
          success: true,
          message: 'Contacts',
          data: [inOurFlat ? rahima : speedNet],
        });
      }),
    );
    sessionStorage.setItem(TAB_HOME_KEY, ourFlat.id);
    await visit('/contacts');
    assert.dom('[data-test-contact-row="Rahima Begum"]').exists();

    await click('[data-test-home-switcher]');
    await click('[data-test-home-switch="Green House"]');
    await visit('/contacts');

    assert.dom('[data-test-contact-row="SpeedNet"]').exists();
    assert.dom('[data-test-contact-row="Rahima Begum"]').doesNotExist();
  });

  test('log out, a 401 and a role change found by a 403 each make Rooms read again', async function (assert) {
    // GIVEN Rabbi owns Our Flat and has read Rooms
    // WHEN  he logs out and in again; then a request finds his session
    //       ended (401); then a refused request (403) finds he is now a
    //       manager
    // THEN  after each, opening Rooms reads the rooms again
    const homes = [{ ...ourFlat }];
    const log = readLog();
    const refused = (status: 401 | 403) => () =>
      HttpResponse.json(
        { success: false, message: 'Refused', errors: ['Refused'] },
        { status },
      );
    worker.use(
      ...homesApi(homes, { loggedIn: true }),
      log.handler,
      ...roomsApi([roomB]),
      ...membersApi(),
      ...billsWith(),
    );
    const cases: Array<[string, () => Promise<void>]> = [
      [
        'log out',
        async () => {
          await click('[data-test-log-out]');
          await fillIn('[data-test-log-in-contact]', '01712 345678');
          await click('[data-test-log-in-send-code]');
          await fillIn(
            '[data-test-log-in-form] [data-test-code-field]',
            '123456',
          );
          await click('[data-test-log-in-submit]');
        },
      ],
      [
        'a 401',
        async () => {
          worker.use(
            http.get('*/api/v1/members', refused(401), { once: true }),
          );
          await visitRefused('/members');
        },
      ],
      [
        'a role change found by a 403',
        async () => {
          homes[0]!.role = 'manager';
          worker.use(
            http.get('*/api/v1/bill-categories', refused(403), { once: true }),
          );
          await visitRefused('/settings/bills');
        },
      ],
    ];

    await visit('/settings/rooms');
    for (const [label, happens] of cases) {
      const before = log.reads('rooms');
      await happens();
      await visit('/settings/rooms');
      assert.strictEqual(log.reads('rooms'), before + 1, label);
    }
  });

  test('file links and /me are read each time: viewing an ID twice, opening Profile twice', async function (assert) {
    // GIVEN Rabbi has an ID document (front and back) on My profile
    // WHEN  he views it twice, then opens Profile again
    // THEN  each view asks for both file links again (they expire), and each
    //       Profile visit reads /me
    const log = readLog();
    const front = '01a1fd00-0000-7000-8000-0000000f0001';
    const back = '01a1fd00-0000-7000-8000-0000000f0002';
    worker.use(
      log.handler,
      loggedInAs('owner'),
      myIdDocumentApi({
        id: '01a1fd00-0000-7000-8000-0000000d0001',
        doc_type: 'nid',
        number: '1234567890',
        front_id: front,
        back_id: back,
        created_at: '2026-11-21T10:00:00Z',
      }),
      ...uploadsApi(),
    );

    await visit('/profile');
    await click('[data-test-id-document-view]');
    await click('[data-test-id-document-close]');
    await click('[data-test-id-document-view]');
    assert.strictEqual(log.reads(`attachments/${front}/link`), 2, 'front');
    assert.strictEqual(log.reads(`attachments/${back}/link`), 2, 'back');

    const meReads = log.reads('me');
    await visit('/');
    await visit('/profile');
    assert.strictEqual(log.reads('me'), meReads + 1, '/me read again');
  });
});
