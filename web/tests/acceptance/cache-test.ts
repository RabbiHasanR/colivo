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
import { setupClock } from 'colivo-web/tests/helpers/clock';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  GREEN_HOUSE_ID,
  homesApi,
  idDocumentApi,
  loggedInAs,
  me,
  newHomeSetup,
  ourFlat,
} from 'colivo-web/tests/helpers/accounts';
import { TAB_HOME_KEY } from 'colivo-web/services/current-home';
import {
  billCategoriesApi as billsWith,
  household,
} from 'colivo-web/tests/helpers/bill-categories';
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
  pdfFile,
  pngFile,
  uploadLog,
  uploadsApi,
  viewUrl,
} from 'colivo-web/tests/helpers/files';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import {
  person,
  roomA,
  roomB,
  roomsApi,
  roomsBody,
} from 'colivo-web/tests/helpers/rooms';

module('Acceptance | WarpDrive cache', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);
  const clock = setupClock(hooks);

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
        address: null,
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
    // THEN  each kind of data was read once (Home's open change and away
    //       requests, waiting entries and my rejected or deleted entries are
    //       always read fresh, B88, B16, Phase 4 B3 and B44, as is Home's
    //       summary, B58; the owner's Home reads no funds, B64)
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

    const data = reads.filter((read) => !['me', 'home/setup'].includes(read));
    assert.deepEqual(data.sort(), [
      'away-days/requests',
      'bill-categories',
      'contacts?status=current',
      'entries/updates',
      'entries/waiting',
      'home',
      'home/summary',
      'meal-change-requests',
      'meals/today',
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

  test('rooms read 5 minutes ago wait for a new read', async function (assert) {
    // GIVEN the owner read Rooms 5 minutes ago (Room B), when its photo links
    //       ended; Room A was added since
    // WHEN  they open Rooms again
    // THEN  nothing old shows while the new read runs; then both rooms show
    const rooms = agedRooms(5);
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

  for (const [minutes, reads, link] of [
    [5, 1, 'photo-2'],
    [2, 0, 'photo-1'],
  ] as const) {
    test(`Edit on a page left open ${minutes} minutes shows the photo from a link that still works`, async function (assert) {
      // GIVEN the owner left Rooms, then Contacts, open for 5 minutes (the
      //       photo links have ended) or 2 (they still work); Room B and
      //       Rahima have photos, with a new link in each answer
      // WHEN  they press Edit
      // THEN  after 5 minutes the list is read once first, and the photo
      //       shows from its new link; after 2 nothing is read
      const log = requestLog();
      let answers = 0;
      const photo_url = () => {
        answers += 1;
        return viewUrl(`photo-${answers}`);
      };
      worker.use(
        log.handler,
        loggedInAs('owner'),
        http.get('*/api/v1/rooms', () =>
          HttpResponse.json({
            success: true,
            message: 'Rooms',
            data: roomsBody([
              { ...roomB, photos: [{ id: 'bed', url: photo_url() }] },
            ]),
          }),
        ),
        http.get('*/api/v1/contacts', () =>
          HttpResponse.json({
            success: true,
            message: 'Contacts',
            data: [{ ...rahima, photo_url: photo_url() }],
          }),
        ),
      );

      for (const [page, edit, photo] of [
        [
          '/settings/rooms',
          '[data-test-edit-room="Room B"]',
          '[data-test-photo]',
        ],
        [
          '/contacts',
          '[data-test-contact-row="Rahima Begum"]',
          '[data-test-view-person-photo] img',
        ],
      ] as const) {
        answers = 0;
        await visit(page);
        log.clear();
        clock.forward(minutes);

        await click(edit);

        assert.dom(photo).hasAttribute('src', viewUrl(link), page);
        assert.strictEqual((await log.sent()).length, reads, page);
      }
    });
  }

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
    // GIVEN the owner opened Members two minutes ago, with Maruf
    // WHEN  they rename Maruf to Maruf Hossain
    // THEN  the list shows Maruf Hossain, and only his stays (for his page)
    //       and the change are sent
    const log = requestLog();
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
    log.clear();
    clock.forward(2);
    await click('[data-test-edit-member="Maruf"]');
    await fillIn('[data-test-edit-member-name]', 'Maruf Hossain');
    await click('[data-test-edit-member-submit]');
    assert.dom('main h1').hasText('Maruf Hossain');
    await click('[data-test-back-to-members]');

    assert.dom('[data-test-member-row="Maruf Hossain"]').exists();
    assert.deepEqual(await log.sent(), [
      `GET members/${member().id}/stays`,
      `GET away-days?membership_id=${member().id}`,
      `PATCH members/${member().id}`,
    ]);
  });

  test('adding and removing a bill change the list with no bills request', async function (assert) {
    // GIVEN the owner opened Bills two minutes ago: Household, Landlord rent
    // WHEN  they add Cook, then remove it
    // THEN  Cook shows in its A to Z place, then goes; the form reads the
    //       contacts once (B137), and then only the two changes are sent: Cook
    //       is paid to nobody, so the contacts are still right
    const log = requestLog();
    worker.use(
      loggedInAs('owner'),
      log.handler,
      ...billsWith(),
      ...contactsApi(),
    );

    await visit('/settings/bills');
    log.clear();
    clock.forward(2);
    await click('[data-test-add-bill]');
    await fillIn('[data-test-bill-name]', 'Cook');
    await select('[data-test-bill-class]', 'postpaid');
    await click('[data-test-bill-submit]');
    assert
      .dom('[data-test-bill-row]')
      .hasAttribute('data-test-bill-row', 'Cook', 'first, A to Z');
    await click('[data-test-edit-bill="Cook"]');
    await click('[data-test-remove-bill]');
    await click('[data-test-remove-bill-confirm]');

    assert.dom('[data-test-bill-row="Cook"]').doesNotExist();
    assert.dom(`[data-test-bill-row="${household.name}"]`).exists();
    const sent = await log.sent();
    assert.deepEqual(
      sent.map((each) => each.split('/')[0]),
      [
        'GET contacts?status=current',
        'POST bill-categories',
        'DELETE bill-categories',
      ],
    );
  });

  test('marking a contact as left moves them to the loaded Past tab with no list request', async function (assert) {
    // GIVEN the owner opened Contacts and its Past tab two minutes ago:
    //       Rahima and SpeedNet now, Salma left
    // WHEN  they mark Rahima as left on 20 Nov 2026
    // THEN  Rahima is under Past, not Current, and only that is sent
    const log = requestLog();
    worker.use(
      loggedInAs('owner'),
      log.handler,
      ...contactsApi([rahima, speedNet, salma]),
    );

    await visit('/contacts');
    await click('[data-test-contacts-tab="past"]');
    await click('[data-test-contacts-tab="current"]');
    log.clear();
    clock.forward(2);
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
    assert.deepEqual(await log.sent(), [`POST contacts/${rahima.id}/end`]);
  });

  test('Members reads the rooms only for Change room and Add a member', async function (assert) {
    // GIVEN Room A (1 bed) and Maruf in no room; the rooms weren't read yet
    // WHEN  the owner opens Members and Maruf's page; presses Change room,
    //       closes it, and opens Add a member; then moves Maruf into Room A,
    //       and opens Add a member again
    // THEN  no rooms are read at first; Change room reads them once and the
    //       form uses that; after the move they are read once more, and Room A
    //       is full
    const log = requestLog();
    const maruf = member();
    let rooms = roomsBody([roomA]);
    worker.use(
      loggedInAs('owner'),
      log.handler,
      http.get('*/api/v1/rooms', () =>
        HttpResponse.json({ success: true, message: 'Rooms', data: rooms }),
      ),
      ...membersApi([owner, maruf]),
      http.put('*/api/v1/members/:id/room', () => {
        rooms = roomsBody([{ ...roomA, people: [person()] }]);
        const { id, name } = roomA;
        const room = { id, name, since: '2026-11-01', leaves_on: null };
        return HttpResponse.json({
          success: true,
          message: 'Room changed',
          data: { ...maruf, room },
        });
      }),
    );

    await visit('/members');
    await click('[data-test-member-row="Maruf"]');
    assert.notOk((await log.sent()).includes('GET rooms'));

    log.clear();
    await click('[data-test-change-room]');
    await click('[data-test-form-cancel]');
    await click('[data-test-back-to-members]');
    await click('[data-test-add-member]');
    assert.dom('[data-test-add-member-room]').exists();
    assert.deepEqual(await log.sent(), ['GET rooms']);

    log.clear();
    await click('[data-test-member-row="Maruf"]');
    await click('[data-test-change-room]');
    await select('[data-test-member-room]', roomA.id);
    await click('[data-test-move-member]');
    await click('[data-test-back-to-members]');
    await click('[data-test-add-member]');
    assert
      .dom(`[data-test-add-member-room] option[value="${roomA.id}"]`)
      .hasText('Room A (full)');
    assert.deepEqual(await log.sent(), [
      `PUT members/${maruf.id}/room`,
      'GET rooms',
    ]);
  });

  test('Change room reads nothing when Rooms was just opened', async function (assert) {
    // GIVEN the owner has just opened Rooms, then Maruf's page
    // WHEN  they press Change room
    // THEN  the popup opens with no request
    const log = requestLog();
    worker.use(
      loggedInAs('owner'),
      log.handler,
      ...roomsApi([roomA]),
      ...membersApi([owner, member()]),
    );
    await visit('/settings/rooms');
    await visit(`/members/${member().id}`);
    log.clear();

    await click('[data-test-change-room]');

    assert.dom('[data-test-member-room]').exists();
    assert.deepEqual(await log.sent(), []);
  });

  test("the landlord's photo and a document show on Home & landlord with no home request", async function (assert) {
    // GIVEN the owner opened Home & landlord two minutes ago; the landlord
    //       Nurul has no photo or documents
    // WHEN  they add his photo, then "Lease agreement.pdf"
    // THEN  both show, and only the uploads and the two saves are sent
    const log = requestLog();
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
    log.clear();
    clock.forward(2);
    await triggerEvent('[data-test-landlord-photo] input', 'change', {
      files: [pngFile('nurul.png')],
    });
    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [pdfFile('Lease agreement.pdf')],
    });

    assert.dom('[data-test-landlord-photo] img').exists();
    assert.dom('[data-test-document="Lease agreement.pdf"]').exists();
    assert.deepEqual(await log.sent(), [
      'POST attachments',
      `PUT contacts/${nurul.id}/photo`,
      'POST attachments',
      `POST contacts/${nurul.id}/documents`,
    ]);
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
        address: null,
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

  test('an ID is read once for each View, and never before', async function (assert) {
    // GIVEN Rabbi and Maruf each have a NID
    // WHEN  Rabbi opens My profile and views his ID twice, then Maruf's
    //       page and views Maruf's
    // THEN  neither page reads the ID before View; each View reads it once
    //       (its links end)
    const log = readLog();
    const maruf = member({ id_document_type: 'nid' });
    worker.use(
      log.handler,
      loggedInAs('owner', { id_document_type: 'nid' }),
      ...idDocumentApi(),
      ...membersApi([owner, maruf]),
    );

    await visit('/profile');
    assert.strictEqual(log.reads('me/id-document'), 0, 'not before View');
    await click('[data-test-id-document-view]');
    assert.dom('[data-test-id-image]').exists({ count: 2 });
    await click('[data-test-id-document-close]');
    await click('[data-test-id-document-view]');
    assert.strictEqual(log.reads('me/id-document'), 2, 'once for each View');

    await visit('/members');
    await click('[data-test-member-row="Maruf"]');
    const his = `members/${maruf.id}/id-document`;
    assert.strictEqual(log.reads(his), 0, 'not before View');
    await click('[data-test-id-document-view]');
    assert.strictEqual(log.reads(his), 1, 'once for View');
  });

  test('My profile reads /me by its age: not when fresh, in the background after a minute, first after four', async function (assert) {
    // GIVEN Rabbi is logged in; each time /me is read, his phone is a new one;
    //       his default meals were read (My profile reads them once)
    // WHEN  he opens My profile right away, again 2 minutes later, and again
    //       5 minutes after that
    // THEN  the first makes no request; the second shows what it had while
    //       /me (and the defaults) are read, then the new phone; the third
    //       waits for its read
    const phone = '[data-test-fact="Phone"]';
    const log = requestLog();
    let reads = 0;
    let held: Promise<void> | null = null;
    worker.use(
      log.handler,
      http.get('*/api/v1/me', async () => {
        reads += 1;
        const person = { phone: `+880171234567${reads}`, email: null };
        await held;
        return HttpResponse.json({
          success: true,
          message: 'Logged in',
          data: { ...me('owner'), person },
        });
      }),
    );
    await visit('/profile');
    await visit('/');
    log.clear();

    await visit('/profile');
    assert.dom(phone).hasText('+8801712345671');
    assert.deepEqual(await log.sent(), [], 'fresh: no request');

    await visit('/');
    log.clear();
    clock.forward(2);
    let release = () => {};
    held = new Promise((resolve) => (release = resolve));
    void visit('/profile');
    await waitFor(phone);
    assert.dom(phone).hasText('+8801712345671', 'shown while it is read');
    // The defaults are past their minute too: read in the background.
    assert.deepEqual([...(await log.sent())], ['GET me', 'GET meal-defaults']);
    release();
    await settled();
    assert.dom(phone).hasText('+8801712345672', 'then what it answered');

    held = null;
    await visit('/');
    clock.forward(5);
    await visit('/profile');
    assert.dom(phone).hasText('+8801712345673', 'waited for the read');
  });
});
