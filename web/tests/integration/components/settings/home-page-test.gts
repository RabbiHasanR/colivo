import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { homeDetails, nurul } from 'colivo-web/tests/helpers/contacts';
import HomePage from 'colivo-web/components/settings/home-page';

module('Integration | Component | settings/home-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("the home card shows the home's details and saves changes", async function (assert) {
    // GIVEN Our Flat (OF-4827), with no address, lease start or rent yet
    // WHEN  the owner types the address, the rent and the lease start, and saves
    // THEN  the name and Home ID showed, and the changes are sent; no landlord
    //       is sent while the landlord's name is empty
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
        return HttpResponse.json({ success: true, message: 'Landlord saved' });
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
          name: 'Our Flat',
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
    // THEN  the home is saved, then the landlord with his phone (primary) and email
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
        return HttpResponse.json({ success: true, message: 'Landlord saved' });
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

    assert.deepEqual(sent[1], [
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
});
