import { module, test } from 'qunit';
import {
  click,
  fillIn,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupClock } from 'colivo-web/tests/helpers/clock';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { contactsApi, rahima } from 'colivo-web/tests/helpers/contacts';
import {
  pdfFile,
  pngFile,
  uploadLog,
  uploadsApi,
} from 'colivo-web/tests/helpers/files';

/**
 * A save makes one request and reads nothing after it, however long ago the
 * list was read (B91). Each list here was read two minutes before the save.
 */
module('Acceptance | one request per save', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);
  const clock = setupClock(hooks);

  test.todo(
    'acceptance: owner adds a contact with a photo and a document two minutes after opening Contacts, in one save and no read',
    async function (assert) {
      // GIVEN the owner opened Contacts (Rahima) two minutes ago
      // WHEN  they add SpeedNet with a photo and "contract.pdf"
      // THEN  each file is started, then one save adds SpeedNet; nothing is
      //       read, and the list shows SpeedNet with its document
      const uploads = uploadLog();
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('owner'),
        ...uploadsApi(uploads),
        ...contactsApi([rahima], uploads),
      );
      await visit('/contacts');
      log.clear();
      clock.forward(2);

      await click('[data-test-add-contact]');
      await fillIn('[data-test-contact-name]', 'SpeedNet');
      await select('[data-test-contact-kind]', 'internet');
      await fillIn('[data-test-contact-started-on]', '2025-01-01');
      await triggerEvent('[data-test-contact-photo] input', 'change', {
        files: [pngFile('speednet.png')],
      });
      await triggerEvent('[data-test-add-document] input', 'change', {
        files: [pdfFile('contract.pdf')],
      });
      await click('[data-test-contact-submit]');

      assert
        .dom(
          '[data-test-contact-row="SpeedNet"] [data-test-view-document="contract.pdf"]',
        )
        .exists();
      assert.deepEqual(await log.sent(), [
        'POST attachments',
        'POST attachments',
        'POST contacts',
      ]);
    },
  );
});
