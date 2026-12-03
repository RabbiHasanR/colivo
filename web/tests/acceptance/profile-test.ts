import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  loggedInAs,
  me,
  meBody,
  myContactApi,
  newHomeSetup,
} from 'colivo-web/tests/helpers/accounts';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { person, roomA, roomsBody } from 'colivo-web/tests/helpers/rooms';

module('Acceptance | profile', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('person changes their own phone on My profile', async function (assert) {
    // GIVEN Rabbi Hasan is logged in with +8801712345678
    // WHEN  he opens My profile from his name, changes his phone and
    //       confirms it with the code
    // THEN  My profile shows the new phone
    worker.use(loggedInAs('owner'), ...myContactApi());

    await visit('/');
    await click('[data-test-nav-profile]');
    await fillIn('[data-test-contact-input="phone"]', '+8801912345678');
    await click('[data-test-contact-send-code="phone"]');
    await fillIn(
      '[data-test-contact-row="phone"] [data-test-code-field]',
      '123456',
    );
    await click('[data-test-contact-save="phone"]');

    assert.dom('[data-test-contact-input="phone"]').hasValue('+8801912345678');
  });

  test('My profile shows a phone you changed on Members', async function (assert) {
    // GIVEN Rabbi, the owner, changes his own phone on his row on Members
    //       (bug found in the manual check: My profile kept the old one)
    // WHEN  he then opens My profile
    // THEN  it shows the new phone, as the API now has it
    const server = { phone: '+8801712345678' };
    worker.use(
      http.get('*/api/v1/me', () =>
        HttpResponse.json({
          success: true,
          message: 'Logged in',
          data: {
            ...me('owner'),
            person: { phone: server.phone, email: null },
          },
        }),
      ),
      http.put('*/api/v1/members/:id/contact', () => {
        server.phone = '+8801912345678';
        return HttpResponse.json({
          success: true,
          message: 'Log-in changed',
          data: { ...owner, phone: server.phone },
        });
      }),
      ...membersApi([owner]),
    );

    await visit('/members');
    await click('[data-test-edit-member="Rabbi Hasan"]');
    await fillIn('[data-test-contact-input="phone"]', '+8801912345678');
    await click('[data-test-contact-send-code="phone"]');
    await fillIn(
      '[data-test-contact-row="phone"] [data-test-code-field]',
      '123456',
    );
    await click('[data-test-contact-save="phone"]');
    await click('[data-test-nav-profile]');

    assert.dom('[data-test-contact-input="phone"]').hasValue('+8801912345678');
  });

  test('what you change on your own row on Members shows in the app at once', async function (assert) {
    // GIVEN Rabbi, the owner, on Members
    // WHEN  he changes his own name on his row, then opens My profile
    // THEN  the sidebar and My profile show the new name, and only that save
    //       was sent
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      http.patch('*/api/v1/members/:id', () =>
        HttpResponse.json({
          success: true,
          message: 'Member changed',
          data: { ...owner, name: 'Rabbi H.' },
        }),
      ),
      ...membersApi([owner]),
    );
    await visit('/members');
    log.clear();

    await click('[data-test-edit-member="Rabbi Hasan"]');
    await fillIn('[data-test-edit-member-name]', 'Rabbi H.');
    await click('[data-test-edit-member-submit]');
    assert.dom('[data-test-nav-profile]').includesText('Rabbi H.');
    await click('[data-test-nav-profile]');

    assert.dom('[data-test-profile-name]').hasText('Rabbi H.');
    assert.deepEqual(await log.sent(), [`PATCH members/${owner.id}`]);
  });

  test('what you change on My profile shows on Members and Rooms', async function (assert) {
    // GIVEN Rabbi opened Members and Rooms a moment ago; he lives in Room A
    // WHEN  he changes his name on My profile, then opens both again
    // THEN  Members shows the new name with no request, and Rooms, which
    //       lists people by name, is read once and shows it
    const log = requestLog();
    const people = (name: string) => [
      person({ membership_id: owner.id, name }),
    ];
    let name = 'Rabbi Hasan';
    worker.use(
      log.handler,
      loggedInAs('owner'),
      http.patch('*/api/v1/me', () => {
        name = 'Rabbi H.';
        return HttpResponse.json(meBody('owner', { name }));
      }),
      http.get('*/api/v1/rooms', () =>
        HttpResponse.json({
          success: true,
          message: 'Rooms',
          data: roomsBody([{ ...roomA, people: people(name) }]),
        }),
      ),
      ...membersApi([owner]),
    );
    await visit('/members');
    await visit('/settings/rooms');
    await visit('/profile');
    log.clear();

    await fillIn('[data-test-profile-name-input]', 'Rabbi H.');
    await click('[data-test-profile-name-save]');
    await visit('/settings/rooms');
    assert.dom('[data-test-room-people]').hasText('1 · Rabbi H.');
    await visit('/members');

    assert.dom('[data-test-member-row="Rabbi H."]').exists();
    assert.deepEqual(await log.sent(), ['PATCH me', 'GET rooms']);
  });

  test('a member renamed on Members shows on Rooms', async function (assert) {
    // GIVEN the owner opened Rooms a moment ago: Maruf is in Room A
    // WHEN  they rename him to Maruf Hossain on Members, then open Rooms
    // THEN  Room A lists Maruf Hossain
    const maruf = member();
    let name = 'Maruf';
    worker.use(
      loggedInAs('owner'),
      http.patch('*/api/v1/members/:id', () => {
        name = 'Maruf Hossain';
        return HttpResponse.json({
          success: true,
          message: 'Member changed',
          data: { ...maruf, name },
        });
      }),
      http.get('*/api/v1/rooms', () =>
        HttpResponse.json({
          success: true,
          message: 'Rooms',
          data: roomsBody([
            { ...roomA, people: [person({ membership_id: maruf.id, name })] },
          ]),
        }),
      ),
      ...membersApi([owner, maruf]),
    );
    await visit('/settings/rooms');
    await visit('/members');

    await click('[data-test-edit-member="Maruf"]');
    await fillIn('[data-test-edit-member-name]', 'Maruf Hossain');
    await click('[data-test-edit-member-submit]');
    await visit('/settings/rooms');

    assert.dom('[data-test-room-people]').hasText('1 · Maruf Hossain');
  });
});
