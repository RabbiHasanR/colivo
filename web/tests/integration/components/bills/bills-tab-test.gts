import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  COOK_BILL_ID,
  bill,
  billsApi,
  billsMonth,
} from 'colivo-web/tests/helpers/bills';
import {
  MARUF,
  entriesApi,
  entriesMonth,
  entry,
} from 'colivo-web/tests/helpers/entries';
import BillsTab from 'colivo-web/components/bills/bills-tab';

const INTERNET_ID = '01a1fd00-0000-7000-8000-0000000e0b01';

/** Maruf's ৳1,050 internet top-up, paid on the spot from his pocket. */
const internet = entry({
  id: INTERNET_ID,
  kind: 'bill',
  amount: '1050.00',
  pocket_part: '1050.00',
  member: MARUF,
  note: 'December top-up',
  bill_category: {
    id: '01a1fd00-0000-7000-8000-0000000000d2',
    name: 'Internet',
    bill_class: 'prepaid',
    starting: null,
  },
  status: 'waiting',
});

module('Integration | Component | bills/bills-tab', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("a month's bills show what is paid of each, their status and the month's total", async function (assert) {
    // GIVEN December has the cook's ৳2,500 with ৳1,000 paid and ৳500
    //       waiting, and Maruf's ৳1,050 internet paid on the spot, waiting;
    //       the server says the month's bills total ৳2,500
    // WHEN  the Bills tab shows December
    // THEN  Cook reads "Paid ৳1,000 of ৳2,500", Part paid, Payment waiting;
    //       the internet reads Waiting; the total is ৳2,500
    worker.use(
      billsApi(
        billsMonth({
          bills: [
            bill({
              paid: '1000.00',
              waiting: '500.00',
              left: '1000.00',
              status: 'part_paid',
            }),
          ],
          total: '2500.00',
        }),
      ),
      entriesApi(entriesMonth({ entries: [internet] })),
    );
    await this.owner.lookup('service:bills').openMonth();
    await this.owner.lookup('service:entries').openMonth();

    await render(<template><BillsTab /></template>);

    const cook = `[data-test-bill="${COOK_BILL_ID}"]`;
    assert.dom(cook).includesText('Paid ৳1,000 of ৳2,500');
    assert.dom(`${cook} [data-test-bill-status]`).hasText('Part paid');
    assert.dom(`${cook} [data-test-bill-waiting]`).hasText('Payment waiting');
    assert
      .dom(`[data-test-entry="${INTERNET_ID}"] [data-test-entry-status]`)
      .hasText('Waiting');
    assert.dom('[data-test-bills-total]').includesText('৳2,500');
  });

  test("an owed bill's name links to its bill page; a bill paid on the spot's to its entry page", async function (assert) {
    // GIVEN December has the cook's bill and Maruf's internet paid on the spot
    // WHEN  the Bills tab shows December
    // THEN  Cook links to /expenses/bills/<its id>; Internet to
    //       /expenses/entries/<its id>
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    worker.use(
      billsApi(billsMonth({ bills: [bill()] })),
      entriesApi(entriesMonth({ entries: [internet] })),
    );
    await this.owner.lookup('service:bills').openMonth();
    await this.owner.lookup('service:entries').openMonth();

    await render(<template><BillsTab /></template>);

    assert
      .dom(`[data-test-bill="${COOK_BILL_ID}"] [data-test-bill-link]`)
      .hasText('Cook')
      .hasAttribute('href', `/expenses/bills/${COOK_BILL_ID}`);
    assert
      .dom(`[data-test-entry="${INTERNET_ID}"] [data-test-entry-link]`)
      .hasText('Internet')
      .hasAttribute('href', `/expenses/entries/${INTERNET_ID}`);
  });
});
