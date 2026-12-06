import { module, test } from 'qunit';
import { click, fillIn, render, select } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  homeDetails,
  homeWithRent,
  rent,
  rentChangesApi,
} from 'colivo-web/tests/helpers/contacts';
import HomePage from 'colivo-web/components/settings/home-page';

/** Collects what `POST /home/rent-changes` is sent, then lets it through. */
function sentChanges(): unknown[] {
  const sent: unknown[] = [];
  worker.use(
    http.post('*/api/v1/home/rent-changes', async ({ request }) => {
      sent.push(await request.clone().json());
      return undefined;
    }),
  );
  return sent;
}

module('Integration | Component | settings/change-rent', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('Change rent offers the allowed months and sends the rent, month and reason', async function (assert) {
    // GIVEN Our Flat pays ৳20,000; a change may start in December or January
    // WHEN  the owner opens Change rent, types ৳21,000 and "Yearly", and keeps
    //       the first month
    // THEN  both months were offered, the change is sent, and the page lists it
    worker.use(...rentChangesApi());
    const sent = sentChanges();
    const details = homeWithRent();
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );

    await click('[data-test-change-rent]');
    const months = [
      ...document.querySelectorAll('[data-test-change-rent-month] option'),
    ].map((option) => option.textContent?.trim());
    await fillIn('[data-test-change-rent-amount]', '21000');
    await fillIn('[data-test-change-rent-reason]', 'Yearly');
    await click('[data-test-change-rent-submit]');

    assert.deepEqual(months, ['December 2026', 'January 2027']);
    assert.deepEqual(sent, [
      { amount: '21000', starts_on: '2026-12-01', reason: 'Yearly' },
    ]);
    assert.dom('[data-test-rent-row="2026-12-01"]').exists();
  });

  test('an empty rent or reason is said under its field, and a refusal in the dialog', async function (assert) {
    // GIVEN the owner opened Change rent
    // WHEN  they send it empty, then filled in but refused by the API (400)
    // THEN  the first sends nothing and says what is missing; the second
    //       shows why, with the dialog still open
    const refusal = 'Choose one of the months after the current rent began.';
    let requests = 0;
    worker.use(
      http.post('*/api/v1/home/rent-changes', () => {
        requests += 1;
        return HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 400 },
        );
      }),
    );
    const details = homeWithRent();
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );
    await click('[data-test-change-rent]');

    await click('[data-test-change-rent-submit]');
    assert.strictEqual(requests, 0, 'nothing sent');
    assert
      .dom('[data-test-field="amount"]')
      .includesText('New monthly rent is required.');
    assert
      .dom('[data-test-field="reason"]')
      .includesText('Reason is required.');

    await fillIn('[data-test-change-rent-amount]', '21000');
    await select('[data-test-change-rent-month]', '2027-01-01');
    await fillIn('[data-test-change-rent-reason]', 'Yearly');
    await click('[data-test-change-rent-submit]');
    assert.dom('[data-test-change-rent-error]').hasText(refusal);
    assert.dom('[data-test-change-rent-dialog]').exists();
  });

  for (const [who, details, canChange] of [
    ['a manager', homeWithRent(), false],
    ['the owner before the rent is set', homeDetails(), true],
  ] as const) {
    test(`no Change rent for ${who}`, async function (assert) {
      // GIVEN a manager, or an owner whose home has no monthly rent yet
      // WHEN  they open Home & landlord
      // THEN  the rent shows, but there is no Change rent
      await render(
        <template>
          <HomePage @details={{details}} @canChange={{canChange}} />
        </template>,
      );

      assert.dom('[data-test-fact="Monthly rent"]').exists();
      assert.dom('[data-test-change-rent]').doesNotExist();
    });
  }

  test('Remove takes a coming change off after a confirm; the current rent has none', async function (assert) {
    // GIVEN ৳20,000 now, and ৳21,000 from January 2027 still to come
    // WHEN  the owner presses Remove on it and confirms
    // THEN  only the coming one had Remove, and it is gone from the history
    const details = homeWithRent({
      rents: [
        rent({
          starts_on: '2027-01-01',
          amount: '21000.00',
          difference: '1000.00',
          reason: 'Yearly',
          coming: true,
        }),
        rent(),
      ],
    });
    worker.use(...rentChangesApi(details));
    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );
    assert.dom('[data-test-remove-rent-change]').exists({ count: 1 });

    await click('[data-test-remove-rent-change="2027-01-01"]');
    assert
      .dom('[data-test-remove-rent-change-dialog]')
      .includesText('৳21,000 from Jan 2027');
    await click('[data-test-remove-rent-change-confirm]');

    assert.dom('[data-test-remove-rent-change-dialog]').doesNotExist();
    assert.dom('[data-test-rent-row]').exists({ count: 1 });
    assert.dom('[data-test-rent-row="2026-11-01"]').exists();
  });
});
