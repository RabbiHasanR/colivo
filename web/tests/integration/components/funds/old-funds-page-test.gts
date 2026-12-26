import { module, test } from 'qunit';
import { click, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { owner } from 'colivo-web/tests/helpers/members';
import {
  type Entry,
  HIJAM,
  decideEntryApi,
  entriesMonth,
  entry,
} from 'colivo-web/tests/helpers/entries';
import { requestLog } from 'colivo-web/tests/helpers/requests';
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
import { COOK_BILL_REF } from 'colivo-web/tests/helpers/bills';
import FundsPage from 'colivo-web/components/funds/old-funds-page';
import YouHoldCard from 'colivo-web/components/funds/you-hold-card';

module('Integration | Component | funds/old-funds-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("the Funds tab shows the cash, who holds it and the month's money in and out", async function (assert) {
    // GIVEN December: the grocery fund holds ৳140 and is running low (Shusil,
    //       a keeper, holds ৳140; Rabbi, the owner, ৳0); Maruf put ৳2,000
    //       in; Hijam spent ৳620 from it (confirmed) and Rabbi ৳740
    //       (waiting); the home fund is Rabbi's ৳3,120
    // WHEN  the Funds tab shows December
    // THEN  the cards read Grocery fund ৳140 Running low, Put in this month
    //       ৳2,000 and Spent this month ৳1,360; Who holds the funds lists
    //       each fund's holders, roles and cash with its total; the money
    //       put in is "credited to Maruf" and says Shusil added it, and
    //       when; Rabbi's spend is Waiting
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
      created_by: 'Shusil',
      created_by_role: 'member',
      created_at: '2026-12-10T04:30:00Z',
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
          held: '140.00',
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
      findAll(`${row} :is(th, td)`).map((each) =>
        each.textContent?.trim().replace(/\s+/g, ' '),
      );
    assert
      .dom('[data-test-funds-subtitle]')
      .hasText(
        "Who holds the home's cash · grocery fund ৳140 · home fund ৳3,120",
      );
    assert
      .dom('[data-test-fund-card="in"]')
      .hasText('Grocery fund ৳140 Running low');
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
      'Shusil · Member 10 Dec, 10:30 am',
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

  for (const { name, holders, total, value, note } of [
    {
      name: 'who holds it',
      holders: [
        holder(owner, '200.00', 'owner'),
        holder(MARUF, '100.00'),
        holder(SHUSIL, '0.00'),
      ],
      total: '300.00',
      value: '৳300',
      note: 'Rabbi ৳200 · Maruf ৳100',
    },
    {
      name: 'no payments yet',
      holders: [holder(owner, '0.00', 'owner')],
      total: '0.00',
      value: '৳0',
      note: 'No payments yet',
    },
  ]) {
    test(`the Funds tab's Home fund card shows its total and ${name}`, async function (assert) {
      // GIVEN the home fund holds ${value}: ${note}
      // WHEN  the Funds tab is shown
      // THEN  its Home fund card reads ${value} with "${note}" (B56)
      worker.use(...fundsApi([groceryFund(), homeFund({ total, holders })]));
      this.owner.lookup('service:session').me = me('owner');
      const funds = this.owner.lookup('service:funds');
      funds.show(await funds.list('2026-12-01'), '2026-12-01');

      await render(<template><FundsPage /></template>);

      assert
        .dom('[data-test-fund-card="home"] [data-test-stat-value]')
        .hasText(value);
      assert
        .dom('[data-test-fund-card="home"] [data-test-stat-note]')
        .hasText(note);
    });
  }

  test('the Funds tab shows the grocery money with shoppers', async function (assert) {
    // GIVEN Shusil (a keeper) holds ৳140, running low; given for groceries:
    //       Hijam ৳500 on 10 Dec, ৳420 spent (waiting) and handing the ৳80
    //       left back; Maruf ৳500 on 11 Dec, not spent; Rabbi ৳1,450 on
    //       2 Dec, all spent
    // WHEN  the Funds tab shows December
    // THEN  Grocery fund reads ৳140 and With shoppers "৳580 Hijam and
    //       Maruf"; Who holds the funds adds Hijam's ৳80 and Maruf's ৳500,
    //       "not spent", for a total of ৳720; With shoppers lists each
    //       shopper's given, spent and left, or Settled
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        total: '720.00',
        held: '140.00',
        running_low: true,
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
        with_shoppers: [
          shopper(HIJAM, '500.00', {
            given_on: '2026-12-10',
            spent: '420.00',
            spent_waiting: true,
            left: '80.00',
            handing_back: '80.00',
            can_spend: '0.00',
          }),
          shopper(MARUF),
          shopper(owner, '1450.00', {
            given_on: '2026-12-02',
            spent: '1450.00',
            left: '0.00',
            can_spend: '0.00',
          }),
        ],
        with_shoppers_total: '580.00',
      }),
      homeFund(),
    ];
    await render(<template><FundsPage /></template>);

    const cells = (row: string) =>
      findAll(`${row} :is(th, td)`).map((each) => each.textContent?.trim());
    const shopperRow = (id: string) =>
      [
        `[data-test-shopper="${id}"] [data-test-shopper-given]`,
        `[data-test-shopper="${id}"] [data-test-shopper-spent]`,
        `[data-test-shopper="${id}"] [data-test-shopper-left]`,
      ].map((cell) => findAll(cell)[0]?.textContent?.trim());
    assert
      .dom('[data-test-fund-card="in"]')
      .hasText('Grocery fund ৳140 Running low');
    assert
      .dom('[data-test-fund-card="with-shoppers"]')
      .hasText('With shoppers ৳580 Hijam and Maruf');
    assert.deepEqual(cells('[data-test-holders="grocery"] tbody tr'), [
      'Rabbi Hasan',
      'Owner',
      '৳0',
      'Shusil',
      'Fund keeper',
      '৳140',
      'Hijam Shusil',
      'Given for groceries',
      '৳80',
      'Maruf',
      'Given for groceries, not spent',
      '৳500',
    ]);
    assert.dom('[data-test-holders="grocery"] tfoot').hasText('Total ৳720');
    assert.deepEqual(shopperRow(HIJAM.id), [
      '৳500 · 10 Dec',
      '৳420 (waiting)',
      '৳80',
    ]);
    assert
      .dom(`[data-test-shopper="${HIJAM.id}"] [data-test-handing-back]`)
      .hasText('৳80 handing back · waiting');
    assert.deepEqual(shopperRow(MARUF.id), ['৳500 · 11 Dec', '৳0', '৳500']);
    assert.deepEqual(shopperRow(owner.id), [
      '৳1,450 · 2 Dec',
      '৳1,450',
      'Settled',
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
      // WHEN  ${who} sees the Funds tab and the "you hold" card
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
  const handers = [
    // [who is logged in, the funds, whether they see Hand over cash]
    [
      'Shusil, a grocery fund keeper',
      SHUSIL,
      [groceryFund({ holders: [holder(SHUSIL, '140.00')] }), homeFund()],
      true,
    ],
    [
      'Maruf, a home fund keeper',
      MARUF,
      [groceryFund(), homeFund({ holders: [holder(MARUF, '300.00')] })],
      true,
    ],
    [
      'Maruf, who holds no fund',
      MARUF,
      [groceryFund({ holders: [holder(SHUSIL, '140.00')] }), homeFund()],
      false,
    ],
  ] as const;
  for (const [who, person, shown, sees] of handers) {
    test(`Hand over cash shows for a holder of either fund only (${who})`, async function (assert) {
      // GIVEN ${who}
      // WHEN  they see the Funds tab
      // THEN  ${sees ? 'Hand over cash opens Hand over cash' : 'there is no Hand over cash'}
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      this.owner.lookup('service:session').me = me('member', {
        id: person.id,
        name: person.name,
      });
      this.owner.lookup('service:funds').shown = [...shown];

      await render(<template><FundsPage /></template>);

      if (sees) {
        assert
          .dom('[data-test-hand-over-cash]')
          .hasAttribute('href', '/expenses/handover');
      } else {
        assert.dom('[data-test-hand-over-cash]').doesNotExist();
      }
    });
  }

  test('who holds the home fund names the bill its money with a member is for', async function (assert) {
    // GIVEN Rabbi gave Maruf ৳1,500 from the home fund for the cook's bill,
    //       not spent yet
    // WHEN  the Funds tab shows
    // THEN  the home fund's Maruf row reads "Given for Cook, not spent" and
    //       ৳1,500
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund({
        holders: [holder(owner, '0.00', 'owner')],
        with_shoppers: [shopper(MARUF, '1500.00', { bill: COOK_BILL_REF })],
      }),
    ];
    await render(<template><FundsPage /></template>);

    assert.deepEqual(
      findAll('[data-test-holders="home"] tbody tr').map((row) =>
        [...row.querySelectorAll('th, td')].map((cell) =>
          cell.textContent?.trim(),
        ),
      ),
      [
        ['Rabbi Hasan', 'Owner', '৳0'],
        ['Maruf', 'Given for Cook, not spent', '৳1,500'],
      ],
    );
  });

  test("a holder's row says who their waiting handover goes to", async function (assert) {
    // GIVEN Hijam Shusil holds ৳1,000, all of it handing to Rabbi, waiting
    // WHEN  I see the Funds tab
    // THEN  Hijam's row reads "Fund keeper · handing ৳1,000 to Rabbi, waiting"
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        holders: [
          holder(owner, '0.00', 'owner'),
          {
            ...holder(HIJAM, '1000.00'),
            locked: '1000.00',
            can_spend: '0.00',
            handing_to: [{ id: owner.id, name: owner.name }],
          },
        ],
      }),
      homeFund(),
    ];

    await render(<template><FundsPage /></template>);

    assert
      .dom(`[data-test-holder="${HIJAM.id}"] [data-test-holder-role]`)
      .hasText('Fund keeper · handing ৳1,000 to Rabbi, waiting');
  });

  test('my own With shoppers row has Hand back; the others do not', async function (assert) {
    // GIVEN Shusil gave me (Maruf) ৳500 and Hijam ৳300 for groceries
    // WHEN  I see the Funds tab, and press Hand back on my row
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

  test('a spend of priced items names them', async function (assert) {
    // GIVEN Hijam spent ৳900.50 of the grocery fund on Rice, Oil and Chicken
    // WHEN  the Funds tab shows December
    // THEN  the spend's row reads "Rice, Oil, Chicken"
    worker.use(
      ...fundsApi([
        groceryFund({
          holders: [holder(owner, '0.00', 'owner')],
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
      ]),
    );
    this.owner.lookup('service:session').me = me('owner');
    const funds = this.owner.lookup('service:funds');
    funds.show(await funds.list('2026-12-01'), '2026-12-01');

    await render(<template><FundsPage /></template>);

    assert.dom('[data-test-spent="hijams"]').includesText('Rice, Oil, Chicken');
  });

  test('money put in says whose turn it is, with the buttons of whoever may use them', async function (assert) {
    // GIVEN three of ৳1,000 wait: Hijam's money, which I recorded and may
    //       withdraw; mine, waiting for me; and Rabbi's, waiting for Shusil,
    //       which isn't mine to decide
    // WHEN  I (Maruf) see the Funds tab
    // THEN  they read "Waiting for Hijam" with Withdraw, "Waiting for you"
    //       with Confirm and Reject, and "Waiting for Shusil" with nothing
    const putIn = (fields: Partial<Entry>) =>
      entry({
        kind: 'fund_in',
        amount: '1000.00',
        pocket_part: '1000.00',
        fund: 'grocery',
        holder: keeper(SHUSIL),
        note: null,
        ...fields,
      });
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        put_in: [
          putIn({
            id: 'hijams',
            member: HIJAM,
            created_by: 'Maruf',
            waiting_for: HIJAM,
            can_withdraw: true,
          }),
          putIn({
            id: 'mine',
            waiting_for: keeper(MARUF),
            created_by: 'Shusil',
            can_confirm: true,
          }),
          putIn({
            id: 'rabbis',
            member: keeper(owner),
            created_by: 'Rabbi Hasan',
            waiting_for: keeper(SHUSIL),
          }),
        ],
      }),
      homeFund(),
    ];

    await render(<template><FundsPage /></template>);

    const row = (id: string) => `[data-test-put-in="${id}"]`;
    assert
      .dom(`${row('hijams')} [data-test-waiting]`)
      .hasText('Waiting for Hijam');
    assert.dom(`${row('hijams')} [data-test-withdraw-entry]`).exists();
    assert.dom(`${row('mine')} [data-test-waiting]`).hasText('Waiting for you');
    assert.dom(`${row('mine')} [data-test-confirm-entry]`).hasText('Confirm');
    assert.dom(`${row('mine')} [data-test-reject-entry]`).hasText('Reject');
    assert
      .dom(`${row('rabbis')} [data-test-waiting]`)
      .hasText('Waiting for Shusil');
    assert.dom(`${row('rabbis')} button`).doesNotExist();
  });

  test('lists the money given and handed over still waiting; Withdraw takes its row away', async function (assert) {
    // GIVEN Shusil gave Maruf ৳500 for groceries, and Hijam hands her
    //       ৳1,000 of the home fund; both wait
    // WHEN  Shusil sees the Funds tab, and withdraws the ৳500
    // THEN  Waiting to be confirmed lists the give, "Waiting for Maruf" with
    //       Withdraw, and the handover, "Waiting for you" with Confirm and
    //       Not received; one withdraw is sent with no read, and only the
    //       handover is left
    const give = entry({
      id: 'give',
      kind: 'give',
      amount: '500.00',
      fund: 'grocery',
      shared_from: 'held',
      holder: keeper(SHUSIL),
      note: null,
      waiting_for: MARUF,
      can_withdraw: true,
    });
    const handover = entry({
      id: 'handover',
      kind: 'handover',
      amount: '1000.00',
      fund: 'home',
      shared_from: 'held',
      member: HIJAM,
      holder: keeper(SHUSIL),
      note: null,
      waiting_for: keeper(SHUSIL),
      can_confirm: true,
    });
    const home = homeFund({ waiting: [handover] });
    const log = requestLog();
    worker.use(
      log.handler,
      decideEntryApi({
        ...give,
        status: 'withdrawn',
        funds: [groceryFund(), home],
        spendable_by: [],
      }),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: SHUSIL.name,
    });
    this.owner.lookup('service:entries').month = entriesMonth();
    this.owner.lookup('service:funds').shown = [
      groceryFund({ waiting: [give] }),
      home,
    ];
    await render(<template><FundsPage /></template>);

    const row = (id: string) => `[data-test-waiting-move="${id}"]`;
    assert
      .dom('[data-test-waiting-moves] h2')
      .hasText('Waiting to be confirmed');
    assert
      .dom(row('give'))
      .hasText(
        'Shusil gave Maruf ৳500 for groceries Waiting for Maruf Withdraw',
      );
    assert
      .dom(row('handover'))
      .hasText(
        'Hijam Shusil hands over ৳1,000 of the home fund Waiting for you Confirm Not received',
      );
    await click('[data-test-withdraw-entry="give"]');

    assert.deepEqual(await log.sent(), ['POST entries/give/withdraw']);
    assert.dom(row('give')).doesNotExist();
    assert.dom(row('handover')).exists();
  });

  test('with no money given or handed over waiting, there is no Waiting to be confirmed card', async function (assert) {
    // GIVEN no give or handover waits
    // WHEN  I see the Funds tab
    // THEN  there is no Waiting to be confirmed card
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];

    await render(<template><FundsPage /></template>);

    assert.dom('[data-test-fund-card="in"]').exists();
    assert.dom('[data-test-waiting-moves]').doesNotExist();
  });

  test("Money put in lists each fund's money in, saying what for and how", async function (assert) {
    // GIVEN December: Maruf put ৳2,000 in the grocery fund by bKash, and
    //       paid ৳3,887.50 of rent into the home fund by bKash
    // WHEN  the Funds tab shows December
    // THEN  Money put in lists the grocery fund's money as "bKash ·
    //       credited to Maruf", then the home fund's as "Rent · bKash ·
    //       credited to Maruf", each fund with its own total
    const groceryMoney = entry({
      id: 'grocery-money',
      kind: 'fund_in',
      occurred_on: '2026-12-09',
      amount: '2000.00',
      fund: 'grocery',
      method: 'bkash',
      status: 'confirmed',
    });
    const rent = entry({
      id: 'rent',
      kind: 'fund_in',
      occurred_on: '2026-12-12',
      amount: '3887.50',
      fund: 'home',
      paid_for: 'rent',
      method: 'bkash',
      status: 'confirmed',
    });
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:funds').shown = [
      groceryFund({ put_in: [groceryMoney], put_in_total: '2000.00' }),
      homeFund({ put_in: [rent], put_in_total: '3887.50' }),
    ];

    await render(<template><FundsPage /></template>);

    assert
      .dom('[data-test-put-in="grocery-money"] [data-test-put-in-how]')
      .hasText('bKash · credited to Maruf');
    assert.dom('[data-test-put-in-total="grocery"]').hasText('Put in +৳2,000');
    assert
      .dom('[data-test-put-in="rent"] [data-test-put-in-how]')
      .hasText('Rent · bKash · credited to Maruf');
    assert.dom('[data-test-put-in-total="home"]').hasText('Put in +৳3,887.50');
  });
});
