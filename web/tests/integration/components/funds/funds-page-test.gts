import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  settled,
  triggerEvent,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import { COOK_BILL_REF } from 'colivo-web/tests/helpers/bills';
import {
  CORRECTION_ID,
  type Entry,
  decideEntryApi,
  entry,
  fundInEntry,
  giveEntry,
  handoverEntry,
  movesApi,
  movesMonth,
  refundEntry,
  returnEntry,
  saveFundInApi,
  spendableApi,
  spends,
} from 'colivo-web/tests/helpers/entries';
import {
  GROCERY_FUND_ID,
  HIJAM,
  HOME_FUND_ID,
  MARUF,
  SHUSIL,
  fundTotals,
  groceryFund,
  holder,
  homeFund,
  keeper,
  shopper,
  GROCERY_FUND,
  HOME_FUND,
  SOFA,
  SOFA_ID,
  newSofa,
} from 'colivo-web/tests/helpers/funds';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { owner } from 'colivo-web/tests/helpers/members';
import FundsPage from 'colivo-web/components/funds/funds-page';

/** The text of each element found, on one line. */
const texts = (selector: string) =>
  findAll(selector).map((each) =>
    each.textContent?.trim().replace(/\s+/g, ' '),
  );

/** A fund's card, and one of its parts. */
const card = (id: string, part = '') => `[data-test-fund-card="${id}"] ${part}`;

/** The list's rows, each as its cells' text. */
const rows = () =>
  findAll('[data-test-entry]').map((row) =>
    [...row.querySelectorAll('td')].map((cell) =>
      cell.textContent?.trim().replace(/\s+/g, ' '),
    ),
  );

/** The ids of the list's rows. */
const listed = () =>
  findAll('[data-test-entry]').map((row) =>
    row.getAttribute('data-test-entry'),
  );

