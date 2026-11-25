import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import type { components } from 'colivo-web/data/types/api.generated';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { STORAGE_URL, uploadsApi } from 'colivo-web/tests/helpers/files';
import IdDocumentRow from 'colivo-web/components/profile/id-document-row';

type IdDocument = components['schemas']['IdDocumentOut'];

const nid: IdDocument = {
  id: 'doc',
  doc_type: 'nid',
  number: '1234567890',
  front_id: 'front-image',
  back_id: 'back-image',
  created_at: '2026-11-21T10:00:00Z',
};

module('Integration | Component | profile/id-document-row', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('shows your ID, and View opens its front and back', async function (assert) {
    // GIVEN Maruf's NID, front and back
    // WHEN  My profile shows it, and he presses View
    // THEN  it reads "ID document · NID · uploaded ✓", and the front and back
    //       open through their links
    worker.use(...uploadsApi());
    await render(<template><IdDocumentRow @document={{nid}} /></template>);

    assert
      .dom('[data-test-id-document-row]')
      .includesText('ID document · NID · uploaded ✓');
    await click('[data-test-id-document-view]');

    assert
      .dom('[data-test-id-image="front"]')
      .hasAttribute('src', `${STORAGE_URL}/view/front-image`);
    assert
      .dom('[data-test-id-image="back"]')
      .hasAttribute('src', `${STORAGE_URL}/view/back-image`);
  });

  test('says the ID is missing, and who adds it', async function (assert) {
    // GIVEN Maruf has no ID document
    // WHEN  My profile shows it
    // THEN  it says "ID missing" and to ask the owner or a manager, with no View
    await render(<template><IdDocumentRow @document={{null}} /></template>);

    assert
      .dom('[data-test-id-document-row]')
      .includesText('ID missing')
      .includesText('Ask the owner or a manager to add it');
    assert.dom('[data-test-id-document-view]').doesNotExist();
  });
});
