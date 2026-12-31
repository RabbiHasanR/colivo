import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import { homeSummary } from 'colivo-web/tests/helpers/home-summary';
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

  for (const { role, paid, reads, grey } of [
    {
      role: 'member',
      paid: ['3000.00', '2000.00', '1000.00', '200.00'],
      reads: ['৳3,000', 'Fund ৳2,000 · Pocket ৳1,000 · ৳200 waiting'],
      grey: false,
    },
    {
      role: 'owner',
      paid: ['3000.00', '2000.00', '1000.00', '0.00'],
      reads: ['৳3,000', 'Fund ৳2,000 · Pocket ৳1,000'],
      grey: false,
    },
    {
      role: 'member',
      paid: ['0.00', '0.00', '0.00', '0.00'],
      reads: ['৳0', 'Fund ৳0 · Pocket ৳0'],
      grey: true,
    },
  ] as const) {
    test(`I paid shows what I paid this month, from the fund and my pocket (${role}: ${reads.join(', ')})`, async function (assert) {
      // GIVEN what I paid this month, as the API answers it
      // WHEN  Home shows for me
      // THEN  I paid reads the total, grey at ৳0, with the fund's and my
      //       pocket's part, and what waits if any
      const [total, fund, pocket, waiting] = paid;
      this.owner.lookup('service:session').me = me(role);
      this.owner.lookup('service:home-summary').shown = homeSummary({
        i_paid: { total, fund, pocket, waiting },
      });

      await render(<template><HomeStats @month="December 2026" /></template>);

      assert.deepEqual(card('i-paid'), [...reads]);
      const value = assert.dom(
        '[data-test-stat="i-paid"] [data-test-stat-value]',
      );
      if (grey) value.hasAttribute('data-test-stat-empty');
      else value.doesNotHaveAttribute('data-test-stat-empty');
    });
  }

  test("Home shows the home fund, the cost per meal and the month's groceries", async function (assert) {
    // GIVEN the home fund holds ৳300 (Rabbi ৳200, Maruf ৳100); December
    //       has ৳10,430 of groceries over 107 meals, ৳97.48 a meal
    // WHEN  Home shows
    // THEN  Home fund reads ৳300 with who holds it; Cost per meal ৳97.48
    //       with 107 meals; Groceries ৳10,430 with the month
    this.owner.lookup('service:home-summary').shown = homeSummary({
      home_fund: {
        total: '300.00',
        holders: [
          { name: 'Rabbi Hasan', cash: '200.00' },
          { name: 'Maruf', cash: '100.00' },
        ],
      },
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
    this.owner.lookup('service:home-summary').shown = homeSummary();

    await render(<template><HomeStats @month="December 2026" /></template>);

    assert.deepEqual(card('home-fund'), ['৳0', 'No payments yet']);
    assert.deepEqual(card('cost-per-meal'), [
      '—',
      'Shows after the first groceries',
    ]);
    assert.deepEqual(card('groceries'), ['৳0', 'December 2026']);
  });

  test('Bills to pay shows what the home still owes this month', async function (assert) {
    // GIVEN the summary says the home still owes ৳2,500 of bills
    // WHEN  Home shows
    // THEN  Bills to pay reads ৳2,500, with the month
    this.owner.lookup('service:home-summary').shown = homeSummary({
      bills_to_pay: '2500.00',
    });

    await render(<template><HomeStats @month="December 2026" /></template>);

    assert.deepEqual(card('bills-to-pay'), ['৳2,500', 'December 2026']);
  });
});
