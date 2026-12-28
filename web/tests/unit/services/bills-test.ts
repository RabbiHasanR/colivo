import { module, test } from 'qunit';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  billCategoriesApi,
  billCategory,
} from 'colivo-web/tests/helpers/bill-categories';
import { billsToPayApi } from 'colivo-web/tests/helpers/bills';
import { contactsApi, rahima } from 'colivo-web/tests/helpers/contacts';
import { requestLog } from 'colivo-web/tests/helpers/requests';

const cook = billCategory();

module('Unit | Service | bills', function (hooks) {
  setupTest(hooks);
  setupMsw(hooks);

  for (const what of ['one of our bills', 'a contact'] as const) {
    test(`the bills to pay are read again once ${what} is renamed`, async function (assert) {
      // GIVEN the bills to pay were read for Add expense less than a minute
      //       ago
      // WHEN  the owner renames the cook's bill, or the cook, then the bills
      //       to pay are asked for again
      // THEN  they are read again, as they say both names
      const log = requestLog();
      worker.use(
        log.handler,
        billsToPayApi(),
        ...billCategoriesApi([cook]),
        ...contactsApi([rahima]),
      );
      const bills = this.owner.lookup('service:bills');
      await bills.toPayNow();
      if (what === 'one of our bills') {
        const billCategories = this.owner.lookup('service:bill-categories');
        await billCategories.update(cook.id, { name: 'Cook and cleaner' });
      } else {
        const contacts = this.owner.lookup('service:contacts');
        await contacts.update(rahima.id, { name: 'Rahima Khatun' });
      }
      log.clear();

      await bills.toPayNow();

      assert.deepEqual(await log.sent(), ['GET bills/to-pay']);
    });
  }
});
