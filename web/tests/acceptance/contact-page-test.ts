import { module, test } from 'qunit';
import {
  click,
  currentURL,
  fillIn,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { http } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupClock } from 'colivo-web/tests/helpers/clock';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  contactsApi,
  rahima,
  salma,
  speedNet,
} from 'colivo-web/tests/helpers/contacts';
import {
  contactFilesApi,
  pdfFile,
  pngFile,
  uploadLog,
  uploadsApi,
  viewUrl,
} from 'colivo-web/tests/helpers/files';

const rahimasPage = `/contacts/${rahima.id}`;

/** A contact's own page, opened from the list (group 21). */
module('Acceptance | a contact', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);
  const clock = setupClock(hooks);

  test('acceptance: owner opens a contact from the list and edits them in place', async function (assert) {
    // GIVEN the owner opened Contacts two minutes ago, with Rahima, the cook
    // WHEN  they click her row, press Edit, change her note, save and go back
    // THEN  her page opens with her phone; only the note is sent; her details
    //       and the list show it, with no other request
    const log = requestLog();
    const sent: unknown[] = [];
    worker.use(
      log.handler,
      loggedInAs('owner'),
      http.patch('*/api/v1/contacts/:id', async ({ request }) => {
        sent.push(await request.clone().json());
        return undefined;
      }),
      ...contactsApi([rahima, speedNet]),
    );
    await visit('/contacts');
    log.clear();
    clock.forward(2);

    await click('[data-test-contact-row="Rahima Begum"]');
    assert.strictEqual(currentURL(), rahimasPage);
    assert.dom('main h1').hasText('Rahima Begum');
    assert.dom('[data-test-method="phone"]').includesText('01911-223344');
    assert.dom('[data-test-nav-contacts]').hasClass('active');

    await click('[data-test-edit-this-contact]');
    assert.dom('[data-test-contact-name]').hasValue('Rahima Begum');
    assert.dom('[data-test-method-value="phone-0"]').hasValue('01911-223344');
    await fillIn('[data-test-contact-note]', 'Comes at 10 am');
    await click('[data-test-contact-submit]');

    assert.deepEqual(sent, [{ note: 'Comes at 10 am' }]);
    assert.dom('[data-test-contact-form]').doesNotExist();
    assert.dom('[data-test-fact="Note"]').hasText('Comes at 10 am');
    await click('[data-test-back-to-contacts]');

    assert.strictEqual(currentURL(), '/contacts');
    assert
      .dom('[data-test-contact-row="Rahima Begum"]')
      .includesText('Comes at 10 am');
    assert.deepEqual(await log.sent(), [`PATCH contacts/${rahima.id}`]);
  });

  test('a contact opens from their own address, also one who left; another shows Contacts', async function (assert) {
    // GIVEN Rahima, the cook, and Salma, who left
    // WHEN  the owner opens each one's address, and one nobody has
    // THEN  each shows their page; the last goes to Contacts
    worker.use(loggedInAs('owner'), ...contactsApi([rahima, salma]));

    await visit(rahimasPage);
    assert.dom('main h1').hasText('Rahima Begum');
    await visit(`/contacts/${salma.id}`);
    assert.dom('main h1').hasText('Salma Khatun');
    await visit('/contacts/nobody');

    assert.strictEqual(currentURL(), '/contacts');
  });

  test('Mark as left and Working again work on the page, one request each', async function (assert) {
    // GIVEN the owner on Rahima's page
    // WHEN  they mark her as left on 20 Nov 2026, and then as working again
    // THEN  the page follows each: her dates with Working again and no Edit,
    //       and then Edit again
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'), ...contactsApi([rahima]));
    await visit(rahimasPage);
    log.clear();

    await click('[data-test-end-contact="Rahima Begum"]');
    await fillIn('[data-test-end-contact-on]', '2026-11-20');
    await click('[data-test-end-contact-confirm]');
    assert.dom('[data-test-fact="Worked here"]').hasText('1 Oct – 20 Nov 2026');
    assert.dom('[data-test-edit-this-contact]').doesNotExist();
    await click('[data-test-reactivate-contact="Rahima Begum"]');
    await click('[data-test-reactivate-contact-confirm]');

    assert.dom('[data-test-fact="Since"]').hasText('1 Oct 2026');
    assert.dom('[data-test-edit-this-contact]').exists();
    assert.deepEqual(await log.sent(), [
      `POST contacts/${rahima.id}/end`,
      `POST contacts/${rahima.id}/reactivate`,
    ]);
  });

  test('the photo is added, changed and removed on the page', async function (assert) {
    // GIVEN Rahima with no photo
    // WHEN  the owner adds one on the circle, changes it in its popup, and
    //       removes it after a confirm
    // THEN  each shows at once, in one save
    const log = requestLog();
    const files = uploadLog();
    const cook = structuredClone(rahima);
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...uploadsApi(files),
      ...contactFilesApi([cook], files),
      ...contactsApi([cook]),
    );
    await visit(rahimasPage);
    log.clear();
    const pick = { files: [pngFile('rahima.png')] };
    const photo = '[data-test-view-person-photo] img';

    await triggerEvent('[data-test-person-photo] input', 'change', pick);
    assert.dom(photo).hasAttribute('src', viewUrl(files.uploaded[0]!));
    await click('[data-test-view-person-photo]');
    await triggerEvent('[data-test-person-photo] input', 'change', pick);
    assert.dom(photo).hasAttribute('src', viewUrl(files.uploaded[1]!));
    await click('[data-test-remove-person-photo]');
    await click('[data-test-confirm]');

    assert.dom(photo).doesNotExist();
    const saves = (await log.sent()).filter((each) => each.startsWith('PUT'));
    assert.deepEqual(saves, Array(3).fill(`PUT contacts/${rahima.id}/photo`));
  });

  test('documents are added together and removed on the page', async function (assert) {
    // GIVEN Rahima with no documents
    // WHEN  the owner picks nid.pdf and note.pdf together, then removes
    //       nid.pdf after a confirm
    // THEN  both are one save and listed; then only note.pdf is
    const log = requestLog();
    const files = uploadLog();
    const cook = structuredClone(rahima);
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...uploadsApi(files),
      ...contactFilesApi([cook], files),
      ...contactsApi([cook]),
    );
    await visit(rahimasPage);
    log.clear();

    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [pdfFile('nid.pdf'), pdfFile('note.pdf')],
    });
    assert.dom('[data-test-document]').exists({ count: 2 });
    await click('[data-test-remove-document="nid.pdf"]');
    await click('[data-test-confirm]');

    assert.dom('[data-test-document]').exists({ count: 1 });
    assert.dom('[data-test-document="note.pdf"]').exists();
    // Both upload at once, so either can be stored first.
    const nid = files.started.find(({ filename }) => filename === 'nid.pdf')!;
    assert.deepEqual(
      (await log.sent()).filter((each) => !each.includes('attachments')),
      [
        `POST contacts/${rahima.id}/documents`,
        `DELETE contacts/${rahima.id}/documents/${nid.id}`,
      ],
    );
  });

  test('Edit in the table opens the form on their page; Cancel sends nothing', async function (assert) {
    // GIVEN Rahima, the cook
    // WHEN  the owner presses Edit in the table, types a name, then Cancel
    // THEN  her page opened with the form, with no photo or documents in it;
    //       after Cancel her details are as they were, and nothing was sent
    const log = requestLog();
    worker.use(log.handler, loggedInAs('owner'), ...contactsApi([rahima]));
    await visit('/contacts');
    log.clear();

    await click('[data-test-edit-contact="Rahima Begum"]');
    assert.strictEqual(currentURL(), rahimasPage);
    assert.dom('[data-test-contact-name]').hasValue('Rahima Begum');
    assert.dom('[data-test-contact-form] input[type="file"]').doesNotExist();
    await fillIn('[data-test-contact-name]', 'Somebody');
    await click('[data-test-form-cancel]');

    assert.dom('[data-test-contact-form]').doesNotExist();
    assert.dom('main h1').hasText('Rahima Begum');
    assert.deepEqual(await log.sent(), []);
  });
});
