import { module, test } from 'qunit';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { homeDetails, nurul } from 'colivo-web/tests/helpers/contacts';
import {
  contactFilesApi,
  homeApi,
  pdfFile,
  pngFile,
  uploadLog,
  uploadsApi,
  viewUrl,
} from 'colivo-web/tests/helpers/files';
import HomePage from 'colivo-web/components/settings/home-page';

module('Integration | Component | settings/home-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("the home card shows the home's details and saves changes", async function (assert) {
    // GIVEN Our Flat (OF-4827), with no address, lease start or rent yet
    // WHEN  the owner types the address, the rent and the lease start, and saves
    // THEN  the name and Home ID showed, and only the changed fields are
    //       sent (not the name); no landlord is sent while its name is empty
    const sent: Array<[string, unknown]> = [];
    worker.use(
      http.patch('*/api/v1/home', async ({ request }) => {
        sent.push(['home', await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Home saved',
          data: homeDetails({ address: 'House 12, Road 5, Mirpur' }),
        });
      }),
      http.put('*/api/v1/home/landlord', async ({ request }) => {
        sent.push(['landlord', await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Landlord saved',
          data: nurul,
        });
      }),
    );
    const details = homeDetails();
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    assert.dom('[data-test-home-name]').hasValue('Our Flat');
    assert.dom('[data-test-home-code]').hasText('OF-4827');
    await fillIn('[data-test-home-address]', 'House 12, Road 5, Mirpur');
    await fillIn('[data-test-home-rent]', '15645');
    await fillIn('[data-test-home-lease]', '2025-01-01');
    await click('[data-test-home-save]');

    assert.deepEqual(sent, [
      [
        'home',
        {
          address: 'House 12, Road 5, Mirpur',
          lease_started_on: '2025-01-01',
          rent: '15645',
        },
      ],
    ]);
  });

  test("the landlord card saves the landlord's name, phones and emails", async function (assert) {
    // GIVEN Our Flat, with no landlord yet
    // WHEN  the owner types Nurul Hossain, his phone labelled "Mobile" and an
    //       email, and saves
    // THEN  only the landlord is sent (the home didn't change), with his
    //       phone (primary) and email
    const sent: Array<[string, unknown]> = [];
    worker.use(
      http.patch('*/api/v1/home', async ({ request }) => {
        sent.push(['home', await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Home saved',
          data: homeDetails(),
        });
      }),
      http.put('*/api/v1/home/landlord', async ({ request }) => {
        sent.push(['landlord', await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Landlord saved',
          data: nurul,
        });
      }),
    );
    const details = homeDetails();
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await fillIn('[data-test-landlord-name]', 'Nurul Hossain');
    await fillIn('[data-test-method-value="phone-0"]', '01711-234567');
    await fillIn('[data-test-method-label="phone-0"]', 'Mobile');
    await click('[data-test-add-email]');
    await fillIn('[data-test-method-value="email-0"]', 'nurul@example.com');
    await click('[data-test-home-save]');

    assert.strictEqual(sent.length, 1, 'no home request');
    assert.deepEqual(sent[0], [
      'landlord',
      {
        name: 'Nurul Hossain',
        methods: [
          {
            kind: 'phone',
            value: '01711-234567',
            label: 'Mobile',
            is_primary: true,
          },
          {
            kind: 'email',
            value: 'nurul@example.com',
            label: null,
            is_primary: true,
          },
        ],
      },
    ]);
  });

  test('Save stays off until a change, and sends only what changed', async function (assert) {
    // GIVEN Our Flat with its landlord, Nurul Hossain
    // WHEN  the owner opens Home & landlord, then changes only the address
    //       and saves
    // THEN  Save was off at first; only `{address}` is sent, and no landlord
    const sent: Array<[string, unknown]> = [];
    worker.use(
      http.patch('*/api/v1/home', async ({ request }) => {
        sent.push(['home', await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Home saved',
          data: homeDetails({ landlord: nurul, address: 'House 12' }),
        });
      }),
      http.put('*/api/v1/home/landlord', async ({ request }) => {
        sent.push(['landlord', await request.json()]);
        return HttpResponse.json({
          success: true,
          message: 'Landlord saved',
          data: nurul,
        });
      }),
    );
    const details = homeDetails({ landlord: nurul });
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    assert.dom('[data-test-home-save]').isDisabled();
    await fillIn('[data-test-home-address]', 'House 12');
    assert.dom('[data-test-home-save]').isEnabled();
    await click('[data-test-home-save]');

    assert.deepEqual(sent, [['home', { address: 'House 12' }]]);
  });

  test('a manager sees Home & landlord read-only, without Save', async function (assert) {
    // GIVEN Our Flat with its landlord, and a manager looking at it
    // WHEN  Home & landlord is rendered without the right to change it
    // THEN  the fields are read-only, and there is no Save or "+ Add phone"
    const details = homeDetails({ landlord: nurul });
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{false}} />
      </template>,
    );

    assert.dom('[data-test-home-name]').hasAttribute('readonly');
    assert
      .dom('[data-test-landlord-name]')
      .hasValue('Nurul Hossain')
      .hasAttribute('readonly');
    assert.dom('[data-test-method-value="phone-0"]').hasValue('01711-234567');
    assert.dom('[data-test-home-save]').doesNotExist();
    assert.dom('[data-test-add-phone]').doesNotExist();
  });

  test("the owner adds the landlord's photo and a document", async function (assert) {
    // GIVEN Our Flat, whose landlord Nurul Hossain has no photo or documents
    // WHEN  the owner adds his photo, then "Lease agreement.pdf" (1.2 MB)
    // THEN  his photo shows, and the document is listed with its type and size
    const log = uploadLog();
    const landlord = structuredClone(nurul);
    const details = homeDetails({ landlord });
    worker.use(
      ...uploadsApi(log),
      ...homeApi(details),
      ...contactFilesApi([landlord], log),
    );
    const shown = structuredClone(details);
    await render(
      <template><HomePage @details={{shown}} @canChange={{true}} /></template>,
    );

    await triggerEvent('[data-test-landlord-photo] input', 'change', {
      files: [pngFile('nurul.png')],
    });
    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [pdfFile('Lease agreement.pdf')],
    });

    assert
      .dom('[data-test-landlord-photo] img')
      .hasAttribute('src', viewUrl(log.uploaded[0]!));
    assert
      .dom('[data-test-document="Lease agreement.pdf"]')
      .hasText('Lease agreement.pdf · PDF · 1.2 MB');
  });

  test("a manager sees the landlord's photo and documents with no buttons", async function (assert) {
    // GIVEN Nurul Hossain, the landlord, with a photo and the lease
    // WHEN  a manager opens Home & landlord
    // THEN  the photo and the lease show, with nothing to add or remove
    const details = homeDetails({
      landlord: {
        ...nurul,
        photo_url: viewUrl('nurul'),
        documents: [
          {
            id: 'lease',
            filename: 'Lease agreement.pdf',
            content_type: 'application/pdf',
            size_bytes: 1258291,
          },
        ],
      },
    });
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{false}} />
      </template>,
    );

    assert
      .dom('[data-test-landlord-photo] img')
      .hasAttribute('src', viewUrl('nurul'));
    assert.dom('[data-test-document="Lease agreement.pdf"]').exists();
    assert.dom('[data-test-landlord-photo] input').doesNotExist();
    assert.dom('[data-test-add-document]').doesNotExist();
    assert.dom('[data-test-remove-document]').doesNotExist();
  });

  test('shows the home photos, and the owner adds one with the "+" tile', async function (assert) {
    // GIVEN Our Flat with one photo; the API takes uploads and home photos
    // WHEN  the owner adds another with the "+" tile
    // THEN  both show as thumbnails, in order; a manager gets no tile
    const log = uploadLog();
    const details = homeDetails({
      photos: [{ id: 'front-door', url: viewUrl('front-door') }],
    });
    worker.use(...uploadsApi(log), ...homeApi(details));
    const shown = structuredClone(details);
    await render(
      <template><HomePage @details={{shown}} @canChange={{true}} /></template>,
    );

    await triggerEvent('[data-test-add-home-photo] input', 'change', {
      files: [pngFile('kitchen.png')],
    });

    const sources = [
      ...document.querySelectorAll('[data-test-home-photo]'),
    ].map((each) => each.getAttribute('src'));
    assert.deepEqual(sources, [
      viewUrl('front-door'),
      viewUrl(log.uploaded[0]!),
    ]);
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{false}} />
      </template>,
    );
    assert.dom('[data-test-add-home-photo]').doesNotExist();
  });

  test('Remove takes a document and a home photo off the page', async function (assert) {
    // GIVEN the landlord's lease, and one photo of the home
    // WHEN  the owner removes the lease, then the photo
    // THEN  neither shows any more
    const log = uploadLog();
    const landlord = {
      ...structuredClone(nurul),
      documents: [
        {
          id: 'lease',
          filename: 'Lease agreement.pdf',
          content_type: 'application/pdf',
          size_bytes: 1258291,
        },
      ],
    };
    const details = homeDetails({
      landlord,
      photos: [{ id: 'front-door', url: viewUrl('front-door') }],
    });
    worker.use(...homeApi(details), ...contactFilesApi([landlord], log));
    const shown = structuredClone(details);
    await render(
      <template><HomePage @details={{shown}} @canChange={{true}} /></template>,
    );

    await click('[data-test-remove-document="Lease agreement.pdf"]');
    await click('[data-test-remove-home-photo]');

    assert.dom('[data-test-document]').doesNotExist();
    assert.dom('[data-test-home-photo]').doesNotExist();
  });

  test('before the landlord is saved, documents wait for them', async function (assert) {
    // GIVEN Our Flat, with no landlord yet
    // WHEN  the owner opens Home & landlord
    // THEN  it says "Save the landlord to add documents", with no document
    //       picker
    const details = homeDetails();
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    assert
      .dom('[data-test-landlord-documents-wait]')
      .hasText('Save the landlord to add documents.');
    assert.dom('[data-test-landlord-documents]').doesNotExist();
  });
});
