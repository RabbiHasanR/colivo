import { module, test } from 'qunit';
import { click, triggerEvent, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { homeDetails, nurul } from 'colivo-web/tests/helpers/contacts';
import {
  contactFilesApi,
  homeApi,
  pdfFile,
  uploadLog,
  uploadsApi,
} from 'colivo-web/tests/helpers/files';

module('Acceptance | contact documents', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: owner adds the lease to the landlord', async function (assert) {
    // GIVEN the owner of "Our Flat", whose landlord is Nurul Hossain
    // WHEN  they edit the landlord on Home & landlord and add "Lease
    //       agreement.pdf" (1.2 MB) under Documents
    // THEN  the landlord's documents show "Lease agreement.pdf · PDF · 1.2 MB"
    const log = uploadLog();
    const landlord = structuredClone(nurul);
    worker.use(
      loggedInAs('owner'),
      ...uploadsApi(log),
      ...homeApi(homeDetails({ landlord })),
      ...contactFilesApi([landlord], log),
    );

    await visit('/settings/home');
    await click('[data-test-edit-landlord]');
    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [pdfFile('Lease agreement.pdf')],
    });

    assert
      .dom('[data-test-document="Lease agreement.pdf"]')
      .hasText('Lease agreement.pdf · PDF · 1.2 MB');
  });
});
