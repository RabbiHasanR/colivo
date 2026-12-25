import { module, test } from 'qunit';
import { click, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { owner, publicMembersApi } from 'colivo-web/tests/helpers/members';
import { HIJAM, MARUF, entry } from 'colivo-web/tests/helpers/entries';
import {
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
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
    // WHEN  Shusil's Home shows, and he presses + Money put in
    // THEN  the card reads "Grocery fund · you hold ৳140" and that it runs
    //       low; I spent from the fund opens Expenses; the in and out lists
    //       the spends and the money put in, latest first; Details › opens
    //       the Funds tab; + Money put in opens its form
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
    const spend = (
      id: string,
      day: string,
      who: { id: string; name: string },
      amount: string,
      note: string,
    ) =>
      entry({
        id,
        occurred_on: day,
        member: who,
        amount,
        pocket_part: '0.00',
        shared_part: amount,
        shared_from: 'held',
        fund: 'grocery',
        note,
        status: 'confirmed',
      });
    worker.use(
      ...fundsApi([
        groceryFund({
          total: '140.00',
          running_low: true,
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
          put_in: [putIn],
          put_in_total: '2000.00',
          spent: [
            spend('hijams', '2026-12-10', HIJAM, '620.00', 'Vegetables, eggs'),
            spend('rabbis', '2026-12-09', keeper(owner), '740.00', 'Fish, dal'),
          ],
          spent_total: '1360.00',
        }),
        homeFund(),
      ]),
      publicMembersApi([owner, SHUSIL]),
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
      .hasAttribute('href', '/expenses?add=groceries&from=grocery_fund');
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
    assert
      .dom('[data-test-fund-details]')
      .hasAttribute('href', '/expenses/funds');
    await click('[data-test-money-put-in]');
    assert.dom('[data-test-fund-in-amount]').exists();
    assert.dom('[data-test-whose-money]').includesText('Rabbi Hasan');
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
      'all settled',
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
    // GIVEN Shusil holds the grocery fund; this month Rabbi was given ৳1,450
    //       on 2 Dec and spent it all, Maruf ৳500 on 11 Dec and spent
    //       ৳450; Hijam still has ৳300 given last month; Hijam spent ৳620
    //       from the fund on 10 Dec
    // WHEN  Shusil sees Home
    // THEN  the in and out lists, latest first, "Given for groceries ·
    //       spent ৳450" by Maruf with "৳50 left", the spend, and "Given for
    //       groceries · spent ৳1,450" by Rabbi, Settled; nothing for Hijam
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: SHUSIL.name,
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
        spent: [
          entry({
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
          }),
        ],
        spent_total: '620.00',
        with_shoppers: [
          shopper(HIJAM, '0.00', { given_on: null, left: '300.00' }),
          shopper(MARUF, '500.00', { spent: '450.00', left: '50.00' }),
          shopper(owner, '1450.00', {
            given_on: '2026-12-02',
            spent: '1450.00',
            left: '0.00',
          }),
        ],
        with_shoppers_total: '350.00',
      }),
      homeFund(),
    ];

    await render(<template><FundInOut /></template>);

    assert.deepEqual(
      findAll('[data-test-in-out] tbody tr').map((row) =>
        [...row.querySelectorAll('th, td')].map((cell) =>
          cell.textContent?.trim(),
        ),
      ),
      [
        ['11 Dec', 'Given for groceries · spent ৳450', 'Maruf', '৳50 left'],
        ['10 Dec', 'Vegetables, eggs', 'Hijam', '−৳620'],
        ['2 Dec', 'Given for groceries · spent ৳1,450', 'Rabbi', 'Settled'],
      ],
    );
  });

  test("Home's in and out names a spend's priced items", async function (assert) {
    // GIVEN Shusil holds the grocery fund; Hijam spent ৳900.50 of it on
    //       Rice, Oil and Chicken
    // WHEN  Shusil sees Home
    // THEN  the in and out's row reads "Rice, Oil, Chicken"
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: SHUSIL.name,
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
        spent: [
          entry({
            id: 'hijams',
            occurred_on: '2026-12-10',
            member: HIJAM,
            amount: '900.50',
            pocket_part: '0.00',
            shared_part: '900.50',
            shared_from: 'held',
            fund: 'grocery',
            note: null,
            lines: [
              { name: 'Rice', price: '300.00' },
              { name: 'Oil', price: '180.50' },
              { name: 'Chicken', price: '420.00' },
            ],
            status: 'confirmed',
          }),
        ],
        spent_total: '900.50',
      }),
      homeFund(),
    ];

    await render(<template><FundInOut /></template>);

    assert
      .dom('[data-test-in-out] tbody tr')
      .includesText('Rice, Oil, Chicken');
  });
});
