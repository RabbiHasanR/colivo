import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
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
    // WHEN  my Home shows
    // THEN  "Money given to you" reads "For groceries · ৳500" and "From the
    //       grocery fund"; Spend › opens Add expense on groceries, paid
    //       from the money given; Hand back › opens Hand over cash on it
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
    assert
      .dom('[data-test-spend-given]')
      .hasAttribute('href', '/expenses?add=groceries&from=given');
    assert
      .dom('[data-test-hand-back]')
      .hasAttribute('href', '/funds?fund=grocery-given&move=hand');
  });

  test("a member's Home shows the home fund money given to them for a bill, to pay it", async function (assert) {
    // GIVEN Rabbi gave me (Maruf, a member) ৳1,500 from the home fund for
    //       the cook's bill, due 31 Dec; no grocery money
    // WHEN  my Home shows
    // THEN  "Money given to you" reads "Cook · ৳1,500" and "From the home
    //       fund · due 31 Dec", with no groceries line; Pay › opens Add
    //       expense on the cook's bill, paid from the money given; Hand
    //       back › opens Hand over cash on it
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
      .hasAttribute(
        'href',
        `/expenses?add=bill&bill=${COOK_BILL_ID}&from=given`,
      );
    assert
      .dom('[data-test-hand-back-bill]')
      .hasAttribute('href', '/funds?fund=home-given&move=hand');
  });

  test('Pay › carries what the money was given for, when that is no bill we owe', async function (assert) {
    // GIVEN Rabbi gave me (Maruf, a member) ৳800 from the home fund for
    //       "Plumber"
    // WHEN  my Home shows
    // THEN  "Money given to you" reads "Plumber · ৳800"; Pay › opens Add
    //       expense on a bill called that, paid from the money given
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund({
        with_shoppers: [shopper(MARUF, '800.00', { given_for: 'Plumber' })],
      }),
    ];

    await render(<template><MoneyGivenCard /></template>);

    assert.dom('[data-test-given-for-bill]').hasText('Plumber · ৳800');
    assert
      .dom('[data-test-pay-given]')
      .hasAttribute('href', '/expenses?add=bill&from=given&name=Plumber');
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
