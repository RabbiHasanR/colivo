import { module, test } from 'qunit';
import { click, fillIn, select, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import { billsApi, paidToRahima } from 'colivo-web/tests/helpers/bills';
import { contactsApi, rahima } from 'colivo-web/tests/helpers/contacts';

module('Acceptance | bills', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: manager adds a bill with an estimate paid to the cook',
    async function (assert) {
      // GIVEN a manager of "Our Flat", with Rahima Begum, the cook
      // WHEN  she opens Bills & categories and adds Cook: postpaid, ৳2,500
      //       every month, paid to Rahima
      // THEN  Cook is listed with "৳2,500" and "Rahima Begum · 01911-223344"
      worker.use(
        loggedInAs('manager'),
        ...billsApi(undefined, [paidToRahima]),
        ...contactsApi([rahima]),
      );

      await visit('/settings/bills');
      await fillIn('[data-test-bill-name]', 'Cook');
      await select('[data-test-bill-class]', 'postpaid');
      await fillIn('[data-test-bill-estimate]', '2500');
      await select('[data-test-bill-paid-to]', rahima.id);
      await click('[data-test-bill-submit]');

      assert
        .dom('[data-test-bill-row="Cook"]')
        .includesText('৳2,500')
        .includesText('Rahima Begum · 01911-223344');
    },
  );
});
