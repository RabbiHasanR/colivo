import { module, test } from 'qunit';
import { click, fillIn, select, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs } from 'colivo-web/tests/helpers/accounts';
import { rentChangesApi } from 'colivo-web/tests/helpers/contacts';

module('Acceptance | rent change', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks);

  test.todo(
    "acceptance: owner raises the landlord's rent from next month and sees it in the rent history",
    async function (assert) {
      // GIVEN the owner of "Our Flat", which pays ৳20,000 since November 2026
      // WHEN  they change the rent to ৳21,000 from January: "Yearly increase"
      // THEN  Monthly rent is still ৳20,000, and the history lists the new
      //       rent as still to come, with the difference and the reason
      worker.use(loggedInAs('owner'), ...rentChangesApi());

      await visit('/settings/home');
      await click('[data-test-change-rent]');
      await fillIn('[data-test-change-rent-amount]', '21000');
      await select('[data-test-change-rent-month]', '2027-01-01');
      await fillIn('[data-test-change-rent-reason]', 'Yearly increase');
      await click('[data-test-change-rent-submit]');

      assert.dom('[data-test-change-rent-dialog]').doesNotExist();
      assert.dom('[data-test-home-rent]').hasValue('20000');
      assert.dom('[data-test-rent-row]').exists({ count: 2 });
      assert
        .dom('[data-test-rent-row="2027-01-01"]')
        .includesText('৳21,000 from Jan 2027 · +৳1,000 · Yearly increase')
        .includesText('Starts Jan 2027');
    },
  );
});
