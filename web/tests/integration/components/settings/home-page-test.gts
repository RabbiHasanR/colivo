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

  /** `count` photos of the home, as the API sends them. */
  const photos = (count: number) =>
    Array.from({ length: count }, (_, index) => ({
      id: `photo-${index}`,
      url: viewUrl(`photo-${index}`),
    }));

  test("the home's Save sends only what changed, and no landlord", async function (assert) {
    // GIVEN Our Flat (OF-4827), with no address, lease start or rent yet
    // WHEN  the owner edits the home: the address, the rent and the lease
    //       start, and saves
    // THEN  only the changed fields are sent (not the name), and no landlord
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

    await click('[data-test-edit-home]');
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
    // WHEN  the owner adds Nurul Hossain, with a phone labelled "Mobile" and
    //       an email, and saves
    // THEN  only the landlord is sent, with the phone (primary) and the email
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

    await click('[data-test-edit-landlord]');
    await fillIn('[data-test-landlord-name]', 'Nurul Hossain');
    await fillIn('[data-test-method-value="phone-0"]', '01711-234567');
    await fillIn('[data-test-method-label="phone-0"]', 'Mobile');
    await click('[data-test-add-email]');
    await fillIn('[data-test-method-value="email-0"]', 'nurul@example.com');
    await click('[data-test-landlord-save]');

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
    // WHEN  the owner edits the home, changes only the address and saves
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

    await click('[data-test-edit-home]');
    assert.dom('[data-test-home-save]').isDisabled();
    await fillIn('[data-test-home-address]', 'House 12');
    assert.dom('[data-test-home-save]').isEnabled();
    await click('[data-test-home-save]');

    assert.deepEqual(sent, [['home', { address: 'House 12' }]]);
  });

  for (const [who, canChange] of [
    ['the owner', true],
    ['a manager', false],
  ] as const) {
    test(`${who} sees the home and the landlord as text`, async function (assert) {
      // GIVEN Our Flat with its address, rent, lease and landlord, Nurul
      // WHEN  the owner or a manager opens Home & landlord
      // THEN  everything is text, with nothing to type in; only the owner has
      //       Edit and the file pickers
      const details = homeDetails({
        address: 'House 12, Road 5, Mirpur',
        rent: '15645.00',
        lease_started_on: '2025-01-01',
        landlord: nurul,
      });
      await render(
        <template>
          <HomePage @details={{details}} @canChange={{canChange}} />
        </template>,
      );

      for (const [fact, text] of [
        ['Home name', 'Our Flat'],
        ['Home ID', 'OF-4827'],
        ['Address', 'House 12, Road 5, Mirpur'],
        ['Monthly rent', '৳15,645'],
        ['Lease started', '1 Jan 2025'],
        ['Landlord name', 'Nurul Hossain'],
      ]) {
        assert.dom(`[data-test-fact="${fact}"]`).hasText(text!);
      }
      const phones = [
        ...document.querySelectorAll('[data-test-landlord-method="phone"]'),
      ].map((each) => each.textContent?.trim().replace(/\s+/g, ' '));
      assert.deepEqual(phones, [
        'Mobile 01711-234567 Primary',
        'bKash 01811-765432',
      ]);
      assert.dom('input:not([type="file"])').doesNotExist();
      assert.dom('input[type="file"]').exists({ count: canChange ? 3 : 0 });
      assert.dom('[data-test-edit-home]').exists({ count: canChange ? 1 : 0 });
      assert
        .dom('[data-test-edit-landlord]')
        .exists({ count: canChange ? 1 : 0 });
    });
  }

  test('Edit opens one card as a form with its values, and Cancel drops what was typed', async function (assert) {
    // GIVEN Our Flat at House 12 for ৳15,645, with its landlord, Nurul
    // WHEN  the owner edits the home, types another address and cancels, then
    //       edits the landlord
    // THEN  each form has its own values, and while it is open the other card
    //       is text with no Edit; the address is as it was
    const details = homeDetails({
      address: 'House 12',
      rent: '15645.00',
      landlord: nurul,
    });
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-edit-home]');
    assert.dom('[data-test-home-name]').hasValue('Our Flat');
    assert.dom('[data-test-home-rent]').hasValue('15645');
    assert.dom('[data-test-fact="Landlord name"]').hasText('Nurul Hossain');
    assert.dom('[data-test-edit-landlord]').doesNotExist();
    await fillIn('[data-test-home-address]', 'House 99');
    await click('[data-test-form-cancel]');
    assert.dom('[data-test-fact="Address"]').hasText('House 12');

    await click('[data-test-edit-landlord]');
    assert.dom('[data-test-landlord-name]').hasValue('Nurul Hossain');
    assert.dom('[data-test-method-value="phone-0"]').hasValue('01711-234567');
    assert.dom('[data-test-home-form]').doesNotExist();
    assert.dom('[data-test-edit-home]').doesNotExist();
  });

  test('with no landlord yet, it says so and offers Add landlord', async function (assert) {
    // GIVEN Our Flat, with no landlord yet
    // WHEN  the owner opens Home & landlord and presses Add landlord
    // THEN  the card said "Not added yet", and the form opens empty
    const details = homeDetails();
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    assert.dom('[data-test-landlord-card]').includesText('Not added yet');
    assert.dom('[data-test-edit-landlord]').hasText('Add landlord');
    await click('[data-test-edit-landlord]');

    assert.dom('[data-test-landlord-name]').hasValue('');
  });

  test('a home or a landlord with no name is said under the field, and nothing is sent', async function (assert) {
    // GIVEN Our Flat, with no landlord yet
    // WHEN  the owner saves the home with its name cleared, then a landlord
    //       with only a phone
    // THEN  each says the name is required, and nothing is sent
    let sent = 0;
    worker.use(
      http.all('*/api/v1/home*', () => {
        sent += 1;
        return HttpResponse.json({ success: true, message: 'ok', data: {} });
      }),
    );
    const details = homeDetails();
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-edit-home]');
    await fillIn('[data-test-home-name]', ' ');
    await click('[data-test-home-save]');
    assert
      .dom('[data-test-field="name"]')
      .includesText('Home name is required.');

    await click('[data-test-form-cancel]');
    await click('[data-test-edit-landlord]');
    await fillIn('[data-test-method-value="phone-0"]', '01711-234567');
    await click('[data-test-landlord-save]');
    assert
      .dom('[data-test-field="landlord-name"]')
      .includesText('Landlord name is required.');
    assert.strictEqual(sent, 0, 'nothing sent');
  });

  test("a landlord's phone the API refuses is said under the phones", async function (assert) {
    // GIVEN the API answers 422: "01711" isn't a phone number
    // WHEN  the owner adds Nurul Hossain with it
    // THEN  the form stays open, with why under the phones
    const notValid = 'Value error, Enter a phone number.';
    worker.use(
      http.put('*/api/v1/home/landlord', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'Validation Error',
            errors: [`body.methods.0: ${notValid}`],
          },
          { status: 422 },
        ),
      ),
    );
    const details = homeDetails();
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-edit-landlord]');
    await fillIn('[data-test-landlord-name]', 'Nurul Hossain');
    await fillIn('[data-test-method-value="phone-0"]', '01711');
    await click('[data-test-landlord-save]');

    assert.dom('[data-test-methods-error]').includesText('a phone number');
  });

  test("the owner adds the landlord's photo and a document", async function (assert) {
    // GIVEN Our Flat, whose landlord Nurul Hossain has no photo or documents
    // WHEN  the owner adds his photo on the card, then "Lease agreement.pdf"
    //       (1.2 MB)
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
    // WHEN  the owner adds another with the "+" tile on the card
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

  test("the owner sets the landlord's photo with + Photo, and changes it in its popup", async function (assert) {
    // GIVEN Nurul, the landlord, with no photo
    // WHEN  the owner picks one with "+ Photo" on the card, then clicks that
    //       photo and picks another with Change photo
    // THEN  the first shows on the card; the popup showed it full size, and
    //       the second shows in both
    const log = uploadLog();
    const landlord = structuredClone(nurul);
    const details = homeDetails({ landlord });
    worker.use(...uploadsApi(log), ...contactFilesApi([landlord], log));
    const shown = structuredClone(details);
    await render(
      <template><HomePage @details={{shown}} @canChange={{true}} /></template>,
    );
    const onCard = '[data-test-landlord-photo] img';
    const fullSize = '[data-test-photo-dialog] > img';

    assert.dom('[data-test-landlord-photo]').hasText('+ Photo');
    await triggerEvent('[data-test-landlord-photo] input', 'change', {
      files: [pngFile('nurul.png')],
    });
    assert.dom(onCard).hasAttribute('src', viewUrl(log.uploaded[0]!));

    await click('[data-test-landlord-photo]');
    assert.dom(fullSize).hasAttribute('src', viewUrl(log.uploaded[0]!));
    await triggerEvent('[data-test-change-landlord-photo] input', 'change', {
      files: [pngFile('nurul-new.png')],
    });
    assert.dom(fullSize).hasAttribute('src', viewUrl(log.uploaded[1]!));
    assert.dom(onCard).hasAttribute('src', viewUrl(log.uploaded[1]!));
  });

  test("a manager sees the landlord's photo full size, without Change photo", async function (assert) {
    // GIVEN Nurul, the landlord, with a photo
    // WHEN  a manager clicks it
    // THEN  it opens full size with Close only
    const details = homeDetails({
      landlord: { ...nurul, photo_url: viewUrl('nurul') },
    });
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{false}} />
      </template>,
    );

    await click('[data-test-landlord-photo]');

    assert
      .dom('[data-test-photo-dialog] > img')
      .hasAttribute('src', viewUrl('nurul'));
    assert.dom('[data-test-change-landlord-photo]').doesNotExist();
  });

  test('clicking a home photo opens that one full size, until Close', async function (assert) {
    // GIVEN a home with three photos
    // WHEN  the owner clicks the second, then Close
    // THEN  the second shows full size, then the popup is gone
    const details = homeDetails({ photos: photos(3) });
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-view-home-photo="photo-1"]');
    assert
      .dom('[data-test-photo-dialog] > img')
      .hasAttribute('src', viewUrl('photo-1'));
    await click('[data-test-photo-close]');

    assert.dom('[data-test-photo-dialog]').doesNotExist();
    assert.dom('[data-test-home-photo]').exists({ count: 3 });
  });

  test("a landlord's document that can't be used is named, and the others are saved", async function (assert) {
    // GIVEN Nurul, the landlord, with no documents
    // WHEN  the owner picks lease.pdf and notes.txt together on the card
    // THEN  the lease is listed, and the page says why notes.txt isn't
    const log = uploadLog();
    const landlord = structuredClone(nurul);
    worker.use(...uploadsApi(log), ...contactFilesApi([landlord], log));
    const shown = homeDetails({ landlord: structuredClone(nurul) });
    await render(
      <template><HomePage @details={{shown}} @canChange={{true}} /></template>,
    );

    await triggerEvent('[data-test-add-document] input', 'change', {
      files: [
        pdfFile('lease.pdf'),
        new File(['Hi'], 'notes.txt', { type: 'text/plain' }),
      ],
    });

    assert.dom('[data-test-document]').exists({ count: 1 });
    assert.dom('[data-test-document="lease.pdf"]').exists();
    assert
      .dom('[data-test-file-error]')
      .hasText('notes.txt: Choose a PDF, or a JPEG, PNG or WebP image.');
  });

  test("changing the landlord's photo while the home is edited keeps what was typed", async function (assert) {
    // GIVEN the owner is editing the home, with a new address typed
    // WHEN  they change the landlord's photo on its card
    // THEN  the photo shows, and the form still has the typed address
    const log = uploadLog();
    const landlord = structuredClone(nurul);
    const details = homeDetails({ landlord });
    worker.use(...uploadsApi(log), ...contactFilesApi([landlord], log));
    const shown = structuredClone(details);
    await render(
      <template><HomePage @details={{shown}} @canChange={{true}} /></template>,
    );

    await click('[data-test-edit-home]');
    await fillIn('[data-test-home-address]', 'House 99');
    await triggerEvent('[data-test-landlord-photo] input', 'change', {
      files: [pngFile('nurul.png')],
    });

    assert.dom('[data-test-landlord-photo] img').exists();
    assert.dom('[data-test-home-address]').hasValue('House 99');
  });

  test("a photo that can't be used is named, and the others are saved", async function (assert) {
    // GIVEN Our Flat with no photos
    // WHEN  the owner picks kitchen.png and cv.pdf together
    // THEN  the kitchen is added, and the page says why cv.pdf wasn't
    const log = uploadLog();
    const details = homeDetails();
    worker.use(...uploadsApi(log), ...homeApi(details));
    const shown = structuredClone(details);
    await render(
      <template><HomePage @details={{shown}} @canChange={{true}} /></template>,
    );

    await triggerEvent('[data-test-add-home-photo] input', 'change', {
      files: [pngFile('kitchen.png'), pdfFile('cv.pdf')],
    });

    assert.dom('[data-test-home-photo]').exists({ count: 1 });
    assert
      .dom('[data-test-file-error]')
      .hasText('cv.pdf: Choose a JPEG, PNG or WebP image.');
  });

  test('the owner sees how many photos there are, and no "+" tile at the most', async function (assert) {
    // GIVEN a home with 3 of its 5 photos, then with all 5
    // WHEN  the owner opens Home & landlord
    // THEN  it says "3 of 5" with the tile, then "5 of 5" without it
    for (const [count, tiles] of [
      [3, 1],
      [5, 0],
    ] as const) {
      const details = homeDetails({ photos: photos(count) });
      await render(
        <template>
          <HomePage @details={{details}} @canChange={{true}} />
        </template>,
      );

      assert
        .dom('[data-test-home-photos-count]')
        .hasText(`Home photos · ${count} of 5`);
      assert.dom('[data-test-add-home-photo]').exists({ count: tiles });
    }
  });

  test('picking more photos than fit uploads nothing and says how many do', async function (assert) {
    // GIVEN a home with 3 of its 5 photos
    // WHEN  the owner picks 3 more together
    // THEN  nothing is uploaded, and it says 2 can be added
    const log = uploadLog();
    const details = homeDetails({ photos: photos(3) });
    worker.use(...uploadsApi(log), ...homeApi(structuredClone(details)));
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await triggerEvent('[data-test-add-home-photo] input', 'change', {
      files: [pngFile('a.png'), pngFile('b.png'), pngFile('c.png')],
    });

    assert
      .dom('[data-test-file-error]')
      .hasText('A home can have 5 photos. You can add 2 more.');
    assert.deepEqual(log.started, []);
    assert.dom('[data-test-home-photo]').exists({ count: 3 });
  });

  test("Remove takes a landlord's document off the card, after a confirm", async function (assert) {
    // GIVEN the landlord's lease
    // WHEN  the owner presses Remove on the card and cancels, then presses it
    //       again and confirms
    // THEN  the dialog named the lease; it stays after Cancel, then is gone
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
    const details = homeDetails({ landlord });
    worker.use(...homeApi(details), ...contactFilesApi([landlord], log));
    const shown = structuredClone(details);
    await render(
      <template><HomePage @details={{shown}} @canChange={{true}} /></template>,
    );

    const remove = '[data-test-remove-document="Lease agreement.pdf"]';
    const dialog = '[data-test-remove-document-dialog]';

    await click(remove);
    assert.dom(dialog).includesText('Lease agreement.pdf');
    await click(`${dialog} [data-test-confirm-cancel]`);
    assert.dom('[data-test-document]').exists({ count: 1 });

    await click(remove);
    await click(`${dialog} [data-test-confirm]`);

    assert.dom('[data-test-document]').doesNotExist();
  });

  test("the landlord's Edit has no photo or documents", async function (assert) {
    // GIVEN Nurul, the landlord, with a photo
    // WHEN  the owner edits him
    // THEN  the form has his name and phones, and no files
    const details = homeDetails({
      landlord: { ...nurul, photo_url: viewUrl('nurul') },
    });
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-edit-landlord]');

    assert.dom('[data-test-landlord-name]').hasValue('Nurul Hossain');
    assert.dom('[data-test-landlord-form] input[type="file"]').doesNotExist();
    assert.dom('[data-test-landlord-photo]').doesNotExist();
    assert.dom('[data-test-landlord-documents]').doesNotExist();
  });

  test('× removes a home photo after a confirm, and makes room for another', async function (assert) {
    // GIVEN a home with all 5 of its photos
    // WHEN  the owner presses × on the second and confirms
    // THEN  the dialog showed that photo; only it goes, the count says 4 of
    //       5, and the "+" tile is back
    const details = homeDetails({ photos: photos(5) });
    worker.use(...homeApi(details));
    const shown = structuredClone(details);
    await render(
      <template><HomePage @details={{shown}} @canChange={{true}} /></template>,
    );

    await click('[data-test-remove-home-photo="photo-1"]');
    assert
      .dom('[data-test-remove-home-photo-dialog] img')
      .hasAttribute('src', viewUrl('photo-1'));
    assert.dom('[data-test-home-photo]').exists({ count: 5 });
    await click('[data-test-remove-home-photo-dialog] [data-test-confirm]');

    assert.dom('[data-test-remove-home-photo-dialog]').doesNotExist();
    assert.dom('[data-test-home-photo]').exists({ count: 4 });
    assert.dom('[data-test-remove-home-photo="photo-1"]').doesNotExist();
    assert.dom('[data-test-home-photos-count]').hasText('Home photos · 4 of 5');
    assert.dom('[data-test-add-home-photo]').exists();
  });

  test('a home photo stays after Cancel, and a refusal is said in the dialog', async function (assert) {
    // GIVEN a home with one photo, which someone already removed elsewhere
    // WHEN  the owner presses × and cancels, then presses × and confirms
    // THEN  Cancel sends nothing; the refusal shows with the dialog open
    let requests = 0;
    worker.use(
      http.delete('*/api/v1/home/photos/:file', () => {
        requests += 1;
        const message = 'Photo not found.';
        return HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 404 },
        );
      }),
    );
    const details = homeDetails({ photos: photos(1) });
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-remove-home-photo]');
    await click(
      '[data-test-remove-home-photo-dialog] [data-test-confirm-cancel]',
    );
    assert.strictEqual(requests, 0, 'nothing sent');
    assert.dom('[data-test-remove-home-photo-dialog]').doesNotExist();

    await click('[data-test-remove-home-photo]');
    await click('[data-test-remove-home-photo-dialog] [data-test-confirm]');
    assert
      .dom('[data-test-remove-home-photo-dialog] [data-test-confirm-error]')
      .hasText('Photo not found.');
    assert.dom('[data-test-home-photo]').exists({ count: 1 });
  });

  test("a manager has no × on the photos, and the home's Edit has no photos", async function (assert) {
    // GIVEN a home with two photos
    // WHEN  a manager opens Home & landlord, and the owner edits the home
    // THEN  the manager sees them with no ×; the form has none
    const details = homeDetails({ photos: photos(2) });
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{false}} />
      </template>,
    );
    assert.dom('[data-test-home-photo]').exists({ count: 2 });
    assert.dom('[data-test-remove-home-photo]').doesNotExist();

    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );
    await click('[data-test-edit-home]');
    assert.dom('[data-test-home-form]').exists();
    assert.dom('[data-test-home-photo]').doesNotExist();
  });

  test('before the landlord is saved, documents wait for them', async function (assert) {
    // GIVEN Our Flat, with no landlord yet
    // WHEN  the owner presses Add landlord
    // THEN  it says "Save the landlord to add documents", with no document
    //       picker
    const details = homeDetails();
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-edit-landlord]');

    assert
      .dom('[data-test-landlord-documents-wait]')
      .hasText('Save the landlord to add documents.');
    assert.dom('[data-test-landlord-documents]').doesNotExist();
  });
});
