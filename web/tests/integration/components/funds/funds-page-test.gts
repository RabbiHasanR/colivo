import { module, test } from 'qunit';
import { click, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { owner } from 'colivo-web/tests/helpers/members';
import { HIJAM, entry } from 'colivo-web/tests/helpers/entries';
import {
  MARUF,
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
  shopper,
} from 'colivo-web/tests/helpers/funds';
import FundsPage from 'colivo-web/components/funds/funds-page';
import YouHoldCard from 'colivo-web/components/funds/you-hold-card';

module('Integration | Component | funds/funds-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("the Grocery fund tab shows the cash, who holds it and the month's money in and out", async function (assert) {
    // GIVEN December: the grocery fund holds ৳140 and is running low (Shusil,
    //       a keeper, holds ৳140; Rabbi, the owner, ৳0); Maruf put ৳2,000
    //       in; Hijam spent ৳620 from it (confirmed) and Rabbi ৳740
    //       (waiting); the home fund is Rabbi's ৳3,120
    // WHEN  the Grocery fund tab shows December
    // THEN  the cards read In the fund ৳140 Running low, Put in this month
    //       ৳2,000 and Spent this month ৳1,360; Who holds the funds lists
    //       each fund's holders, roles and cash with its total; the money
    //       put in is "credited to Maruf"; Rabbi's spend is Waiting
    const putIn = entry({
      id: 'put-in',
      kind: 'fund_in',
      occurred_on: '2026-12-09',
      amount: '2000.00',
      pocket_part: '2000.00',
      fund: 'grocery',
      holder: keeper(SHUSIL),
      note: null,
      status: 'confirmed',
    });
    const hijams = entry({
      id: 'hijams',
      occurred_on: '2026-12-10',
      member: HIJAM,
      amount: '620.00',
      pocket_part: '0.00',
      shared_part: '620.00',
      shared_from: 'held',
      fund: 'grocery',
      note: 'Vegetables, eggs',
      status: 'confirmed',
    });
    const rabbis = entry({
      id: 'rabbis',
      occurred_on: '2026-12-09',
      member: keeper(owner),
      amount: '740.00',
      pocket_part: '0.00',
      shared_part: '740.00',
      shared_from: 'held',
      fund: 'grocery',
      note: 'Fish, dal',
    });
    worker.use(
      ...fundsApi([
        groceryFund({
          total: '140.00',
          running_low: true,
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
          put_in: [putIn],
          put_in_total: '2000.00',
          spent: [hijams, rabbis],
          spent_total: '1360.00',
        }),
        homeFund({
          total: '3120.00',
          holders: [holder(owner, '3120.00', 'owner')],
        }),
      ]),
    );
    this.owner.lookup('service:session').me = me('owner');
    const funds = this.owner.lookup('service:funds');
    funds.show(await funds.list('2026-12-01'), '2026-12-01');

    await render(<template><FundsPage /></template>);

    const cells = (row: string) =>
      findAll(`${row} :is(th, td)`).map((each) => each.textContent?.trim());
    assert
      .dom('[data-test-funds-subtitle]')
      .hasText(
        "Who holds the home's cash · grocery fund ৳140 · home fund ৳3,120",
      );
    assert
      .dom('[data-test-fund-card="in"]')
      .hasText('In the fund ৳140 Running low');
    assert
      .dom('[data-test-fund-card="put-in"]')
      .hasText('Put in this month ৳2,000');
    assert
      .dom('[data-test-fund-card="spent"]')
      .hasText('Spent this month ৳1,360');
    assert.deepEqual(cells('[data-test-put-in="put-in"]'), [
      '9 Dec',
      'Maruf',
      'credited to Maruf',
      '+৳2,000',
    ]);
    assert.dom('[data-test-put-in-total]').hasText('Put in +৳2,000');
    assert.deepEqual(cells('[data-test-spent="hijams"]'), [
      '10 Dec',
      'Vegetables, eggs',
      'Hijam',
      '−৳620',
    ]);
    assert.dom('[data-test-spent="hijams"] [data-test-waiting]').doesNotExist();
    assert
      .dom('[data-test-spent="rabbis"] [data-test-waiting]')
      .hasText('Waiting');
    assert.dom('[data-test-spent-total]').hasText('Spent −৳1,360');
    assert.deepEqual(cells('[data-test-holders="grocery"] tbody tr'), [
      'Rabbi Hasan',
      'Owner',
      '৳0',
      'Shusil',
      'Fund keeper',
      '৳140',
    ]);
    assert.dom('[data-test-holders="grocery"] tfoot').hasText('Total ৳140');
    assert.deepEqual(cells('[data-test-holders="home"] tbody tr'), [
      'Rabbi Hasan',
      'Owner',
      '৳3,120',
    ]);
  });

  const viewers = [
    // [who is logged in, their role, how many Give for groceries they see]
    ['Rabbi, the owner', owner, 'owner', 2],
    ['Shusil, a keeper', SHUSIL, 'member', 2],
    ['Maruf, who holds no fund', MARUF, 'member', 0],
  ] as const;
  for (const [who, person, role, links] of viewers) {
    test(`Give for groceries shows for a grocery fund holder only (${who})`, async function (assert) {
      // GIVEN Rabbi (owner) and Shusil (keeper) hold the grocery fund
      // WHEN  ${who} sees the Grocery fund tab and the "you hold" card
      // THEN  ${links ? 'both have Give for groceries, opening Give money' : 'neither has Give for groceries'}
      worker.use(
        ...fundsApi([
          groceryFund({
            keepers: [keeper(SHUSIL)],
            holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL)],
          }),
          homeFund(),
        ]),
      );
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      this.owner.lookup('service:session').me = me(role, {
        id: person.id,
        name: person.name,
      });
      const funds = this.owner.lookup('service:funds');
      funds.show(await funds.list());

      await render(
        <template>
          <FundsPage />
          <YouHoldCard />
        </template>,
      );

      const found = findAll('[data-test-give-for-groceries]');
      assert.strictEqual(found.length, links);
      for (const link of found) {
        assert.dom(link).hasAttribute('href', '/expenses/give');
      }
    });
  }
  test('my own With shoppers row has Hand back; the others do not', async function (assert) {
    // GIVEN Shusil gave me (Maruf) ৳500 and Hijam ৳300 for groceries
    // WHEN  I see the Grocery fund tab, and press Hand back on my row
    // THEN  only my row has Hand back, and it opens the hand-back dialog
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '700.00')],
        with_shoppers: [shopper(HIJAM, '300.00'), shopper(MARUF)],
        with_shoppers_total: '800.00',
      }),
      homeFund(),
    ];
    await render(<template><FundsPage /></template>);

    assert
      .dom(`[data-test-shopper="${MARUF.id}"] [data-test-hand-back]`)
      .exists();
    assert
      .dom(`[data-test-shopper="${HIJAM.id}"] [data-test-hand-back]`)
      .doesNotExist();
    await click(`[data-test-shopper="${MARUF.id}"] [data-test-hand-back]`);
    assert.dom('[data-test-hand-back-dialog]').exists();
  });
});
