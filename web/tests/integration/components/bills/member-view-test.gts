import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  COOK_BILL_ID,
  billApi,
  billPage,
  billsToPay,
  billsToPayApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import BillPage from 'colivo-web/components/bills/bill-page';
import BillsToPayPage from 'colivo-web/components/bills/bills-to-pay-page';

module('Integration | Component | bills/member view', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('a member sees a bill and Bills to pay with nothing to change', async function (assert) {
    // GIVEN Maruf (member) is looking; December owes the cook ৳2,500; the
    //       server says he can't change the bill nor pay it
    // WHEN  he opens the cook's bill and Bills to pay
    // THEN  he sees the cook on both, with no Edit, Remove or Mark paid
    this.owner.lookup('service:session').me = me('member');
    worker.use(
      // Before GET /bills/:id, which "to-pay" would match too.
      billsToPayApi(billsToPay({ lines: [toPayLine()], can_pay: false })),
      billApi(billPage({ can_edit: false })),
    );
    const bills = this.owner.lookup('service:bills');
    await Promise.all([bills.open(COOK_BILL_ID), bills.readToPay()]);

    await render(<template><BillPage /></template>);
    assert.dom('[data-test-bill-facts]').includesText('৳2,500');
    assert.dom('[data-test-edit-bill]').doesNotExist();
    assert.dom('[data-test-remove-bill]').doesNotExist();

    await render(<template><BillsToPayPage /></template>);
    assert.dom('[data-test-to-pay-line="Cook"]').exists();
    assert.dom('[data-test-mark-paid]').doesNotExist();
  });
});
