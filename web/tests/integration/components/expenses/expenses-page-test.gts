import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  fillIn,
  find,
  findAll,
  render,
  select,
  settled,
  triggerEvent,
  waitFor,
  waitUntil,
} from '@ember/test-helpers';
import { tracked } from '@glimmer/tracking';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  billCategory,
  household,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  COOK,
  COOK_BILL_ID,
  COOK_BILL_REF,
  addBillApi,
  bill,
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { choicesApi } from 'colivo-web/tests/helpers/choices';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { owner } from 'colivo-web/tests/helpers/members';
import {
  ENTRY_ID,
  HIJAM,
  MARUF,
  ME_ID,
  decideEntryApi,
  entriesApi,
  entriesMonth,
  entry,
  spendableApi,
  spends,
  spent,
  summaryApi,
} from 'colivo-web/tests/helpers/entries';
import type { EntriesMonth } from 'colivo-web/tests/helpers/entries';
import ExpensesPage from 'colivo-web/components/expenses/expenses-page';
import { GROCERY_FUND, HOME_FUND, SOFA } from 'colivo-web/tests/helpers/funds';

const RABBI = { id: ME_ID, name: 'Rabbi Hasan' };

/** Rabbi's ৳620 of vegetables from the grocery fund, confirmed. */
const vegetables = entry({
  id: 'vegetables',
  occurred_on: '2026-12-24',
  amount: '620.00',
  pocket_part: '0.00',
  shared_part: '620.00',
  shared_from: 'held',
  fund: GROCERY_FUND,
  member: RABBI,
  created_by: RABBI.name,
  note: 'Vegetables, eggs',
  status: 'confirmed',
});

/** Hijam's ৳1,000 toward the cook's bill, from the home fund, waiting. */
const cook = entry({
  id: 'cook',
  kind: 'bill',
  occurred_on: '2026-12-23',
  amount: '1000.00',
  pocket_part: '0.00',
  shared_part: '1000.00',
  shared_from: 'held',
  fund: HOME_FUND,
  member: HIJAM,
  created_by: HIJAM.name,
  note: null,
  bill_category: COOK,
  bill_name: 'Cook',
});

/** Maruf's ৳360 of bulbs from his pocket, confirmed. */
const bulbs = entry({
  id: 'bulbs',
  kind: 'bill',
  occurred_on: '2026-12-20',
  amount: '360.00',
  pocket_part: '360.00',
  note: 'LED bulbs',
  bill_category: {
    id: household.id,
    name: 'Household',
    bill_class: 'other',
    starting: 'household',
  },
  bill_name: 'LED bulbs',
  status: 'confirmed',
});

/** The rows on screen, by their entry's id. */
const rows = () =>
  findAll('[data-test-entry]').map((row) =>
    row.getAttribute('data-test-entry'),
  );

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

/** What the four cards read, and their notes. */
const cards = () => texts('[data-test-spent] [data-test-stat-value]');
const notes = () => texts('[data-test-spent] [data-test-stat-note]');

/** `entries` as the server sends them, with what `spentOn` gives for the filters. */
const entriesFor = (
  spentOn: (asked: URLSearchParams) => EntriesMonth['spent'],
  entries: EntriesMonth['entries'] = [],
) =>
  http.get('*/api/v1/entries', ({ request }) =>
    HttpResponse.json({
      success: true,
      message: 'Entries',
      data: entriesMonth({
        entries,
        spent: spentOn(new URL(request.url).searchParams),
      }),
    }),
  );

