import { module, test } from 'qunit';
import { render, settled } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  COOK_BILL_ID,
  billsToPay,
  billsToPayApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import BillsToPayPage from 'colivo-web/components/bills/bills-to-pay-page';

const GAS = {
  id: '01a1fd00-0000-7000-8000-0000000000d3',
  name: 'Gas',
  bill_class: 'prepaid' as const,
  starting: null,
};

module('Integration | Component | bills/bills-to-pay-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('shows whom we owe, earlier months and the total', async function (assert) {
    // GIVEN December owes the cook ৳2,500 (due 31 Dec, to Rahima Begum);
    //       September left ৳600 of gas unpaid
    // WHEN  Bills to pay shows December
    // THEN  Cook reads Postpaid, December salary · 31 Dec, "To Rahima Begum
    //       · 01911-223344", ৳2,500; From September lists Gas; the total to
    //       pay is the server's ৳3,100
    worker.use(
      billsToPayApi(
        billsToPay({
          lines: [toPayLine()],
          earlier: [
            {
              month: '2026-09-01',
              lines: [
                toPayLine({
                  bill_id: '01a1fd00-0000-7000-8000-0000000b0009',
                  bill_category: GAS,
                  month: '2026-09-01',
                  due_on: null,
                  note: null,
                  paid_to: null,
                  amount: '600.00',
                }),
              ],
            },
          ],
          total: '3100.00',
        }),
      ),
    );
    await this.owner.lookup('service:bills').readToPay();

    await render(<template><BillsToPayPage /></template>);

    assert
      .dom('[data-test-to-pay-line="Cook"]')
      .includesText('Postpaid')
      .includesText('December salary · 31 Dec')
      .includesText('To Rahima Begum · 01911-223344')
      .includesText('৳2,500');
    assert.dom('[data-test-to-pay-total]').includesText('৳3,100');
    assert
      .dom('[data-test-earlier="2026-09-01"]')
      .includesText('From September')
      .includesText('Gas')
      .includesText('৳600');
  });

  test('a worked-out line is tagged Estimated; an entered one is not', async function (assert) {
    // GIVEN December's Bills to pay has Landlord rent worked out at ৳15,645
    //       and the cook's ৳2,500 entered
    // WHEN  Bills to pay shows December
    // THEN  Landlord rent is tagged Estimated; Cook is not
    worker.use(
      billsToPayApi(
        billsToPay({
          lines: [
            toPayLine(),
            toPayLine({
              bill_id: null,
              bill_category: {
                id: '01a1fd00-0000-7000-8000-0000000000d9',
                name: 'Landlord rent',
                bill_class: 'rent',
                starting: 'landlord_rent',
              },
              due_on: null,
              note: null,
              paid_to: null,
              amount: '15645.00',
              estimated: true,
            }),
          ],
        }),
      ),
    );
    await this.owner.lookup('service:bills').readToPay();

    await render(<template><BillsToPayPage /></template>);

    assert
      .dom('[data-test-to-pay-line="Landlord rent"] [data-test-estimated]')
      .hasText('Estimated');
    assert
      .dom('[data-test-to-pay-line="Cook"] [data-test-estimated]')
      .doesNotExist();
  });

  test('Short by shows how much more the bills are than the cash free to spend, only when they are', async function (assert) {
    // GIVEN December's bills to pay are ৳3,081 and ৳1,620 is free to
    //       spend, so the server says short by ৳1,461; then it is not short
    // WHEN  Bills to pay shows December
    // THEN  Short by reads ৳1,461 with "Bills to pay ৳3,081, free to spend
    //       ৳1,620."; once not short, there is no Short by card
    worker.use(
      billsToPayApi(
        billsToPay({
          total: '3081.00',
          free_to_spend: '1620.00',
          short_by: '1461.00',
        }),
      ),
    );
    await this.owner.lookup('service:bills').readToPay();

    await render(<template><BillsToPayPage /></template>);

    assert
      .dom('[data-test-short-by]')
      .includesText('৳1,461')
      .includesText('Bills to pay ৳3,081, free to spend ৳1,620.');

    worker.use(
      billsToPayApi(billsToPay({ total: '500.00', free_to_spend: '1620.00' })),
    );
    await this.owner.lookup('service:bills').readToPay();
    await settled();

    assert.dom('[data-test-short-by]').doesNotExist();
  });

  test('Give to a member opens Give money with the bill chosen, for a holder and a bill entered', async function (assert) {
    // GIVEN December's Bills to pay has the cook's ৳2,500 entered and
    //       Landlord rent worked out
    // WHEN  it shows to a home fund holder, then to a member
    // THEN  for the holder, Cook's Give to a member links to
    //       /expenses/give?bill=<the cook's bill>, and Landlord rent has
    //       none; for the member, there is none
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const lines = [
      toPayLine(),
      toPayLine({
        bill_id: null,
        bill_category: {
          id: '01a1fd00-0000-7000-8000-0000000000d9',
          name: 'Landlord rent',
          bill_class: 'rent',
          starting: 'landlord_rent',
        },
        amount: '15645.00',
        estimated: true,
      }),
    ];
    worker.use(billsToPayApi(billsToPay({ lines, can_pay: true })));
    await this.owner.lookup('service:bills').readToPay();
    await render(<template><BillsToPayPage /></template>);

    assert
      .dom('[data-test-give-to-member="Cook"]')
      .hasAttribute('href', `/expenses/give?bill=${COOK_BILL_ID}`);
    assert.dom('[data-test-give-to-member="Landlord rent"]').doesNotExist();

    worker.use(billsToPayApi(billsToPay({ lines, can_pay: false })));
    await this.owner.lookup('service:bills').readToPay();
    await settled();
    assert.dom('[data-test-give-to-member]').doesNotExist();
  });
});
