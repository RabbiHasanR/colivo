import { module, test } from 'qunit';
import { findAll, render, settled } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { type Role, me } from 'colivo-web/tests/helpers/accounts';
import {
  COOK_BILL_ID,
  billsToPay,
  billsToPayApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import ToPayTab from 'colivo-web/components/expenses/to-pay-tab';

const GAS = {
  id: '01a1fd00-0000-7000-8000-0000000000d3',
  name: 'Gas',
  bill_class: 'prepaid' as const,
  starting: null,
};

module('Integration | Component | expenses/to-pay-tab', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("lists what is left this month, earlier months', the total and what is free to spend", async function (assert) {
    // GIVEN December owes the cook ৳2,500 (due 31 Dec, to Rahima Begum);
    //       September left ৳600 of gas unpaid
    // WHEN  To pay shows December, and ৳6,950 of the home fund is free
    // THEN  Cook reads Postpaid, December salary · 31 Dec, "To Rahima Begum
    //       · 01911-223344", ৳2,500; From September lists Gas; the total to
    //       pay is the server's ৳3,100; it says what the home fund has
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
          free_to_spend: '6950.00',
        }),
      ),
    );

    await render(<template><ToPayTab /></template>);

    assert
      .dom('[data-test-to-pay-line="Cook"]')
      .includesText('Postpaid')
      .includesText('December salary · 31 Dec')
      .includesText('To Rahima Begum · 01911-223344')
      .includesText('৳2,500');
    assert.dom('[data-test-to-pay-total]').includesText('৳3,100');
    assert
      .dom('[data-test-free-to-spend]')
      .hasText(
        'The home fund has ৳6,950 to spend. A bill moves to Expenses once it is paid.',
      );
    assert
      .dom('[data-test-earlier="2026-09-01"]')
      .includesText('From September')
      .includesText('Gas')
      .includesText('৳600');
  });

  test('a worked-out line is tagged Estimated; an entered one is not', async function (assert) {
    // GIVEN December's To pay has Landlord rent worked out at ৳15,645
    //       and the cook's ৳2,500 entered
    // WHEN  To pay shows December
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

    await render(<template><ToPayTab /></template>);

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
    // WHEN  To pay shows December
    // THEN  Short by reads ৳1,461 with "Still to pay ৳3,081, free to spend
    //       ৳1,620."; once not short, there is no Short by
    worker.use(
      billsToPayApi(
        billsToPay({
          total: '3081.00',
          free_to_spend: '1620.00',
          short_by: '1461.00',
        }),
      ),
    );

    await render(<template><ToPayTab /></template>);

    assert
      .dom('[data-test-short-by]')
      .includesText('৳1,461')
      .includesText('Still to pay ৳3,081, free to spend ৳1,620.');

    worker.use(
      billsToPayApi(billsToPay({ total: '500.00', free_to_spend: '1620.00' })),
    );
    await this.owner.lookup('service:bills').readToPay();
    await settled();

    assert.dom('[data-test-short-by]').doesNotExist();
  });

  /** Landlord rent, worked out at ৳15,645: no bill entered yet. */
  const estimatedRent = toPayLine({
    bill_id: null,
    bill_category: {
      id: '01a1fd00-0000-7000-8000-0000000000d9',
      name: 'Landlord rent',
      bill_class: 'rent',
      starting: 'landlord_rent',
    },
    amount: '15645.00',
    estimated: true,
  });

  test("Give money to a member opens Move money on that bill, for a holder; an earlier month's Estimated one has none", async function (assert) {
    // GIVEN our months are November and December; December's To pay has the
    //       cook's ৳2,500 entered and Landlord rent Estimated
    // WHEN  it shows to a home fund holder, then to a member; then November's
    //       shows to the holder, Landlord rent Estimated there too
    // THEN  for the holder, December's two open Give money on Funds, on that
    //       bill, and November's has none, as its payment would count in
    //       December; for the member, there is none
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const lines = [toPayLine(), estimatedRent];
    worker.use(billsToPayApi(billsToPay({ lines, can_pay: true })));
    await render(<template><ToPayTab /></template>);

    assert
      .dom('[data-test-give-to-member="Cook"]')
      .hasAttribute('href', `/funds?bill=${COOK_BILL_ID}&move=give`);
    assert
      .dom('[data-test-give-to-member="Landlord rent"]')
      .hasAttribute(
        'href',
        `/funds?bill=${estimatedRent.bill_category.id}.2026-12-01&move=give`,
      );

    worker.use(billsToPayApi(billsToPay({ lines, can_pay: false })));
    await this.owner.lookup('service:bills').readToPay();
    await settled();
    assert.dom('[data-test-give-to-member]').doesNotExist();

    const november = '2026-11-01';
    worker.use(
      billsToPayApi(
        billsToPay({
          month: november,
          lines: [{ ...estimatedRent, month: november }],
          can_pay: true,
        }),
      ),
    );
    await this.owner.lookup('service:bills').readToPay(november);
    await settled();
    assert.dom('[data-test-to-pay-line="Landlord rent"]').exists();
    assert.dom('[data-test-give-to-member]').doesNotExist();
  });

  const payers: Array<[string, Role, boolean, string[]]> = [
    // [who, their role, holds home fund cash, what they can mark paid]
    ['the owner', 'owner', false, ['Cook', 'Landlord rent']],
    ['a manager', 'manager', true, ['Cook', 'Landlord rent']],
    ['a home fund keeper', 'member', true, ['Cook']],
    ['a member', 'member', false, []],
  ];
  for (const [who, role, holds, marks] of payers) {
    test(`Mark paid is offered to who can record it (${who})`, async function (assert) {
      // GIVEN the cook's bill is entered and Landlord rent is Estimated
      // WHEN  To pay shows to ${who}
      // THEN  they can mark paid: ${marks.join(', ') || 'nothing'}; an
      //       Estimated one adds a bill, which only the owner and managers do
      this.owner.lookup('service:session').me = me(role);
      worker.use(
        billsToPayApi(
          billsToPay({ lines: [toPayLine(), estimatedRent], can_pay: holds }),
        ),
      );

      await render(<template><ToPayTab /></template>);

      assert.deepEqual(
        findAll('[data-test-mark-paid]').map((each) =>
          each.getAttribute('data-test-mark-paid'),
        ),
        marks,
      );
    });
  }

  test("a bill's name links to its page; an Estimated one has no page yet", async function (assert) {
    // GIVEN December owes the cook, and Landlord rent is Estimated
    // WHEN  To pay shows
    // THEN  Cook links to its bill's page; Landlord rent is not a link
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    worker.use(
      billsToPayApi(billsToPay({ lines: [toPayLine(), estimatedRent] })),
    );

    await render(<template><ToPayTab /></template>);

    assert
      .dom('[data-test-to-pay-line="Cook"] [data-test-bill-link]')
      .hasText('Cook')
      .hasAttribute('href', `/expenses/bills/${COOK_BILL_ID}`);
    assert
      .dom('[data-test-to-pay-line="Landlord rent"] [data-test-bill-link]')
      .doesNotExist();
  });
});
