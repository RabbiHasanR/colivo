import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { owner } from 'colivo-web/tests/helpers/members';
import { COOK_BILL_REF } from 'colivo-web/tests/helpers/bills';
import { HIJAM, MARUF } from 'colivo-web/tests/helpers/entries';
import {
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  inOutApi,
  inOutRow,
  shopper,
} from 'colivo-web/tests/helpers/funds';
import FundInOut from 'colivo-web/components/funds/fund-in-out';
import YouHoldCard from 'colivo-web/components/funds/you-hold-card';

module('Integration | Component | funds/you-hold-card', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("a holder's Home shows the cash they hold, ways to spend and put money in, and the month's in and out", async function (assert) {
    // GIVEN Shusil (a member) keeps the grocery fund and holds ৳140 of it,
    //       running low; this month Maruf put ৳2,000 in, Hijam spent ৳620
    //       and Rabbi ৳740 from it
    // WHEN  Shusil's Home shows
    // THEN  the card reads "Grocery fund · you hold ৳140" and that it runs
    //       low; Give for groceries and + Money put in open Move money on
    //       theirs, I spent from the fund opens Add expense; the in and out
    //       lists the spends and the money put in, as the API orders them;
    //       Details › opens Funds
    worker.use(
      ...fundsApi([
        groceryFund({
          total: '140.00',
          running_low: true,
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
        }),
        homeFund(),
      ]),
      inOutApi([
        inOutRow({
          id: 'hijams',
          occurred_on: '2026-12-10',
          kind: 'spent',
          what: 'Vegetables, eggs',
          who: HIJAM.name,
          amount: '620.00',
        }),
        inOutRow({
          id: 'rabbis',
          kind: 'spent',
          what: 'Fish, dal',
          who: owner.name,
          amount: '740.00',
        }),
        inOutRow(),
      ]),
    );
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    const funds = this.owner.lookup('service:funds');
    funds.show(await funds.list());

    await render(
      <template>
        <YouHoldCard />
        <FundInOut />
      </template>,
    );

    assert.dom('[data-test-you-hold]').includesText('Grocery fund · you hold');
    assert.dom('[data-test-you-hold] [data-test-held]').hasText('৳140');
    assert
      .dom('[data-test-you-hold]')
      .includesText(
        'Running low. You can spend or give out only the cash you hold.',
      );
    assert
      .dom('[data-test-spent-from-fund]')
      .hasAttribute('href', '/expenses?add=groceries&from=grocery');
    assert.deepEqual(
      findAll('[data-test-in-out] tbody tr').map((row) =>
        [...row.querySelectorAll('th, td')].map((cell) =>
          cell.textContent?.trim(),
        ),
      ),
      [
        ['10 Dec', 'Vegetables, eggs', 'Hijam', '−৳620'],
        ['9 Dec', 'Fish, dal', 'Rabbi', '−৳740'],
        ['9 Dec', 'Money put in', 'Maruf', '+৳2,000'],
      ],
    );
    assert.dom('[data-test-fund-details]').hasAttribute('href', '/funds');
    assert
      .dom('[data-test-give-for-groceries]')
      .hasAttribute('href', '/funds?move=give');
    assert
      .dom('[data-test-money-put-in]')
      .hasAttribute('href', '/funds?fund=grocery&move=put');
  });

  const people = [
    // [who is logged in, what the card shows]
    ['Maruf, who holds no fund', MARUF, null],
    ['Shusil, who holds ৳0 of it', SHUSIL, '৳0'],
  ] as const;
  for (const [who, person, held] of people) {
    test(`only a holder sees the card, whatever they hold (${who})`, async function (assert) {
      // GIVEN the grocery fund is held by Rabbi (৳500) and Shusil (৳0)
      // WHEN  ${who} sees Home
      // THEN  ${held ? `the card reads "you hold ${held}"` : 'there is no card'}
      worker.use(
        ...fundsApi([
          groceryFund({
            total: '500.00',
            holders: [holder(owner, '500.00', 'owner'), holder(SHUSIL)],
          }),
          homeFund(),
        ]),
      );
      this.owner.lookup('service:session').me = me('member', {
        id: person.id,
        name: person.name,
      });
      const funds = this.owner.lookup('service:funds');
      funds.show(await funds.list());

      await render(<template><YouHoldCard /></template>);

      if (held) {
        assert.dom('[data-test-you-hold] [data-test-held]').hasText(held);
      } else {
        assert.dom('[data-test-you-hold]').doesNotExist();
      }
    });
  }
  const given = [
    // [the case, the money with shoppers, the line under the cash]
    [
      'given to Maruf',
      [shopper(MARUF)],
      'Plus ৳500 given to Maruf for shopping',
    ],
    [
      'given to Maruf for a bill',
      [shopper(MARUF, '500.00', { bill: COOK_BILL_REF })],
      'Plus ৳500 given to Maruf',
    ],
    [
      'given to Hijam for groceries and to Maruf for curtains',
      [
        shopper(HIJAM, '300.00'),
        shopper(MARUF, '200.00', { given_for: 'Curtains' }),
      ],
      'Plus ৳500 given to Hijam and Maruf',
    ],
    ['all settled', [], null],
  ] as const;
  for (const [name, withShoppers, line] of given) {
    test(`the card says the money given out for shopping (${name})`, async function (assert) {
      // GIVEN Shusil holds ৳140 of the grocery fund; money ${name}
      // WHEN  Shusil sees Home
      // THEN  ${line ? `the card reads "${line}"` : 'the card has no such line'}
      this.owner.lookup('service:session').me = me('member', {
        id: SHUSIL.id,
        name: SHUSIL.name,
      });
      this.owner.lookup('service:funds').shown = [
        groceryFund({
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
          with_shoppers: [...withShoppers],
          with_shoppers_total: line ? '500.00' : '0.00',
        }),
        homeFund(),
      ];

      await render(<template><YouHoldCard /></template>);

      if (line) {
        assert.dom('[data-test-given-out]').hasText(line);
      } else {
        assert.dom('[data-test-given-out]').doesNotExist();
      }
    });
  }
  test("Home's in and out lists the grocery money given this month, settled or with what is left", async function (assert) {
    // GIVEN Shusil holds the grocery fund; this month Rabbi was given money
    //       on 2 Dec and spent ৳1,450, all of it, Maruf on 11 Dec and spent
    //       ৳450, with ৳50 left
    // WHEN  Shusil sees Home
    // THEN  the in and out lists "Given for groceries · spent ৳450" by Maruf
    //       with "৳50 left", and "Given for groceries · spent ৳1,450" by
    //       Rabbi, Settled
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: SHUSIL.name,
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
      }),
      homeFund(),
    ];
    worker.use(
      inOutApi([
        inOutRow({
          id: MARUF.id,
          occurred_on: '2026-12-11',
          kind: 'given',
          who: MARUF.name,
          amount: '450.00',
          left: '50.00',
        }),
        inOutRow({
          id: owner.id,
          occurred_on: '2026-12-02',
          kind: 'given',
          who: owner.name,
          amount: '1450.00',
          left: '0.00',
        }),
      ]),
    );

    await render(<template><FundInOut /></template>);

    assert.deepEqual(
      findAll('[data-test-in-out] tbody tr').map((row) =>
        [...row.querySelectorAll('th, td')].map((cell) =>
          cell.textContent?.trim(),
        ),
      ),
      [
        ['11 Dec', 'Given for groceries · spent ৳450', 'Maruf', '৳50 left'],
        ['2 Dec', 'Given for groceries · spent ৳1,450', 'Rabbi', 'Settled'],
      ],
    );
  });

  test("Home's in and out says what the money was given for", async function (assert) {
    // GIVEN Shusil holds the grocery fund; Maruf was given money of it for
    //       the cook's bill and for groceries, and spent ৳450
    // WHEN  Shusil sees Home
    // THEN  the row says "Given for Cook, groceries · spent ৳450"
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: SHUSIL.name,
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({ holders: [holder(SHUSIL, '140.00')] }),
      homeFund(),
    ];
    const row = inOutRow({
      kind: 'given',
      what: 'Cook, groceries',
      amount: '450.00',
      left: '50.00',
    });
    worker.use(inOutApi([row]));

    await render(<template><FundInOut /></template>);

    assert
      .dom('[data-test-in-out] tbody td')
      .hasText('Given for Cook, groceries · spent ৳450');
  });
});