module('Integration | Component | expenses/expenses-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks, summaryApi());

  test("All lists the month's groceries, bills and household things", async function (assert) {
    // GIVEN December has Rabbi's vegetables from the grocery fund, Hijam's
    //       payment toward the cook's bill from the home fund, waiting, and
    //       Maruf's bulbs from his pocket
    // WHEN  Rabbi (owner) sees All
    // THEN  it lists them, latest first, each with its date,
    //       name, type, who paid, where from, amount and status
    worker.use(
      entriesApi(entriesMonth({ entries: [vegetables, cook, bulbs] })),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><ExpensesPage @tab="all" /></template>);

    assert.deepEqual(texts('[data-test-expenses-table] thead th'), [
      'Date',
      'What',
      'Type',
      'Who paid',
      'Paid from',
      'Amount',
      'Status',
    ]);
    assert.deepEqual(
      findAll('[data-test-entry]').map((row) =>
        [...row.querySelectorAll('td')].map((cell) => cell.textContent?.trim()),
      ),
      [
        [
          '24 Dec',
          'Vegetables, eggs',
          'Groceries',
          'Rabbi',
          'Grocery fund',
          '৳620',
          'Confirmed',
        ],
        ['23 Dec', 'Cook', 'Bill', 'Hijam', 'Home fund', '৳1,000', 'Waiting'],
        [
          '20 Dec',
          'LED bulbs',
          'Household',
          'Maruf',
          'Their pocket',
          '৳360',
          'Confirmed',
        ],
      ],
    );
  });

  test('Groceries and Bills and household each list only their own', async function (assert) {
    // GIVEN December has Rabbi's vegetables, Hijam's payment toward the
    //       cook's bill and Maruf's bulbs
    // WHEN  Rabbi opens the Groceries tab, then Bills and household
    // THEN  the first lists the vegetables; the second the cook and the bulbs
    worker.use(
      entriesApi(entriesMonth({ entries: [vegetables, cook, bulbs] })),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><ExpensesPage @tab="groceries" /></template>);
    assert.deepEqual(rows(), ['vegetables']);

    await render(<template><ExpensesPage @tab="bills" /></template>);
    assert.deepEqual(rows(), ['cook', 'bulbs']);
  });

  test('Who paid offers Everyone, Me, then the others, and narrows the rows with Paid from and Status', async function (assert) {
    // GIVEN December has Rabbi's vegetables from the grocery fund and his
    //       fish from his pocket, waiting; Hijam's payment toward the cook's
    //       bill, and Maruf's bulbs
    // WHEN  Rabbi picks Me in Who paid, then Own pocket in Paid from, then
    //       Confirmed in Status
    // THEN  Who paid lists Everyone, Me, Hijam and Maruf; the rows are his
    //       two, then his fish, then none
    const fish = entry({
      id: 'fish',
      member: RABBI,
      created_by: RABBI.name,
      note: 'Fish',
    });
    worker.use(
      entriesApi(entriesMonth({ entries: [vegetables, cook, bulbs, fish] })),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    await render(<template><ExpensesPage @tab="all" /></template>);

    assert.deepEqual(texts('[data-test-filter-member] option'), [
      'Everyone',
      'Me',
      'Hijam Shusil',
      'Maruf',
    ]);
    await fillIn('[data-test-filter-member]', ME_ID);
    assert.deepEqual(rows(), ['vegetables', 'fish']);
    await fillIn('[data-test-filter-source]', 'pocket');
    assert.deepEqual(rows(), ['fish']);
    await fillIn('[data-test-filter-status]', 'confirmed');
    assert.deepEqual(rows(), []);
  });

  test('groceries added for someone else name the buyer and who added them', async function (assert) {
    // GIVEN Hijam added ৳450 of groceries that Maruf bought
    // WHEN  the owner sees Expenses
    // THEN  Who paid says Maruf, added by Hijam
    worker.use(
      entriesApi(
        entriesMonth({ entries: [entry({ created_by: HIJAM.name })] }),
      ),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><ExpensesPage @tab="all" /></template>);

    assert.dom('[data-test-who-paid]').hasText('Maruf added by Hijam');
  });

  test("a row's name is the link to its page; there is no Open", async function (assert) {
    // GIVEN December lists Maruf's ৳450 of groceries and the cook's payment
    // WHEN  Expenses shows the month
    // THEN  each row's name links to the entry's page, and none has Open
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    worker.use(entriesApi(entriesMonth({ entries: [entry(), cook] })));
    this.owner.lookup('service:session').me = me('member');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><ExpensesPage @tab="all" /></template>);

    assert
      .dom(`[data-test-entry="${ENTRY_ID}"] [data-test-entry-link]`)
      .hasText('Potatoes, onions, eggs')
      .hasAttribute('href', `/expenses/entries/${ENTRY_ID}`);
    assert
      .dom('[data-test-entry="cook"] [data-test-entry-link]')
      .hasText('Cook')
      .hasAttribute('href', '/expenses/entries/cook');
    assert.dom('[data-test-open-entry]').doesNotExist();
  });

  test("a bill's row shows its note, unless that is its name", async function (assert) {
    // GIVEN December has a payment toward the cook's bill, noted "December
    //       salary"; Internet paid on the spot, noted "New router"; and
    //       bulbs, which are Household and so named by their note
    // WHEN  All shows
    // THEN  the first two rows show their note under the name; the bulbs'
    //       doesn't say it twice
    const router = entry({
      ...bulbs,
      id: 'internet',
      occurred_on: '2026-12-21',
      note: 'New router',
      bill_category: { ...COOK, name: 'Internet' },
      bill_name: 'Internet',
    });
    const salary = entry({ ...cook, bill: COOK_BILL_REF });
    worker.use(entriesApi(entriesMonth({ entries: [salary, router, bulbs] })));
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><ExpensesPage @tab="all" /></template>);

    assert
      .dom('[data-test-entry="cook"] [data-test-entry-note]')
      .hasText('December salary');
    assert
      .dom('[data-test-entry="internet"] [data-test-entry-note]')
      .hasText('New router');
    assert
      .dom('[data-test-entry="bulbs"] [data-test-entry-note]')
      .doesNotExist();
  });

  test('a row with priced items names them', async function (assert) {
    // GIVEN December lists Maruf's groceries as Rice, Oil and Chicken
    // WHEN  Expenses shows the month
    // THEN  his row reads "Rice, Oil, Chicken"
    const lines = [
      { name: 'Rice', price: '300.00' },
      { name: 'Oil', price: '180.50' },
      { name: 'Chicken', price: '420.00' },
    ];
    worker.use(
      entriesApi(
        entriesMonth({
          entries: [entry({ amount: '900.50', note: null, lines })],
        }),
      ),
    );
    this.owner.lookup('service:session').me = me('member');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><ExpensesPage @tab="all" /></template>);

    assert
      .dom(`[data-test-entry="${ENTRY_ID}"]`)
      .includesText('Rice, Oil, Chicken');
  });

  test("only a rejected or withdrawn expense's amount is struck through", async function (assert) {
    // GIVEN December has a waiting expense, and one confirmed, one rejected
    //       and one withdrawn
    // WHEN  Expenses shows December
    // THEN  only the last two amounts are struck through: they don't count
    const entries = (
      ['waiting', 'confirmed', 'rejected', 'withdrawn'] as const
    ).map((status) => entry({ id: status, status }));
    worker.use(entriesApi(entriesMonth({ entries })));
    this.owner.lookup('service:session').me = me('member');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><ExpensesPage @tab="all" /></template>);

    const struck = (id: string) =>
      texts(`[data-test-entry="${id}"] [data-test-not-counted]`);
    assert.deepEqual(
      entries.map(({ id }) => [id, ...struck(id)]),
      [['waiting'], ['confirmed'], ['rejected', '৳450'], ['withdrawn', '৳450']],
    );
  });

  test('the cards show what was spent and what is still to pay, as the server says', async function (assert) {
    // GIVEN the server says December spent ৳3,200, ৳800 of it on groceries
    //       and ৳2,400 on bills, with ৳5,340 still to pay
    // WHEN  Expenses shows December
    // THEN  the four cards read those amounts
    worker.use(
      entriesApi(),
      summaryApi({
        spent: spent('800.00', '2400.00'),
        to_pay: { total: '5340.00', count: 2 },
      }),
    );
    this.owner.lookup('service:session').me = me('member');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><ExpensesPage @tab="all" /></template>);

    assert.deepEqual(
      findAll('[data-test-spent]').map((card) => [
        card.getAttribute('data-test-spent'),
        card.querySelector('[data-test-stat-value]')?.textContent?.trim(),
      ]),
      [
        ['total', '৳3,200'],
        ['groceries', '৳800'],
        ['bills', '৳2,400'],
        ['to-pay', '৳5,340'],
      ],
    );
  });

  test("with Waiting, Rejected or Withdrawn chosen, the cards add up those amounts and say they aren't counted", async function (assert) {
    // GIVEN the server says December spent ৳620 on vegetables; and that,
    //       waiting, rejected and withdrawn, there are ৳450 of groceries
    //       and ৳360 of bills each
    // WHEN  Rabbi (owner) chooses each status in turn, then Confirmed
    // THEN  the first three cards read ৳810, ৳450 and ৳360, and say why they
    //       aren't counted; with Confirmed they read ৳620, which counts
    const statuses = [
      ['waiting', 'Waiting, not counted yet'],
      ['rejected', 'Rejected, not counted'],
      ['withdrawn', 'Withdrawn, not counted'],
    ] as const;
    worker.use(
      summaryApi({ spent: spent('620.00') }),
      entriesFor((asked) => {
        const status = asked.get('status');
        if (!status) return null;
        return status === 'confirmed'
          ? spent('620.00')
          : spent('450.00', '360.00');
      }),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    await render(<template><ExpensesPage @tab="all" /></template>);

    for (const [status, note] of statuses) {
      await fillIn('[data-test-filter-status]', status);
      assert.deepEqual(cards(), ['৳810', '৳450', '৳360', '৳0'], status);
      assert.deepEqual(notes().slice(0, 3), [note, note, note], status);
    }
    await fillIn('[data-test-filter-status]', 'confirmed');

    assert.deepEqual(cards(), ['৳620', '৳620', '৳0', '৳0']);
    assert.strictEqual(notes()[0], 'Confirmed only');
  });

  test('on To pay, which hides the filters, the cards show the whole month', async function (assert) {
    // GIVEN December spent ৳980, ৳360 of it Maruf's bulbs, and Rabbi (owner)
    //       chose Maruf on All
    // WHEN  he opens To pay
    // THEN  the first three cards read the whole month again
    class Page {
      @tracked tab = 'all';
    }
    const page = new Page();
    worker.use(
      summaryApi({ spent: spent('620.00', '360.00') }),
      entriesFor(
        (asked) => (asked.get('member_id') ? spent('0.00', '360.00') : null),
        [vegetables, bulbs],
      ),
      billsToPayApi(),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    await render(<template><ExpensesPage @tab={{page.tab}} /></template>);
    await fillIn('[data-test-filter-member]', MARUF.id);
    assert.deepEqual(cards(), ['৳360', '৳0', '৳360', '৳0']);

    page.tab = 'to-pay';
    await settled();

    assert.deepEqual(cards(), ['৳980', '৳620', '৳360', '৳0']);
  });

  /** December's first page, of the vegetables; `more` answers the next. */
  const inPages = (more: () => Response | Promise<Response>) =>
    http.get('*/api/v1/entries', ({ request }) =>
      new URL(request.url).searchParams.has('cursor')
        ? more()
        : entriesPage({ entries: [vegetables], next_cursor: 'more' }),
    );
  const entriesPage = (fields: Partial<EntriesMonth>) =>
    HttpResponse.json({
      success: true,
      message: 'Entries',
      data: entriesMonth(fields),
    });

  test('near the end of the list the next page loads by itself, once, and the button goes on the last', async function (assert) {
    // GIVEN December shows Rabbi's vegetables, with a page of Maruf's bulbs
    //       after it, and the end of the list is on screen
    // WHEN  Rabbi (owner) does nothing
    // THEN  the next page is asked for, once; while it reads, the button
    //       says "Loading…" and can't be pressed; then the bulbs show under
    //       the vegetables and the button is gone
    let answer = () => {};
    const ready = new Promise<void>((resolve) => (answer = resolve));
    let asked = 0;
    worker.use(
      inPages(async () => {
        asked += 1;
        await ready;
        return entriesPage({ entries: [bulbs] });
      }),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    void render(<template><ExpensesPage @tab="all" /></template>);

    await waitUntil(() => asked);
    assert.dom('[data-test-show-more]').hasText('Loading…').isDisabled();
    answer();
    await waitUntil(() => rows().length === 2);

    assert.deepEqual(rows(), ['vegetables', 'bulbs']);
    assert.dom('[data-test-show-more]').doesNotExist();
    assert.strictEqual(asked, 1);
  });

  test('far from the end of the list, nothing more is asked for until it is scrolled to', async function (assert) {
    // GIVEN December shows Rabbi's vegetables, with a page of Maruf's bulbs
    //       after it, far below what is on screen
    // WHEN  Rabbi (owner) waits, then scrolls to the end of the list
    // THEN  only then is the next page asked for, and the bulbs show
    let asked = 0;
    worker.use(
      inPages(() => {
        asked += 1;
        return entriesPage({ entries: [bulbs] });
      }),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    await render(
      <template>
        <div class="h-[4000px]"></div>
        <ExpensesPage @tab="all" />
      </template>,
    );

    // Long enough for the browser to say what is on screen.
    await new Promise((resolve) => setTimeout(resolve, 200));
    assert.strictEqual(asked, 0);
    assert.dom('[data-test-show-more]').hasText('Show more').isEnabled();
    find('[data-test-show-more]')!.scrollIntoView();
    await waitUntil(() => rows().length === 2);

    assert.strictEqual(asked, 1);
  });

  test("when the next page can't be read, it says so, keeps the rows and waits for a press", async function (assert) {
    // GIVEN December shows Rabbi's vegetables, with more to come, and the
    //       server fails once
    // WHEN  the end of the list is on screen, then Rabbi (owner) presses
    //       Show more
    // THEN  first it says so, with the vegetables still there, and nothing
    //       more is asked for; then the bulbs show and the words are gone
    let asked = 0;
    worker.use(
      inPages(() => {
        asked += 1;
        if (asked > 1) return entriesPage({ entries: [bulbs] });
        return HttpResponse.json(
          { success: false, message: 'Failed', errors: ['Failed'] },
          { status: 500 },
        );
      }),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    await render(<template><ExpensesPage @tab="all" /></template>);

    await waitFor('[data-test-couldnt-read]');
    assert
      .dom('[data-test-couldnt-read]')
      .hasText("Couldn't load the expenses. Try again.");
    // Long enough for it to ask again, if it did.
    await new Promise((resolve) => setTimeout(resolve, 200));
    assert.strictEqual(asked, 1);
    assert.deepEqual(rows(), ['vegetables']);
    assert.dom('[data-test-show-more]').hasText('Show more').isEnabled();
    await click('[data-test-show-more]');
    assert.deepEqual(rows(), ['vegetables', 'bulbs']);
    assert.dom('[data-test-couldnt-read]').doesNotExist();
  });

  test('the payer chosen is still named in a month they paid nothing in', async function (assert) {
    // GIVEN Rabbi (owner) chose Maruf in December's expenses; he paid none of
    //       November's
    // WHEN  Expenses shows November
    // THEN  Who paid still reads Maruf, over an empty list
    const entries = this.owner.lookup('service:entries');
    this.owner.lookup('service:session').me = me('owner');
    worker.use(entriesApi(), summaryApi({ payers: [MARUF] }));
    await entries.openMonth('2026-12-01');
    await render(<template><ExpensesPage @tab="all" /></template>);
    await fillIn('[data-test-filter-member]', MARUF.id);
    worker.use(
      entriesApi(entriesMonth({ month: '2026-11-01' })),
      summaryApi({ month: '2026-11-01' }),
    );

    await entries.openMonth('2026-11-01');
    await settled();

    assert.dom('[data-test-filter-member]').hasValue(MARUF.id);
    assert.dom('[data-test-filter-member] option:checked').hasText('Maruf');
  });

  test('Paid from offers the funds that paid in the month, and the one chosen stays in another', async function (assert) {
    // GIVEN the grocery fund and New sofa paid some of December's expenses,
    //       and only the home fund some of November's
    // WHEN  Rabbi (owner) chooses New sofa, and Expenses then shows November
    // THEN  Paid from offered December's two; the rows are asked for by the
    //       fund; in November it offers the home fund, and New sofa, still
    //       chosen
    const asked: Array<string | null> = [];
    const entries = this.owner.lookup('service:entries');
    this.owner.lookup('service:session').me = me('owner');
    worker.use(entriesApi(), summaryApi({ funds: [GROCERY_FUND, SOFA] }));
    await entries.openMonth('2026-12-01');
    await render(<template><ExpensesPage @tab="all" /></template>);
    assert.deepEqual(texts('[data-test-filter-source] option'), [
      'Any source',
      'Own pocket',
      'Money given',
      'Grocery fund',
      'New sofa',
    ]);
    worker.use(
      http.get('*/api/v1/entries', ({ request }) => {
        const { searchParams } = new URL(request.url);
        asked.push(searchParams.get('fund'), searchParams.get('source'));
        return undefined;
      }),
    );

    await fillIn('[data-test-filter-source]', SOFA.id);
    assert.deepEqual(asked, [SOFA.id, null]);
    worker.use(
      entriesApi(entriesMonth({ month: '2026-11-01' })),
      summaryApi({ month: '2026-11-01', funds: [HOME_FUND] }),
    );
    await entries.openMonth('2026-11-01');
    await settled();

    assert.deepEqual(texts('[data-test-filter-source] option'), [
      'Any source',
      'Own pocket',
      'Money given',
      'Home fund',
      'New sofa',
    ]);
    assert.dom('[data-test-filter-source] option:checked').hasText('New sofa');
  });

  test("a filter that can't be read says so and goes back to what is on screen", async function (assert) {
    // GIVEN December shows Rabbi's vegetables, and the server then fails
    // WHEN  Rabbi (owner) chooses Me in Who paid
    // THEN  it says so; Who paid reads Everyone again, over the same rows
    worker.use(entriesApi(entriesMonth({ entries: [vegetables] })));
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    await render(<template><ExpensesPage @tab="all" /></template>);
    worker.use(
      http.get('*/api/v1/entries', () =>
        HttpResponse.json(
          { success: false, message: 'Failed', errors: ['Failed'] },
          { status: 500 },
        ),
      ),
    );

    await fillIn('[data-test-filter-member]', ME_ID);

    assert
      .dom('[data-test-couldnt-read]')
      .hasText("Couldn't load the expenses. Try again.");
    assert.dom('[data-test-filter-member]').hasValue('');
    assert.deepEqual(rows(), ['vegetables']);
  });

  test('with Waiting chosen, a row confirmed leaves the list', async function (assert) {
    // GIVEN Rabbi (owner) chose Waiting; December has Hijam's payment toward
    //       the cook's bill, which he may confirm
    // WHEN  he presses its Confirm
    // THEN  it is no longer listed: it doesn't wait any more
    const waits = { ...cook, can_confirm: true };
    worker.use(
      entriesApi(entriesMonth({ entries: [waits] })),
      decideEntryApi({ ...cook, status: 'confirmed' }),
      billsToPayApi(),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    await render(<template><ExpensesPage @tab="all" /></template>);
    await fillIn('[data-test-filter-status]', 'waiting');
    assert.deepEqual(rows(), ['cook']);

    await click('[data-test-confirm-entry="cook"]');

    assert.deepEqual(rows(), []);
  });

  for (const [what, tab, member, occurred_on] of [
    ['the tab lists it', 'bills', '', '2026-12-12'],
    ['a filter leaves it out', 'groceries', HIJAM.id, '2026-12-12'],
    ['it is of another month', 'groceries', '', '2026-11-30'],
  ] as const) {
    test(`a saved expense has no link to All when ${what}`, async function (assert) {
      // GIVEN December is on screen, on Groceries or on Bills and household,
      //       for everyone or for Hijam only
      // WHEN  Rabbi (owner) saves ৳360 of LED bulbs, on 12 Dec or 30 Nov
      // THEN  the page says it is saved, with no link to All: it is on
      //       screen, or All doesn't list it
      worker.use(
        ...uploadsApi(),
        choicesApi(),
        spendableApi([spends(owner)]),
        entriesApi(),
        payBillApi(({ id }) => ({ ...bulbs, id, occurred_on })),
      );
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      this.owner.lookup('service:router').transitionTo = (() => {}) as never;
      const entries = this.owner.lookup('service:entries');
      await entries.openMonth(undefined, tab);
      await entries.filterBy('member', member);
      await render(
        <template><ExpensesPage @tab={{tab}} @add="household" /></template>,
      );
      await fillIn('[data-test-expense-note]', 'LED bulbs');
      await fillIn('[data-test-expense-amount]', '360');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });

      await click('[data-test-save-expense]');

      assert.dom('[data-test-saved]').hasText('LED bulbs ৳360 is saved.');
    });
  }

  test("a bill paid is said to be saved when the bills to pay can't be read again", async function (assert) {
    // GIVEN Rabbi (owner) has To pay open on the cook's bill, and fills in
    //       its payment; the bills to pay can't be read from then on
    // WHEN  he saves, then presses Try again once they can be read
    // THEN  the page says it is saved, and To pay that it couldn't load, not
    //       the cook's bill as if unpaid; then it lists what is left, nothing
    worker.use(
      ...uploadsApi(),
      choicesApi(),
      spendableApi([spends(owner)]),
      entriesApi(),
      billsToPayApi(billsToPay({ lines: [toPayLine()], total: '2500.00' })),
      payBillApi(({ id }) => {
        worker.use(
          http.get('*/api/v1/bills/to-pay', () =>
            HttpResponse.json(
              { success: false, message: 'Failed', errors: ['Failed'] },
              { status: 500 },
            ),
          ),
        );
        return { ...cook, id, amount: '2500.00', status: 'confirmed' };
      }),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    this.owner.lookup('service:router').transitionTo = (() => {}) as never;
    await this.owner.lookup('service:entries').openMonth(undefined, 'to-pay');
    await render(
      <template>
        <ExpensesPage @tab="to-pay" @add="bill" @bill={{COOK_BILL_ID}} />
      </template>,
    );
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    await click('[data-test-save-expense]');

    assert.dom('[data-test-saved]').includesText('Cook ৳2,500 is saved.');
    assert.dom('[data-test-load-error] h2').hasText('To pay');
    assert.dom('[data-test-to-pay-line]').doesNotExist();
    worker.use(billsToPayApi());
    await click('[data-test-try-again]');
    assert.dom('[data-test-load-error]').doesNotExist();
    assert.dom('[data-test-to-pay-total]').includesText('৳0');
  });

  test("a bill added is said to be on To pay when the bills to pay can't be read again", async function (assert) {
    // GIVEN Rabbi (owner) has To pay open and fills in ৳2,500 for Cook, not
    //       paid yet; the bills to pay can't be read from then on
    // WHEN  he saves
    // THEN  the page says it is on To pay, whose list says it couldn't load,
    //       and the form shows no error
    worker.use(
      choicesApi([billCategory()]),
      spendableApi([spends(owner)]),
      entriesApi(),
      billsToPayApi(),
      addBillApi(({ id }) => {
        worker.use(
          http.get('*/api/v1/bills/to-pay', () =>
            HttpResponse.json(
              { success: false, message: 'Failed', errors: ['Failed'] },
              { status: 500 },
            ),
          ),
        );
        return bill({ id });
      }),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    this.owner.lookup('service:router').transitionTo = (() => {}) as never;
    await this.owner.lookup('service:entries').openMonth(undefined, 'to-pay');
    await render(
      <template><ExpensesPage @tab="to-pay" @add="bill" /></template>,
    );
    await select('[data-test-expense-bill]', COOK.id);
    await click('[data-test-expense-paid="no"] input');
    await fillIn('[data-test-expense-amount]', '2500');

    await click('[data-test-save-expense]');

    assert.dom('[data-test-saved]').hasText('Cook ৳2,500 is on To pay.');
    assert.dom('[data-test-load-error] h2').hasText('To pay');
    assert.dom('[data-test-expense-error]').doesNotExist();
  });
});
