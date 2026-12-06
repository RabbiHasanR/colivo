import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import type { components } from 'colivo-web/data/types/api.generated';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { viewUrl } from 'colivo-web/tests/helpers/files';
import IdDocumentRow from 'colivo-web/components/profile/id-document-row';

type IdDocument = components['schemas']['IdDocumentOut'];

const nid: IdDocument = {
  id: 'doc',
  doc_type: 'nid',
  number: '1234567890',
  front_url: viewUrl('front-image'),
  back_url: viewUrl('back-image'),
  created_at: '2026-11-21T10:00:00Z',
};

module('Integration | Component | profile/id-document-row', function (hooks) {
  setupRenderingTest(hooks);

  test('shows your ID, and View opens its front and back with one read', async function (assert) {
    // GIVEN Maruf's NID, front and back
    // WHEN  My profile shows it, and he presses View
    // THEN  it reads "ID document · NID · uploaded ✓" before anything is
    //       read; View reads the ID once, and shows its front and back
    let reads = 0;
    const load = () => {
      reads += 1;
      return Promise.resolve(nid);
    };
    await render(
      <template><IdDocumentRow @type="nid" @onView={{load}} /></template>,
    );

    assert
      .dom('[data-test-id-document-row]')
      .includesText('ID document · NID · uploaded ✓');
    assert.strictEqual(reads, 0, 'not read before View');
    await click('[data-test-id-document-view]');

    assert
      .dom('[data-test-id-image="front"]')
      .hasAttribute('src', viewUrl('front-image'));
    assert
      .dom('[data-test-id-image="back"]')
      .hasAttribute('src', viewUrl('back-image'));
    assert.strictEqual(reads, 1, 'one read for both images');
  });

  test('says the ID is missing, and who adds it', async function (assert) {
    // GIVEN Maruf has no ID document
    // WHEN  My profile shows it
    // THEN  it says "ID missing" and to ask the owner or a manager, with no View
    const load = () => Promise.resolve(null);
    await render(
      <template><IdDocumentRow @type={{null}} @onView={{load}} /></template>,
    );

    assert
      .dom('[data-test-id-document-row]')
      .includesText('ID missing')
      .includesText('Ask the owner or a manager to add it');
    assert.dom('[data-test-id-document-view]').doesNotExist();
  });
});
