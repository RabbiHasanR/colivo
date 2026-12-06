import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import {
  homeWithRent,
  publicHome,
  rent,
} from 'colivo-web/tests/helpers/contacts';
import HomeFacts from 'colivo-web/components/settings/home-facts';
import HomePage from 'colivo-web/components/settings/home-page';

const RENTS = [
  rent({
    starts_on: '2027-01-01',
    amount: '21000.00',
    difference: '1000.00',
    reason: 'Yearly increase',
    coming: true,
  }),
  rent(),
];

/** Each rent in the history, as the page says it. */
function rows(): string[] {
  return [...document.querySelectorAll('[data-test-rent-row]')].map(
    (row) =>
      row.querySelector('[data-test-rent-line]')?.textContent?.trim() ?? '',
  );
}

module('Integration | Component | settings/rent-history', function (hooks) {
  setupRenderingTest(hooks);

  test('the owner and a member both see every rent, and which is still to come', async function (assert) {
    // GIVEN the landlord's ৳20,000 becomes ৳21,000 from January 2027
    // WHEN  Home & landlord is shown to the owner, and then to a member
    // THEN  both list the two rents, and only January's says when it starts
    const expected = [
      '৳21,000 from Jan 2027 · +৳1,000 · Yearly increase',
      '৳20,000 from Nov 2026',
    ];
    const details = homeWithRent({ rents: RENTS });
    const home = publicHome({ rents: RENTS });

    await render(
      <template>
        <HomePage @details={{details}} @canChange={{true}} />
      </template>,
    );
    assert.deepEqual(rows(), expected, 'owner');
    assert.dom('[data-test-rent-coming]').exists({ count: 1 });
    assert
      .dom('[data-test-rent-row="2027-01-01"] [data-test-rent-coming]')
      .hasText('Starts Jan 2027');

    await render(<template><HomeFacts @home={{home}} /></template>);
    assert.deepEqual(rows(), expected, 'member');
    assert.dom('[data-test-rent-coming]').hasText('Starts Jan 2027');
  });
});
