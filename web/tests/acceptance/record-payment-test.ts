import { module, test } from 'qunit';
import { click, currentURL, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { MARUF, fundsApi } from 'colivo-web/tests/helpers/funds';

module('Acceptance | record a payment', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('a member opening Record a payment is sent Home, where Quick actions has no Record payment', async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  he opens /expenses/payments/new
    // THEN  he is on Home, and Quick actions has no Record payment
    worker.use(loggedInAs('member', { id: MARUF.id, name: MARUF.name }));

    await visit('/expenses/payments/new');

    assert.strictEqual(currentURL(), '/');
    assert.dom('[data-test-quick-actions]').exists();
    assert.dom('[data-test-quick-record-payment]').doesNotExist();
  });

  test("the owner opens Record a payment from Home's Quick actions and from Expenses → Funds", async function (assert) {
    // GIVEN Rabbi (owner) is logged in
    // WHEN  he presses Record payment on Home's Quick actions; then opens
    //       Expenses → Funds
    // THEN  Record a payment opens with its New payment form; the Funds tab
    //       links to it too
    worker.use(loggedInAs('owner'), ...fundsApi());

    await visit('/');
    await click('[data-test-quick-record-payment]');
    assert.strictEqual(currentURL(), '/expenses/payments/new');
    assert.dom('[data-test-record-payment-form]').exists();

    await visit('/expenses/funds');
    assert
      .dom('[data-test-record-payment]')
      .hasAttribute('href', '/expenses/payments/new');
  });
});
