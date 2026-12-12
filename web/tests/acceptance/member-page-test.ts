import { module, test } from 'qunit';
import { click, currentURL, fillIn, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupClock } from 'colivo-web/tests/helpers/clock';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { viewUrl } from 'colivo-web/tests/helpers/files';
import {
  member,
  membersApi,
  owner,
  publicMembersApi,
} from 'colivo-web/tests/helpers/members';

const maruf = member({ email: 'maruf@example.com', id_document_type: 'nid' });
const marufPage = `/members/${maruf.id}`;

/** A member's own page, opened from the list (group 17). */
module('Acceptance | a member', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);
  const clock = setupClock(hooks);

  test("acceptance: owner changes a member's name, phone and email in one save", async function (assert) {
    // GIVEN the owner opened Members two minutes ago, with Maruf
    // WHEN  they click his row, press Edit, type a new name, phone and email,
    //       save, and go back
    // THEN  his page opens with his phone, reading only his stays; the three
    //       are one request, with no code; then his details show them as
    //       text, and so does the list
    const log = requestLog();
    const sent: unknown[] = [];
    worker.use(
      log.handler,
      loggedInAs('owner'),
      http.patch('*/api/v1/members/:id', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...membersApi([owner, maruf]),
    );
    await visit('/members');
    log.clear();
    clock.forward(2);

    await click('[data-test-member-row="Maruf"]');
    assert.strictEqual(currentURL(), marufPage);
    assert.dom('main h1').hasText('Maruf');
    assert.dom('[data-test-fact="Phone"]').hasText('+8801812345678');
    assert.dom('[data-test-nav-members]').hasClass('active');

    await click('[data-test-edit-this-member]');
    assert.strictEqual(currentURL(), marufPage, 'in place');
    await fillIn('[data-test-edit-member-name]', 'Maruf Hossain');
    await fillIn('[data-test-edit-member-phone]', '+8801912345678');
    await fillIn('[data-test-edit-member-email]', 'mh@example.com');
    await click('[data-test-edit-member-submit]');

    assert.deepEqual(sent, [
      {
        name: 'Maruf Hossain',
        phone: '+8801912345678',
        email: 'mh@example.com',
      },
    ]);
    assert.dom('[data-test-edit-member-form]').doesNotExist();
    assert.dom('main h1').hasText('Maruf Hossain');
    assert.dom('[data-test-fact="Phone"]').hasText('+8801912345678');
    assert.dom('[data-test-fact="Email"]').hasText('mh@example.com');
    await click('[data-test-back-to-members]');

    assert.strictEqual(currentURL(), '/members');
    assert.dom('[data-test-member-row="Maruf Hossain"]').exists();
    assert.deepEqual(await log.sent(), [
      `GET members/${maruf.id}/stays`,
      `GET away-days?membership_id=${maruf.id}`,
      `PATCH members/${maruf.id}`,
    ]);
  });

  test('a member opens from their own address; someone not listed shows Members', async function (assert) {
    // GIVEN Maruf, and the address of someone who isn't in the home
    // WHEN  the owner opens each address
    // THEN  the first shows Maruf, from one read of the members; the second
    //       goes to Members
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'), ...membersApi([owner, maruf]));

    await visit(marufPage);
    assert.dom('main h1').hasText('Maruf');
    const reads = await log.sent();
    assert.strictEqual(
      reads.filter((each) => each === 'GET members').length,
      1,
    );
    await visit('/members/nobody');

    assert.strictEqual(currentURL(), '/members');
  });

  test("a member opens another's page, with their phone and email and nothing to change", async function (assert) {
    // GIVEN Hijam, a member of "Our Flat"; Rabbi has a phone and no email
    // WHEN  he clicks Rabbi's row, and then opens Maruf's address
    // THEN  each shows their name, phone, email, role and join date
    //       ("Not added yet" for Rabbi's email); no ID, and no form or button
    //       (Phase 3b: the phone and email, changed from "nothing private")
    worker.use(loggedInAs('member'), publicMembersApi([owner, maruf]));
    await visit('/members');

    await click('[data-test-member-row="Rabbi Hasan"]');
    assert.strictEqual(currentURL(), `/members/${owner.id}`);
    assert.dom('[data-test-fact="Phone"]').hasText('+8801712345678');
    assert.dom('[data-test-fact="Email"]').hasText('Not added yet');
    assert.dom('[data-test-fact="Role"]').hasText('Owner');
    assert.dom('[data-test-fact="Joined on"]').hasText('1 Nov 2026');
    await visit(marufPage);

    assert.strictEqual(currentURL(), marufPage);
    assert.dom('main h1').hasText('Maruf');
    assert.dom('[data-test-fact="Phone"]').hasText('+8801812345678');
    assert.dom('[data-test-fact="Email"]').hasText('maruf@example.com');
    assert.dom('[data-test-id-document-row]').doesNotExist();
    assert.dom('main form, main button').doesNotExist();
  });

  test('deactivating a member on their page shows them as past, in one request', async function (assert) {
    // GIVEN the owner on Maruf's page
    // WHEN  they deactivate him
    // THEN  it is one save (then his stays are read again for the Stays
    //       card), and the page says Inactive with Reactivate
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'), ...membersApi([owner, maruf]));
    await visit(marufPage);
    log.clear();

    await click('[data-test-deactivate="Maruf"]');
    await click('[data-test-deactivate-confirm]');

    assert.dom('[data-test-fact="Status"]').hasText('Inactive');
    assert.dom('[data-test-reactivate="Maruf"]').exists();
    assert.dom('[data-test-deactivate="Maruf"]').doesNotExist();
    assert.deepEqual(await log.sent(), [
      `POST members/${maruf.id}/deactivate`,
      `GET members/${maruf.id}/stays`,
    ]);
  });

  for (const [minutes, reads, link] of [
    [5, 1, 'photo-2'],
    [2, 0, 'photo-1'],
  ] as const) {
    test(`after ${minutes} minutes, a member's photo opens from a link that works`, async function (assert) {
      // GIVEN Maruf's page left open for 5 minutes (his photo's link has
      //       ended) or 2 (it works); each answer has a new link
      // WHEN  the owner clicks his photo
      // THEN  after 5 minutes the members are read once and it shows from the
      //       new link; after 2 nothing is read
      const log = requestLog();
      let answers = 0;
      worker.use(
        log.handler,
        loggedInAs('owner'),
        http.get('*/api/v1/members', () => {
          answers += 1;
          const photo_url = viewUrl(`photo-${answers}`);
          return HttpResponse.json({
            success: true,
            message: 'Members',
            data: [owner, { ...maruf, photo_url }],
          });
        }),
        ...membersApi([owner, maruf]),
      );
      await visit(marufPage);
      log.clear();
      clock.forward(minutes);

      await click('[data-test-view-person-photo]');

      assert
        .dom('[data-test-photo-dialog] img')
        .hasAttribute('src', viewUrl(link));
      assert.strictEqual((await log.sent()).length, reads);
    });
  }
});
