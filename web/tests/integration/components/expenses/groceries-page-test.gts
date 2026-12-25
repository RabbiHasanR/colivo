import { module, test } from 'qunit';
import { fillIn, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  ENTRY_ID,
  ME_ID,
  entriesApi,
  entriesMonth,
  entry,
  spent,
} from 'colivo-web/tests/helpers/entries';
import GroceriesPage from 'colivo-web/components/expenses/groceries-page';

module('Integration | Component | expenses/groceries-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("the table lists the month's groceries and its total", async function (assert) {
    // GIVEN October: my ৳1,240 of rice, oil and chicken on 12 Oct,
    //       confirmed, and Maruf's ৳450 waiting; ৳10,430 confirmed in all
    // WHEN  the owner sees Expenses' Groceries
    // THEN  the columns are Date, Items, Bought by, Added by, Paid from,
    //       Amount and Status;
    //       each row reads as the design does; the total is "October total
    //       ৳10,430"
    const mine = entry({
      id: 'mine',
      member: { id: ME_ID, name: 'Rabbi Hasan' },
      occurred_on: '2026-10-12',
      amount: '1240.00',
      pocket_part: '1240.00',
      note: 'Rice, oil, chicken',
      status: 'confirmed',
      created_by: 'Rabbi Hasan',
    });
    const marufs = entry({ id: 'marufs', occurred_on: '2026-10-12' });
    worker.use(
      entriesApi(
        entriesMonth({
          month: '2026-10-01',
          months: ['2026-10-01'],
          entries: [mine, marufs],
          spent: spent('10430.00'),
        }),
      ),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><GroceriesPage /></template>);

    const texts = (selector: string) =>
      findAll(selector).map((each) => each.textContent?.trim());
    assert.deepEqual(
      texts('[data-test-groceries-table] thead th').slice(0, 7),
      [
        'Date',
        'Items',
        'Bought by',
        'Added by',
        'Paid from',
        'Amount',
        'Status',
      ],
    );
    assert.deepEqual(texts('[data-test-entry="mine"] td').slice(0, 7), [
      '12 Oct',
      'Rice, oil, chicken',
      'Rabbi',
      'Rabbi',
      'My pocket',
      '৳1,240',
      'Confirmed',
    ]);
    assert.deepEqual(texts('[data-test-entry="marufs"] td').slice(0, 7), [
      '12 Oct',
      'Potatoes, onions, eggs',
      'Maruf',
      'Maruf',
      'Their pocket',
      '৳450',
      'Waiting',
    ]);
    assert.dom('[data-test-entries-total]').hasText('October total ৳10,430');
  });

  test('groceries added for someone else name the buyer and who added them', async function (assert) {
    // GIVEN Hijam added ৳450 of groceries that Maruf bought
    // WHEN  the owner sees Expenses' Groceries
    // THEN  Bought by says Maruf and Added by says Hijam
    worker.use(
      entriesApi(
        entriesMonth({ entries: [entry({ created_by: 'Hijam Shusil' })] }),
      ),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><GroceriesPage /></template>);

    assert.dom('[data-test-bought-by]').hasText('Maruf');
    assert.dom('[data-test-added-by]').hasText('Hijam');
  });

  test('spends from the grocery fund read as such and have their own filter; money put in is not a row', async function (assert) {
    // GIVEN December: Hijam's ৳620 all from the grocery fund, my ৳450 with
    //       ৳300 from the fund and ৳150 from my pocket, Maruf's ৳340 from
    //       his pocket, and Maruf's ৳2,000 put in the grocery fund
    // WHEN  the owner sees Expenses' Groceries, then picks Paid from:
    //       Grocery fund
    // THEN  Paid from reads "Grocery fund", "Grocery fund + pocket" and
    //       "Their pocket"; the money put in is not listed; the filter
    //       keeps the two spends from the fund
    const fundOnly = entry({
      id: 'fund-only',
      member: { id: 'hijam', name: 'Hijam Shusil' },
      amount: '620.00',
      pocket_part: '0.00',
      shared_part: '620.00',
      shared_from: 'held',
      fund: 'grocery',
    });
    const fundAndPocket = entry({
      id: 'fund-and-pocket',
      member: { id: ME_ID, name: 'Rabbi Hasan' },
      pocket_part: '150.00',
      shared_part: '300.00',
      shared_from: 'held',
      fund: 'grocery',
    });
    const pocket = entry({
      id: 'pocket',
      amount: '340.00',
      pocket_part: '340.00',
    });
    const putIn = entry({
      id: 'put-in',
      kind: 'fund_in',
      amount: '2000.00',
      pocket_part: '2000.00',
      fund: 'grocery',
      note: null,
    });
    worker.use(
      entriesApi(
        entriesMonth({ entries: [fundOnly, fundAndPocket, pocket, putIn] }),
      ),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    await render(<template><GroceriesPage /></template>);
    const paidFrom = () =>
      findAll('[data-test-entry]').map((row) => [
        row.getAttribute('data-test-entry'),
        row.querySelectorAll('td')[4]?.textContent?.trim(),
      ]);

    assert.deepEqual(paidFrom(), [
      ['fund-only', 'Grocery fund'],
      ['fund-and-pocket', 'Grocery fund + pocket'],
      ['pocket', 'Their pocket'],
    ]);
    await fillIn('[data-test-filter-source]', 'grocery_fund');
    assert.deepEqual(paidFrom(), [
      ['fund-only', 'Grocery fund'],
      ['fund-and-pocket', 'Grocery fund + pocket'],
    ]);
  });

  test("a row's items are the link to its page; there is no Open", async function (assert) {
    // GIVEN December lists Maruf's ৳450 of groceries
    // WHEN  Expenses shows the month
    // THEN  the row's items link to the entry's page, and it has no Open
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    worker.use(entriesApi(entriesMonth({ entries: [entry()] })));
    this.owner.lookup('service:session').me = me('member');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><GroceriesPage /></template>);

    assert
      .dom(`[data-test-entry="${ENTRY_ID}"] [data-test-entry-link]`)
      .hasText('Potatoes, onions, eggs')
      .hasAttribute('href', `/expenses/entries/${ENTRY_ID}`);
    assert.dom('[data-test-open-entry]').doesNotExist();
  });

  test('a row with priced items names them', async function (assert) {
    // GIVEN December lists Maruf's groceries as Rice, Oil and Chicken
    // WHEN  Expenses shows the month
    // THEN  his row's items read "Rice, Oil, Chicken"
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

    await render(<template><GroceriesPage /></template>);

    assert
      .dom(`[data-test-entry="${ENTRY_ID}"]`)
      .includesText('Rice, Oil, Chicken');
  });
});
