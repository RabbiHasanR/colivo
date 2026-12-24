import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { billCategory } from 'colivo-web/tests/helpers/bill-categories';
import {
  COOK_BILL_ID,
  bill,
  billApi,
  billPage,
  billsApi,
  billsMonth,
  billsToPay,
  billsToPayApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { entriesApi } from 'colivo-web/tests/helpers/entries';
import BillPage from 'colivo-web/components/bills/bill-page';
import BillsTab from 'colivo-web/components/bills/bills-tab';
import BillsToPayPage from 'colivo-web/components/bills/bills-to-pay-page';

module('Integration | Component | bills/member view', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('a member sees the bills, a bill and Bills to pay with nothing to change', async function (assert) {
    // GIVEN Maruf (member) is looking; December owes the cook ৳2,500; the
    //       server says he can't change the bill nor pay it
    // WHEN  he opens Expenses → Bills, the cook's bill and Bills to pay
    // THEN  he sees the cook on each, with no Add a bill, Edit, Remove or
    //       Mark paid
    this.owner.lookup('service:session').me = me('member');
    const categories = [billCategory()];
    worker.use(
      billsApi(billsMonth({ bills: [bill({ can_edit: false })] })),
      entriesApi(),
      // Before GET /bills/:id, which "to-pay" would match too.
      billsToPayApi(billsToPay({ lines: [toPayLine()], can_pay: false })),
      billApi(billPage({ can_edit: false })),
    );
    const bills = this.owner.lookup('service:bills');
    await Promise.all([
      bills.openMonth(),
      this.owner.lookup('service:entries').openMonth(),
      bills.open(COOK_BILL_ID),
      bills.readToPay(),
    ]);

    await render(<template><BillsTab @categories={{categories}} /></template>);
    assert.dom(`[data-test-bill="${COOK_BILL_ID}"]`).exists();
    assert.dom('[data-test-add-bill]').doesNotExist();

    await render(<template><BillPage /></template>);
    assert.dom('[data-test-bill-facts]').includesText('৳2,500');
    assert.dom('[data-test-edit-bill]').doesNotExist();
    assert.dom('[data-test-remove-bill]').doesNotExist();

    await render(<template><BillsToPayPage /></template>);
    assert.dom('[data-test-to-pay-line="Cook"]').exists();
    assert.dom('[data-test-mark-paid]').doesNotExist();
  });
});
