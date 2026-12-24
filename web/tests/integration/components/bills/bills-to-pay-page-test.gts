import { module, test } from 'qunit';
import { findAll, render, settled } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  COOK_BILL_ID,
  billsToPay,
  billsToPayApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { MARUF, entry } from 'colivo-web/tests/helpers/entries';
import BillsToPayPage from 'colivo-web/components/bills/bills-to-pay-page';

const GAS = {
  id: '01a1fd00-0000-7000-8000-0000000000d3',
  name: 'Gas',
  bill_class: 'prepaid' as const,
};
const INTERNET_PAID_ID = '01a1fd00-0000-7000-8000-0000000e0b02';

/** The class totals card, row by row. */
const classTotals = () =>
  findAll('[data-test-class-total]').map((row) =>
    row.textContent?.replace(/\s+/g, ' ').trim(),
  );

module('Integration | Component | bills/bills-to-pay-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('shows whom we owe, earlier months, the class totals and what is already paid', async function (assert) {
    // GIVEN December owes the cook ৳2,500 (due 31 Dec, to Rahima Begum);
    //       September left ৳600 of gas unpaid; Maruf paid ৳1,050 of
    //       internet; the server's class totals are Prepaid ৳600 and
    //       Postpaid ৳2,500, Household ৳0
    // WHEN  Bills to pay shows December
    // THEN  Cook reads Postpaid, December salary · 31 Dec, "To Rahima Begum
    //       · 01911-223344", ৳2,500; From September lists Gas; the totals
    //       read Rent, Prepaid and Postpaid with no Household; the total
    //       to pay is the server's ৳3,100; Already paid lists the internet,
    //       by Maruf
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
          by_class: [
            { bill_class: 'rent', total: '0.00' },
            { bill_class: 'prepaid', total: '600.00' },
            { bill_class: 'postpaid', total: '2500.00' },
            { bill_class: 'other', total: '0.00' },
          ],
          total: '3100.00',
          already_paid: [
            entry({
              id: INTERNET_PAID_ID,
              kind: 'bill',
              amount: '1050.00',
              member: MARUF,
              bill_category: {
                id: '01a1fd00-0000-7000-8000-0000000000d2',
                name: 'Internet',
                bill_class: 'prepaid',
              },
              status: 'confirmed',
            }),
          ],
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
    assert.deepEqual(classTotals(), [
      'Rent ৳0',
      'Prepaid ৳600',
      'Postpaid ৳2,500',
    ]);
    assert
      .dom(`[data-test-already-paid="${INTERNET_PAID_ID}"]`)
      .includesText('Internet')
      .includesText('Maruf')
      .includesText('৳1,050');
  });

  test('the class totals show Household once it is above ৳0', async function (assert) {
    // GIVEN December's bills to pay include ৳800 of household things
    // WHEN  Bills to pay shows December
    // THEN  the class totals end with Household ৳800
    worker.use(
      billsToPayApi(
        billsToPay({
          by_class: [
            { bill_class: 'rent', total: '0.00' },
            { bill_class: 'prepaid', total: '0.00' },
            { bill_class: 'postpaid', total: '0.00' },
            { bill_class: 'other', total: '800.00' },
          ],
          total: '800.00',
        }),
      ),
    );
    await this.owner.lookup('service:bills').readToPay();

    await render(<template><BillsToPayPage /></template>);

    assert.deepEqual(classTotals(), [
      'Rent ৳0',
      'Prepaid ৳0',
      'Postpaid ৳0',
      'Household ৳800',
    ]);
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
