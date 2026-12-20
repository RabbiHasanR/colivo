import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import {
  MARUF,
  groceryFund,
  holder,
  homeFund,
  keeper,
} from 'colivo-web/tests/helpers/funds';
import { me } from 'colivo-web/tests/helpers/accounts';
import { ME_ID } from 'colivo-web/tests/helpers/entries';
import { mealMonth } from 'colivo-web/tests/helpers/meals';
import { owner } from 'colivo-web/tests/helpers/members';
import HomeStats from 'colivo-web/components/home/home-stats';

/** A stat card's value and note, as they read. */
const card = (name: string) => {
  const root = `[data-test-stat="${name}"]`;
  return [
    document
      .querySelector(`${root} [data-test-stat-value]`)
      ?.textContent?.trim(),
    document
      .querySelector(`${root} [data-test-stat-note]`)
      ?.textContent?.trim(),
  ];
};

module('Integration | Component | home/home-stats', function (hooks) {
  setupRenderingTest(hooks);

  const marufs = {
    member: { id: MARUF.id, name: 'Maruf' },
    confirmed: '3000.00',
    waiting: '0.00',
  };
  const mine = (confirmed: string, waiting: string) => ({
    member: { id: ME_ID, name: 'Me' },
    confirmed,
    waiting,
  });
  for (const { role, putInBy, reads } of [
    {
      role: 'member',
      putInBy: [mine('1000.00', '200.00'), marufs],
      reads: ['৳1,000', 'Grocery fund · December · ৳200 waiting'],
    },
    {
      role: 'member',
      putInBy: [mine('1000.00', '0.00'), marufs],
      reads: ['৳1,000', 'Grocery fund · December'],
    },
    {
      role: 'member',
      putInBy: [marufs],
      reads: ['৳0', 'Grocery fund · December'],
    },
    {
      role: 'owner',
      putInBy: [mine('500.00', '0.00')],
      reads: ['৳500', 'Grocery fund · December'],
    },
  ] as const) {
    test(`I put in shows what I put in the grocery fund this month (${role}: ${reads.join(', ')})`, async function (assert) {
      // GIVEN the grocery fund's money put in this month, per member
      // WHEN  Home shows for me
      // THEN  I put in reads my confirmed amount, and what waits if any
      this.owner.lookup('service:session').me = me(role);
      this.owner.lookup('service:funds').shown = [
        groceryFund({ put_in_by: [...putInBy] }),
        homeFund(),
      ];
      this.owner.lookup('service:meals').month = mealMonth();

      await render(<template><HomeStats @month="December 2026" /></template>);

      assert.deepEqual(card('put-in'), [...reads]);
    });
  }

  test("Home shows the home fund, the cost per meal and the month's groceries", async function (assert) {
    // GIVEN the home fund holds ৳300 (Rabbi ৳200, Maruf ৳100); December
    //       has ৳10,430 of groceries over 107 meals, ৳97.48 a meal
    // WHEN  Home shows
    // THEN  Home fund reads ৳300 with who holds it; Cost per meal ৳97.48
    //       with 107 meals; Groceries ৳10,430 with the month
    this.owner.lookup('service:funds').shown = [
      groceryFund(),
      homeFund({
        keepers: [keeper(MARUF)],
        total: '300.00',
        holders: [holder(owner, '200.00', 'owner'), holder(MARUF, '100.00')],
      }),
    ];
    this.owner.lookup('service:meals').month = mealMonth({
      billable_meals: '107',
      groceries: '10430.00',
      cost_per_meal: '97.48',
    });

    await render(<template><HomeStats @month="December 2026" /></template>);

    assert.deepEqual(card('home-fund'), ['৳300', 'Rabbi ৳200 · Maruf ৳100']);
    assert.deepEqual(card('cost-per-meal'), ['৳97.48', '107 meals']);
    assert.deepEqual(card('groceries'), ['৳10,430', 'December 2026']);
  });

  test('with no groceries yet the cost per meal keeps "—"', async function (assert) {
    // GIVEN nothing in the home fund, and no groceries this month
    // WHEN  Home shows
    // THEN  Home fund reads ৳0, "No payments yet"; Cost per meal "—",
    //       "Shows after the first groceries"; Groceries ৳0
    this.owner.lookup('service:funds').shown = [groceryFund(), homeFund()];
    this.owner.lookup('service:meals').month = mealMonth();

    await render(<template><HomeStats @month="December 2026" /></template>);

    assert.deepEqual(card('home-fund'), ['৳0', 'No payments yet']);
    assert.deepEqual(card('cost-per-meal'), [
      '—',
      'Shows after the first groceries',
    ]);
    assert.deepEqual(card('groceries'), ['৳0', 'December 2026']);
  });
});
