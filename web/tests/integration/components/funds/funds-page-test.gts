import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import { COOK_BILL_REF } from 'colivo-web/tests/helpers/bills';
import {
  HIJAM,
  MARUF,
  SHUSIL,
  groceryFund,
  holder,
  homeFund,
  keeper,
  shopper,
} from 'colivo-web/tests/helpers/funds';
import { setupMsw } from 'colivo-web/tests/helpers/msw';
import { owner } from 'colivo-web/tests/helpers/members';
import FundsPage from 'colivo-web/components/funds/funds-page';

/** The text of each element found, on one line. */
const texts = (selector: string) =>
  findAll(selector).map((each) =>
    each.textContent?.trim().replace(/\s+/g, ' '),
  );

/** A fund's card, and one of its parts. */
const card = (kind: string, part = '') =>
  `[data-test-fund-card="${kind}"] ${part}`;

module('Integration | Component | funds/funds-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  hooks.beforeEach(function () {
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
  });

  test('a card per fund shows its cash, what moved this month and everyone who has some of it', async function (assert) {
    // GIVEN the home fund: ৳5,000 in, ৳580 spent and ৳500 refunded this
    //       month; Rabbi (owner) holds ৳3,120, Maruf has ৳800 for a plumber
    //       and ৳0 left for the cook is Hijam's; the grocery fund: ৳6,000 in
    //       and ৳4,280 spent; Shusil (keeper) holds ৳1,220, Maruf has ৳500
    //       for groceries, not spent
    // WHEN  Funds shows
    // THEN  the home fund's card is first: ৳3,920, its three figures, then
    //       Rabbi and Maruf, not Hijam, who has none left; the grocery
    //       fund's has no Refunded
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        total: '1720.00',
        put_in_total: '6000.00',
        spent_total: '4280.00',
        holders: [holder(SHUSIL, '1220.00')],
        with_shoppers: [shopper(MARUF)],
      }),
      homeFund({
        total: '3920.00',
        put_in_total: '5000.00',
        spent_total: '580.00',
        refunded_total: '500.00',
        holders: [holder(owner, '3120.00', 'owner')],
        with_shoppers: [
          shopper(HIJAM, '900.00', {
            bill: COOK_BILL_REF,
            spent: '900.00',
            left: '0.00',
          }),
          shopper(MARUF, '1000.00', {
            given_for: 'Plumber',
            spent: '200.00',
            left: '800.00',
          }),
        ],
      }),
    ];

    await render(<template><FundsPage /></template>);

    assert.deepEqual(texts('[data-test-fund-card] h2'), [
      'Home fund',
      'Grocery fund',
    ]);
    assert.dom(card('home', '[data-test-fund-total]')).hasText('৳3,920');
    assert
      .dom(card('home', '[data-test-fund-moved]'))
      .hasText('In ৳5,000 · Spent ৳580 · Refunded ৳500');
    assert.deepEqual(texts(card('home', 'li')), [
      'Rabbi Hasan owner ৳3,120',
      'Maruf for Plumber ৳800',
    ]);
    assert
      .dom(card('grocery', '[data-test-fund-moved]'))
      .hasText('In ৳6,000 · Spent ৳4,280');
    assert.deepEqual(texts(card('grocery', 'li')), [
      'Shusil fund keeper ৳1,220',
      'Maruf for groceries, not spent ৳500',
    ]);
  });

  test('a card says when a holder is handing cash over, and when the fund runs low', async function (assert) {
    // GIVEN Hijam (keeper) holds ৳140 of the grocery fund, ৳100 of it
    //       handing to Rabbi, waiting; the fund runs low, the home fund
    //       doesn't
    // WHEN  Funds shows
    // THEN  Hijam's row says it is handing to Rabbi; only the grocery fund
    //       says Running low
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        total: '140.00',
        running_low: true,
        holders: [
          {
            ...holder(HIJAM, '140.00'),
            locked: '100.00',
            can_spend: '40.00',
            handing_to: [keeper(owner)],
          },
        ],
      }),
      homeFund(),
    ];

    await render(<template><FundsPage /></template>);

    assert.deepEqual(texts(card('grocery', 'li')), [
      'Hijam Shusil fund keeper · handing ৳100 to Rabbi, waiting ৳140',
    ]);
    assert
      .dom(card('grocery', '[data-test-running-low]'))
      .hasText('Running low');
    assert.dom(card('home', '[data-test-running-low]')).doesNotExist();
  });
});
