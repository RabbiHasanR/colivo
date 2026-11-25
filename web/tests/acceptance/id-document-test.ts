import { module, test } from 'qunit';
import {
  click,
  fillIn,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { membersApi } from 'colivo-web/tests/helpers/members';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';

module('Acceptance | ID document', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    "acceptance: manager adds a member's ID document and the list shows it",
    async function (assert) {
      // GIVEN a manager of "Our Flat"
      // WHEN  they add Maruf with his NID, number 1234567890, front and back
      // THEN  the members list shows Maruf with "NID ✓"
      worker.use(loggedInAs('manager'), ...membersApi(), ...uploadsApi());

      await visit('/members');
      await fillIn('[data-test-add-member-name]', 'Maruf');
      await fillIn('[data-test-add-member-contact]', '01812 345678');
      await fillIn('[data-test-add-member-joined-on]', '2026-11-21');
      await select('[data-test-id-type]', 'nid');
      await fillIn('[data-test-id-number]', '1234567890');
      await triggerEvent('[data-test-id-front] input', 'change', {
        files: [pngFile('front.png')],
      });
      await triggerEvent('[data-test-id-back] input', 'change', {
        files: [pngFile('back.png')],
      });
      await click('[data-test-add-member-submit]');

      assert
        .dom('[data-test-member-row="Maruf"] [data-test-member-id]')
        .hasText('NID ✓');
    },
  );
});
