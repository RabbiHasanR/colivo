import { module, test } from 'qunit';
import { click, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { uploadsApi, viewUrl } from 'colivo-web/tests/helpers/files';
import {
  ENTRY_ID,
  ME_ID,
  RECEIPT_ID,
  entriesApi,
  entriesMonth,
  entry,
} from 'colivo-web/tests/helpers/entries';
import GroceriesPage from 'colivo-web/components/expenses/groceries-page';

module('Integration | Component | expenses/groceries-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("the table lists the month's groceries and its total", async function (assert) {
    // GIVEN October: my ৳1,240 of rice, oil and chicken on 12 Oct,
    //       confirmed, and Maruf's ৳450 waiting; ৳10,430 confirmed in all
    // WHEN  the owner sees Expenses' Groceries
    // THEN  the columns are Date, Items, By, Paid from, Amount and Status;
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
    });
    const marufs = entry({ id: 'marufs', occurred_on: '2026-10-12' });
    worker.use(
      entriesApi(
        entriesMonth({
          month: '2026-10-01',
          months: ['2026-10-01'],
          entries: [mine, marufs],
          total: '10430.00',
        }),
      ),
    );
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();

    await render(<template><GroceriesPage /></template>);

    const texts = (selector: string) =>
      findAll(selector).map((each) => each.textContent?.trim());
    assert.deepEqual(
      texts('[data-test-groceries-table] thead th').slice(0, 6),
      ['Date', 'Items', 'By', 'Paid from', 'Amount', 'Status'],
    );
    assert.deepEqual(texts('[data-test-entry="mine"] td').slice(0, 6), [
      '12 Oct',
      'Rice, oil, chicken',
      'Rabbi',
      'My pocket',
      '৳1,240',
      'Confirmed',
    ]);
    assert.deepEqual(texts('[data-test-entry="marufs"] td').slice(0, 6), [
      '12 Oct',
      'Potatoes, onions, eggs',
      'Maruf',
      'Their pocket',
      '৳450',
      'Waiting',
    ]);
    assert.dom('[data-test-entries-total]').hasText('October total ৳10,430');
  });

  test("a row's Open opens its receipt", async function (assert) {
    // GIVEN December lists Maruf's ৳450 of groceries with their receipt
    // WHEN  I press Open on the row
    // THEN  the receipt opens in a new tab through its link
    worker.use(
      ...uploadsApi(),
      entriesApi(entriesMonth({ entries: [entry()] })),
    );
    this.owner.lookup('service:session').me = me('member');
    await this.owner.lookup('service:entries').readMonth();
    const tab = { location: { href: '' } };
    const realOpen = window.open.bind(window);
    window.open = (() => tab) as unknown as typeof window.open;
    await render(<template><GroceriesPage /></template>);

    try {
      await click(`[data-test-open-receipt="${ENTRY_ID}"]`);
    } finally {
      window.open = realOpen;
    }

    assert.strictEqual(tab.location.href, viewUrl(RECEIPT_ID));
  });
});
