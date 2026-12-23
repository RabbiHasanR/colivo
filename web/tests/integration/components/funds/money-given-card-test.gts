import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { owner } from 'colivo-web/tests/helpers/members';
import {
  MARUF,
  SHUSIL,
  groceryFund,
  holder,
  homeFund,
  shopper,
} from 'colivo-web/tests/helpers/funds';
import { COOK_BILL_ID, COOK_BILL_REF } from 'colivo-web/tests/helpers/bills';
import MoneyGivenCard from 'colivo-web/components/funds/money-given-card';

/** The grocery fund, with `given` the money with Maruf, if any. */
const funds = (given: ReturnType<typeof shopper>[]) => [
  groceryFund({
    holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '1000.00')],
    with_shoppers: given,
  }),
  homeFund(),
];

module('Integration | Component | funds/money-given-card', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("a member's Home shows the grocery money given to them, to spend or hand back", async function (assert) {
    // GIVEN Shusil gave me (Maruf, a member) ৳500 for groceries
    // WHEN  my Home shows, and I press Hand back ›
    // THEN  "Money given to you" reads "For groceries · ৳500" and "From the
    //       grocery fund"; Spend › opens Expenses; Hand back › opens the
    //       hand-back dialog
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    this.owner.lookup('service:funds').shown = funds([shopper(MARUF)]);
    await render(<template><MoneyGivenCard /></template>);

    assert.dom('[data-test-money-given]').includesText('Money given to you');
    assert.dom('[data-test-given-for]').hasText('For groceries · ৳500');
    assert.dom('[data-test-given-from]').hasText('From the grocery fund');
    assert.dom('[data-test-spend-given]').hasAttribute('href', '/expenses');
    await click('[data-test-hand-back]');
    assert.dom('[data-test-hand-back-dialog]').exists();
  });

  test("a member's Home shows the home fund money given to them for a bill, to pay it", async function (assert) {
    // GIVEN Rabbi gave me (Maruf, a member) ৳1,500 from the home fund for
    //       the cook's bill, due 31 Dec; no grocery money
    // WHEN  my Home shows
    // THEN  "Money given to you" reads "Cook · ৳1,500" and "From the home
    //       fund · due 31 Dec", with no groceries line; Pay › opens I paid a
    //       bill on the cook's bill
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund({
        with_shoppers: [shopper(MARUF, '1500.00', { bill: COOK_BILL_REF })],
      }),
    ];
    await render(<template><MoneyGivenCard /></template>);

    assert.dom('[data-test-given-for-bill]').hasText('Cook · ৳1,500');
    assert
      .dom('[data-test-given-from-bill]')
      .hasText('From the home fund · due 31 Dec');
    assert.dom('[data-test-given-for]').doesNotExist();
    assert
      .dom('[data-test-pay-given]')
      .hasAttribute('href', `/i-paid/bill?bill=${COOK_BILL_ID}`);
  });

  const states = [
    // [the case, the money with Maruf, what the card shows]
    [
      'handing it all back',
      [
        shopper(MARUF, '500.00', {
          spent: '420.00',
          left: '80.00',
          handing_back: '80.00',
          can_spend: '0.00',
        }),
      ],
      ['For groceries · ৳80', '৳80 handing back · waiting'],
    ],
    ['nothing given', [], null],
    [
      'settled',
      [
        shopper(MARUF, '500.00', {
          spent: '500.00',
          left: '0.00',
          can_spend: '0.00',
        }),
      ],
      null,
    ],
  ] as const;
  for (const [name, given, shows] of states) {
    test(`Money given to you while ${name}`, async function (assert) {
      // GIVEN the money given to me (Maruf): ${name}
      // WHEN  my Home shows
      // THEN  the card shows ${shows ? shows.join(', ') : 'nothing'}, with
      //       no Spend or Hand back while nothing is left to spend
      this.owner.lookup('service:session').me = me('member', {
        id: MARUF.id,
        name: MARUF.name,
      });
      this.owner.lookup('service:funds').shown = funds([...given]);
      await render(<template><MoneyGivenCard /></template>);

      if (shows) {
        assert.dom('[data-test-given-for]').hasText(shows[0]);
        assert.dom('[data-test-handing-back]').hasText(shows[1]);
      } else {
        assert.dom('[data-test-money-given]').doesNotExist();
      }
      assert.dom('[data-test-spend-given]').doesNotExist();
      assert.dom('[data-test-hand-back]').doesNotExist();
    });
  }
});