module('Integration | Component | funds/funds-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  hooks.beforeEach(function () {
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
  });

  test('a card per fund shows its cash, what moved this month and everyone who has some of it', async function (assert) {
    // GIVEN the home fund: Rabbi (owner) holds ৳3,120, Maruf has ৳800 left
    //       for a plumber; the grocery fund: Shusil (keeper) holds ৳1,220,
    //       Maruf has ৳500 for groceries, not spent; the month's moves say
    //       ৳5,000 in, ৳580 spent and ৳500 refunded, and ৳6,000 in and
    //       ৳4,280 spent
    // WHEN  Funds shows
    // THEN  the home fund's card is first: ৳3,920, its three figures, then
    //       Rabbi and Maruf; the grocery fund's says Refunded ৳0
    this.owner.lookup('service:entries').moves = movesMonth({
      totals: [
        fundTotals(GROCERY_FUND_ID, { put_in: '6000.00', spent: '4280.00' }),
        fundTotals(HOME_FUND_ID, {
          put_in: '5000.00',
          spent: '580.00',
          refunded: '500.00',
        }),
      ],
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        total: '1720.00',
        holders: [holder(SHUSIL, '1220.00')],
        with_shoppers: [shopper(MARUF)],
      }),
      homeFund({
        total: '3920.00',
        holders: [holder(owner, '3120.00', 'owner')],
        with_shoppers: [
          shopper(MARUF, '800.00', { given_for: 'Plumber', not_spent: false }),
        ],
      }),
    ];

    await render(<template><FundsPage /></template>);

    assert.deepEqual(texts('[data-test-fund-card] h2'), [
      'Home fund',
      'Grocery fund',
    ]);
    assert.dom(card(HOME_FUND_ID, '[data-test-fund-total]')).hasText('৳3,920');
    assert
      .dom(card(HOME_FUND_ID, '[data-test-fund-moved]'))
      .hasText('In ৳5,000 · Spent ৳580 · Refunded ৳500');
    assert.deepEqual(texts(card(HOME_FUND_ID, 'li')), [
      'Rabbi Hasan owner ৳3,120',
      'Maruf for Plumber ৳800',
    ]);
    assert
      .dom(card(GROCERY_FUND_ID, '[data-test-fund-moved]'))
      .hasText('In ৳6,000 · Spent ৳4,280 · Refunded ৳0');
    assert.deepEqual(texts(card(GROCERY_FUND_ID, 'li')), [
      'Shusil fund keeper ৳1,220',
      'Maruf for groceries, not spent ৳500',
    ]);
  });

  test('money given to me shows above the funds, to spend or hand back', async function (assert) {
    // GIVEN Shusil gave Rabbi (owner) ৳500 of grocery money, none of it
    //       spent
    // WHEN  Rabbi opens Funds
    // THEN  "Money given to you" has it, with Spend › and Hand back ›
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        with_shoppers: [shopper({ id: owner.id, name: owner.name }, '500.00')],
      }),
      homeFund(),
    ];

    await render(<template><FundsPage /></template>);

    assert.dom('[data-test-given-for]').hasText('For groceries · ৳500');
    assert.dom('[data-test-spend-given]').exists();
    assert
      .dom('[data-test-hand-back]')
      .hasAttribute('href', '/funds?fund=grocery-given&move=hand');
  });

  test('a card says when a holder is handing cash over, and when the fund runs low', async function (assert) {
    // GIVEN Hijam (keeper) holds ৳140 of the grocery fund, ৳100 of it
    //       handing to Rabbi, waiting; the fund runs low, the home fund
    //       doesn't
    // WHEN  Funds shows
    // THEN  Hijam's row says ৳40 is free to use and ৳100 waits for Rabbi;
    //       only the grocery fund says Running low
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

    assert.deepEqual(texts(card(GROCERY_FUND_ID, 'li')), [
      'Hijam Shusil fund keeper · ৳40 free to use · ৳100 waiting for Rabbi ৳140',
    ]);
    assert
      .dom(card(GROCERY_FUND_ID, '[data-test-running-low]'))
      .hasText('Running low');
    assert.dom(card(HOME_FUND_ID, '[data-test-running-low]')).doesNotExist();
  });

  test('the list says what each money that moved was, between whom, and where it stands', async function (assert) {
    // GIVEN this month has every kind of money that moves, and groceries, a
    //       bill paid and a return
    // WHEN  Funds shows
    // THEN  each row says when, what, the fund (both, for a move between
    //       funds), from whom, to whom, how much and its status; the expenses and the return aren't listed
    const confirmed = { status: 'confirmed', waiting_for: null } as const;
    const rabbi = keeper(owner);
    const shusil = keeper(SHUSIL);
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];
    this.owner.lookup('service:entries').moves = movesMonth({
      entries: [
        fundInEntry({ id: 'rent', fund: HOME_FUND, paid_for: 'rent' }),
        entry({ id: 'groceries' }),
        fundInEntry({
          id: 'own',
          member: shusil,
          holder: shusil,
          created_by: SHUSIL.name,
          ...confirmed,
        }),
        giveEntry({ id: 'for-groceries', ...confirmed }),
        giveEntry({
          id: 'for-cook',
          amount: '1500.00',
          fund: HOME_FUND,
          bill: COOK_BILL_REF,
          bill_name: 'Cook',
          ...confirmed,
        }),
        handoverEntry({
          id: 'back',
          amount: '80.00',
          shared_from: 'given',
          fund: GROCERY_FUND,
          ...confirmed,
        }),
        handoverEntry({
          id: 'over',
          status: 'rejected',
          reject_reason: 'not_received',
          waiting_for: null,
        }),
        handoverEntry({
          id: 'moved',
          amount: '300.00',
          fund: GROCERY_FUND,
          to_fund: HOME_FUND,
          member: rabbi,
          holder: rabbi,
          created_by: owner.name,
          ...confirmed,
        }),
        entry({ id: 'bill', kind: 'bill' }),
        refundEntry({ id: 'refund', status: 'withdrawn', waiting_for: null }),
        returnEntry({ id: 'return' }),
      ],
    });

    await render(<template><FundsPage /></template>);

    assert.deepEqual(rows(), [
      // [date, what, fund, from, to, amount, status]
      [
        '12 Dec',
        'Rent',
        'Home fund',
        'Maruf',
        'Hijam',
        '৳1,000',
        'Waiting for Hijam',
      ],
      [
        '12 Dec',
        'Put in',
        'Grocery fund',
        'Shusil',
        'Shusil (keeps it)',
        '৳1,000',
        'Confirmed',
      ],
      [
        '12 Dec',
        'Given for groceries',
        'Grocery fund',
        'Hijam',
        'Maruf',
        '৳500',
        'Confirmed',
      ],
      [
        '12 Dec',
        'Given for Cook',
        'Home fund',
        'Hijam',
        'Maruf',
        '৳1,500',
        'Confirmed',
      ],
      [
        '12 Dec',
        'Handed back',
        'Grocery fund',
        'Maruf',
        'Hijam',
        '৳80',
        'Confirmed',
      ],
      [
        '12 Dec',
        'Handed over',
        'Home fund',
        'Maruf',
        'Hijam',
        '৳1,000',
        'Rejected · Money not received',
      ],
      [
        '12 Dec',
        'Moved to the home fund',
        'Grocery fund → Home fund',
        'Rabbi',
        'Rabbi (keeps it)',
        '৳300',
        'Confirmed',
      ],
      [
        '12 Dec',
        'Refund',
        'Home fund',
        'Rabbi',
        'Hijam',
        '৳2,000',
        'Withdrawn',
      ],
    ]);
  });

  test("one of another month that waits is listed, and this month's are listed once", async function (assert) {
    // GIVEN December's give of 12 Dec waits, as do a handover of 28 Nov and
    //       a correction of a payment; December also has a refund of 5 Dec
    // WHEN  Funds shows December
    // THEN  it lists the give once, the refund, then November's handover,
    //       latest first; the correction isn't a row
    const give = giveEntry({ id: 'give' });
    this.owner.lookup('service:entries').moves = movesMonth({
      entries: [give, refundEntry({ id: 'refund', occurred_on: '2026-12-05' })],
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({ waiting: [give] }),
      homeFund({
        waiting: [
          handoverEntry({ id: 'november', occurred_on: '2026-11-28' }),
          fundInEntry({ id: CORRECTION_ID, original_id: 'payment' }),
        ],
      }),
    ];

    await render(<template><FundsPage /></template>);

    assert.deepEqual(listed(), ['give', 'refund', 'november']);
  });

  test("an older month's that waits is listed once the last page is loaded, a later month's at once", async function (assert) {
    // GIVEN Funds shows November, with the page after its give far below what
    //       is on screen; money of October and of December waits
    // WHEN  Rabbi (owner) waits, then presses Show more
    // THEN  first December's is above the give, with no word of October's;
    //       then the next page follows the give, and October's is last
    const give = giveEntry({ id: 'give', occurred_on: '2026-11-20' });
    const refund = refundEntry({ id: 'refund', occurred_on: '2026-11-05' });
    this.owner.lookup('service:funds').shown = [
      homeFund({
        waiting: [
          handoverEntry({ id: 'october', occurred_on: '2026-10-28' }),
          handoverEntry({ id: 'december', occurred_on: '2026-12-02' }),
        ],
      }),
    ];
    worker.use(
      http.get('*/api/v1/entries/moves', ({ request }) => {
        const more = new URL(request.url).searchParams.has('cursor');
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: movesMonth({
            month: '2026-11-01',
            entries: [more ? refund : give],
            next_cursor: more ? null : 'more',
          }),
        });
      }),
    );
    await this.owner.lookup('service:entries').openMoves('2026-11-01');
    await render(
      <template>
        <div class="h-[4000px]"></div>
        <FundsPage @month="2026-11-01" />
      </template>,
    );
    assert.deepEqual(listed(), ['december', 'give']);

    await click('[data-test-show-more]');

    assert.deepEqual(listed(), ['december', 'give', 'refund', 'october']);
  });

  test('what waits for me is at the top with its buttons, and what I sent has Withdraw', async function (assert) {
    // GIVEN Hijam hands me (Rabbi) ৳1,000 of the home fund, and I gave Maruf
    //       ৳500 of grocery money; both wait
    // WHEN  Funds shows, and I press Confirm
    // THEN  the handover was at the top with Confirm and Not received, its
    //       row had none, and the give's row had Withdraw; now nothing is at
    //       the top and the handover's row reads Confirmed
    const handover = handoverEntry({
      id: 'handover',
      member: HIJAM,
      holder: keeper(owner),
      created_by: HIJAM.name,
      waiting_for: keeper(owner),
      can_confirm: true,
    });
    const give = giveEntry({
      id: 'give',
      holder: keeper(owner),
      created_by: owner.name,
      can_withdraw: true,
    });
    const grocery = groceryFund({ waiting: [give] });
    worker.use(
      movesApi(movesMonth({ entries: [handover, give] })),
      decideEntryApi({
        ...handover,
        status: 'confirmed',
        waiting_for: null,
        can_confirm: false,
        funds: [grocery, homeFund()],
      }),
    );
    await this.owner.lookup('service:entries').openMoves();
    this.owner.lookup('service:funds').shown = [
      grocery,
      homeFund({ waiting: [handover] }),
    ];
    await render(<template><FundsPage /></template>);
    assert.deepEqual(texts('[data-test-my-turn]'), [
      'Hijam Shusil hands over ৳1,000 of the home fund Confirm Not received',
    ]);
    assert.dom('[data-test-entry="handover"] button').doesNotExist();
    assert.deepEqual(texts('[data-test-entry="give"] button'), ['Withdraw']);

    await click('[data-test-my-turn] [data-test-confirm-entry]');

    assert.dom('[data-test-my-turn]').doesNotExist();
    assert
      .dom('[data-test-entry="handover"] [data-test-entry-status]')
      .hasText('Confirmed');
  });

  test('the fund and the person filters work together', async function (assert) {
    // GIVEN this month Maruf paid rent into the home fund, Hijam gave him
    //       grocery money, cash moved from the grocery fund to the home
    //       fund, and I (Rabbi) refunded Hijam; he paid rent on the 1st too,
    //       too old for the latest rows
    // WHEN  I choose the home fund, then Maruf
    // THEN  the server is asked for each, and the list has what touched the
    //       home fund; with Maruf, only what he paid or got of it; Person
    //       offers everyone, me, then the month's others A to Z, and Fund
    //       every fund, the home's own last, A to Z
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund(),
      newSofa({ id: 'trip', name: 'Trip' }),
      newSofa(),
    ];
    const rent = fundInEntry({ id: 'rent', fund: HOME_FUND, paid_for: 'rent' });
    const moved = handoverEntry({
      id: 'moved',
      fund: GROCERY_FUND,
      to_fund: HOME_FUND,
      member: keeper(SHUSIL),
    });
    const refund = refundEntry({ id: 'refund', holder: keeper(owner) });
    const older = { ...rent, id: 'older', occurred_on: '2026-12-01' };
    const kept: Record<string, Entry[]> = {
      '': [rent, giveEntry({ id: 'give' }), moved, refund],
      [`?fund=${HOME_FUND_ID}`]: [rent, moved, refund, older],
      [`?fund=${HOME_FUND_ID}&member_id=${MARUF.id}`]: [rent, older],
    };
    worker.use(
      http.get('*/api/v1/entries/moves', ({ request }) =>
        HttpResponse.json({
          success: true,
          message: 'Entries',
          data: movesMonth({
            entries: kept[new URL(request.url).search],
            people: [HIJAM, MARUF, keeper(owner), keeper(SHUSIL)],
          }),
        }),
      ),
    );
    await this.owner.lookup('service:entries').openMoves();
    await render(<template><FundsPage /></template>);
    assert.deepEqual(texts('[data-test-filter-fund] option'), [
      'All funds',
      'Home fund',
      'Grocery fund',
      'New sofa',
      'Trip',
    ]);
    assert.deepEqual(texts('[data-test-filter-person] option'), [
      'Everyone',
      'Me',
      'Hijam Shusil',
      'Maruf',
      'Shusil',
    ]);

    await select('[data-test-filter-fund]', HOME_FUND_ID);
    assert.deepEqual(listed(), ['rent', 'moved', 'refund', 'older']);

    await select('[data-test-filter-person]', MARUF.id);
    assert.deepEqual(listed(), ['rent', 'older']);
  });

  test('the person chosen is still named in a month they have no moves in', async function (assert) {
    // GIVEN Rabbi (owner) chose Maruf in December's moves; November has none
    //       of his
    // WHEN  Funds shows November
    // THEN  Person still reads Maruf, over an empty list
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];
    const entries = this.owner.lookup('service:entries');
    worker.use(movesApi(movesMonth({ people: [MARUF] })));
    await entries.openMoves('2026-12-01');
    await render(<template><FundsPage /></template>);
    await select('[data-test-filter-person]', MARUF.id);
    worker.use(movesApi(movesMonth({ month: '2026-11-01' })));

    await entries.openMoves('2026-11-01');
    await settled();

    assert.dom('[data-test-filter-person]').hasValue(MARUF.id);
    assert.dom('[data-test-filter-person] option:checked').hasText('Maruf');
  });

  test("a filter that can't be read says so and goes back to what is on screen", async function (assert) {
    // GIVEN Funds lists December's rent and money given, and the server then
    //       fails
    // WHEN  Rabbi (owner) chooses the home fund
    // THEN  it says so; All funds is chosen again, over the same rows
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];
    const both = [
      fundInEntry({ id: 'rent', fund: HOME_FUND, paid_for: 'rent' }),
      giveEntry({ id: 'give' }),
    ];
    worker.use(movesApi(movesMonth({ entries: both })));
    await this.owner.lookup('service:entries').openMoves();
    await render(<template><FundsPage /></template>);
    worker.use(
      http.get('*/api/v1/entries/moves', () =>
        HttpResponse.json(
          { success: false, message: 'Failed', errors: ['Failed'] },
          { status: 500 },
        ),
      ),
    );

    await select('[data-test-filter-fund]', HOME_FUND_ID);

    assert
      .dom('[data-test-couldnt-read]')
      .hasText("Couldn't load the money moves. Try again.");
    assert.dom('[data-test-filter-fund]').hasValue('all');
    assert.deepEqual(listed(), ['rent', 'give']);
  });

  const saves = [
    // [the case, the fund chosen, the person chosen, what differs, linked]
    ['the fund chosen lists it', HOME_FUND_ID, '', {}, false],
    ['another fund is chosen', GROCERY_FUND_ID, '', {}, true],
    ['the person chosen leaves it out', GROCERY_FUND_ID, HIJAM.id, {}, false],
    [
      'confirmed in another month',
      GROCERY_FUND_ID,
      '',
      { occurred_on: '2026-11-30' },
      false,
    ],
    [
      'still waiting from another month',
      GROCERY_FUND_ID,
      '',
      {
        occurred_on: '2026-11-30',
        status: 'waiting',
        waiting_for: keeper(owner),
      },
      true,
    ],
  ] as const;
  for (const [what, fund, person, fields, linked] of saves) {
    test(`money saved links to All funds only when All funds lists it and the fund chosen doesn't: ${what}`, async function (assert) {
      // GIVEN Rabbi (owner) has December's Funds open on a fund, for
      //       everyone or for Hijam
      // WHEN  Maruf's ৳1,000 put in the home fund is saved: ${what}
      // THEN  Funds says so, ${linked ? 'with' : 'without'} See it in All funds
      const home = homeFund({ holders: [holder(owner, '0.00', 'owner')] });
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      this.owner.lookup('service:funds').shown = [groceryFund(), home];
      worker.use(
        movesApi(movesMonth({ people: [HIJAM, MARUF] })),
        spendableApi([spends(owner), spends(MARUF)]),
        ...uploadsApi(),
        saveFundInApi(() =>
          fundInEntry({
            id: 'saved',
            fund: HOME_FUND,
            holder: keeper(owner),
            status: 'confirmed',
            waiting_for: null,
            ...fields,
          }),
        ),
      );
      // Closing the form changes the address, and there is none here.
      this.owner.lookup('service:router').transitionTo = (() => {}) as never;
      await this.owner.lookup('service:entries').openMoves();
      await render(<template><FundsPage @move="put" /></template>);
      await select('[data-test-filter-person]', person);
      await select('[data-test-filter-fund]', fund);
      await select('[data-test-who-got-it]', owner.id);
      await fillIn('[data-test-payment-amount]', '1000');
      await triggerEvent('[data-test-payment-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });

      await click('[data-test-save-payment]');

      assert.dom('[data-test-saved]').includesText('৳1,000');
      assert.dom('[data-test-see-in-all]').exists({ count: linked ? 1 : 0 });
    });
  }

  test('a row says who added it, when it was someone else', async function (assert) {
    // GIVEN Rabbi recorded the ৳1,000 Maruf put in; Maruf recorded his own
    // WHEN  Funds shows
    // THEN  only the first says "added by Rabbi", under Maruf
    const from = (id: string) => `[data-test-entry="${id}"] [data-test-from]`;
    const months: Entry[] = [
      fundInEntry({ id: 'recorded', created_by: owner.name }),
      fundInEntry({ id: 'own' }),
    ];
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];
    this.owner.lookup('service:entries').moves = movesMonth({
      entries: months,
    });

    await render(<template><FundsPage /></template>);

    assert.dom(from('recorded')).hasText('Maruf added by Rabbi');
    assert.dom(from('own')).hasText('Maruf');
  });

  test('the funds the home made share one card after the two others, A to Z, with their total', async function (assert) {
    // GIVEN the home made Trip, which Maruf holds ৳1,200.50 of, then New
    //       sofa, which Rabbi (owner) holds ৳3,000 of
    // WHEN  Rabbi opens Funds and chooses New sofa in the list
    // THEN  the home fund and the grocery fund have a card each; Other funds
    //       says ৳4,200.50 and has a line for New sofa, then for Trip; New
    //       sofa's moves are asked for by its id
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund(),
      newSofa({
        id: 'trip',
        name: 'Trip',
        total: '1200.50',
        holders: [holder(MARUF, '1200.50')],
      }),
      newSofa({ total: '3000.00', holders: [holder(owner, '3000.00')] }),
    ];
    const put = fundInEntry({ id: 'put', fund: SOFA });
    const kept: Record<string, Entry[]> = {
      '': [put, giveEntry({ id: 'give' })],
      [`?fund=${SOFA_ID}`]: [put],
    };
    worker.use(
      http.get('*/api/v1/entries/moves', ({ request }) =>
        HttpResponse.json({
          success: true,
          message: 'Entries',
          data: movesMonth({ entries: kept[new URL(request.url).search] }),
        }),
      ),
    );
    await this.owner.lookup('service:entries').openMoves();
    await render(<template><FundsPage /></template>);
    assert.deepEqual(texts('[data-test-fund-card] h2'), [
      'Home fund',
      'Grocery fund',
    ]);
    assert.dom('[data-test-other-funds-total]').hasText('৳4,200.50');
    assert.deepEqual(texts('[data-test-other-funds] summary'), [
      'New sofa · you hold ৳3,000 ৳3,000',
      'Trip · Maruf holds it ৳1,200.50',
    ]);

    await select('[data-test-filter-fund]', SOFA_ID);

    assert.deepEqual(listed(), ['put']);
    assert.dom('[data-test-entry="put"]').includesText('New sofa');
  });

  test('with no fund the home made, there is no Other funds card', async function (assert) {
    // GIVEN the home has only its grocery fund and its home fund
    // WHEN  Funds shows
    // THEN  there is a card for each, and no Other funds
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];

    await render(<template><FundsPage /></template>);

    assert.dom('[data-test-fund-card]').exists({ count: 2 });
    assert.dom('[data-test-other-funds]').doesNotExist();
  });

  test("a new fund's line opens to its month and everyone who has some of it", async function (assert) {
    // GIVEN Maruf keeps New sofa and holds ৳1,000 of it; Hijam was given ৳600
    //       for curtains; ৳1,600 was put in this month
    // WHEN  Funds shows, then I press its line
    // THEN  it is closed at first; open, it has the month's figures, Maruf
    //       and Hijam with what his is for
    this.owner.lookup('service:entries').moves = movesMonth({
      totals: [fundTotals(SOFA_ID, { put_in: '1600.00' })],
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund(),
      newSofa({
        total: '1600.00',
        holders: [holder(MARUF, '1000.00')],
        with_shoppers: [shopper(HIJAM, '600.00', { given_for: 'Curtains' })],
      }),
    ];
    await render(<template><FundsPage /></template>);
    assert.dom(card(SOFA_ID)).doesNotHaveAttribute('open');

    await click(card(SOFA_ID, 'summary'));

    assert.dom(card(SOFA_ID)).hasAttribute('open');
    assert
      .dom(card(SOFA_ID, '[data-test-fund-moved]'))
      .hasText('In ৳1,600 · Spent ৳0 · Refunded ৳0');
    assert.deepEqual(texts(card(SOFA_ID, 'li')), [
      'Maruf fund keeper ৳1,000',
      'Hijam Shusil for Curtains, not spent ৳600',
    ]);
  });

  test("an open line stays open when its fund's cash changes", async function (assert) {
    // GIVEN New sofa's line is open, at ৳0
    // WHEN  a save answers the funds with ৳500 in it
    // THEN  the line says ৳500 and is still open
    const funds = this.owner.lookup('service:funds');
    funds.shown = [groceryFund(), homeFund(), newSofa()];
    await render(<template><FundsPage /></template>);
    await click(card(SOFA_ID, 'summary'));

    funds.shown = [groceryFund(), homeFund(), newSofa({ total: '500.00' })];
    await settled();

    assert.dom(card(SOFA_ID, '[data-test-fund-total]')).hasText('৳500');
    assert.dom(card(SOFA_ID)).hasAttribute('open');
  });

  test('a card says what was spent and moved between funds, one the home made too', async function (assert) {
    // GIVEN in December ৳500 left the home fund for New sofa, whose ৳3,000
    //       came by moves, ৳600 of it spent; nothing was moved in or out of the grocery fund
    // WHEN  Funds shows
    // THEN  the home fund says "Moved out ৳500", New sofa "Moved in ৳3,000"
    //       and "Spent ৳600", and the grocery fund neither
    this.owner.lookup('service:entries').moves = movesMonth({
      totals: [
        fundTotals(GROCERY_FUND_ID, { put_in: '6000.00' }),
        fundTotals(HOME_FUND_ID, { put_in: '5000.00', moved: '-500.00' }),
        fundTotals(SOFA_ID, { moved: '3000.00', spent: '600.00' }),
      ],
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund(),
      newSofa(),
    ];

    await render(<template><FundsPage /></template>);

    assert.deepEqual(texts('[data-test-fund-moved]'), [
      'In ৳5,000 · Spent ৳0 · Refunded ৳0 · Moved out ৳500',
      'In ৳6,000 · Spent ৳0 · Refunded ৳0',
      'In ৳0 · Spent ৳600 · Refunded ৳0 · Moved in ৳3,000',
    ]);
  });
});
