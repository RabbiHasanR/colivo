import { module, test } from 'qunit';
import { formatTaka } from 'colivo-web/utils/money';

module('Unit | Utils | money', function () {
  test('formatTaka shows taka with Bangladeshi grouping, paisa only when there are some', function (assert) {
    // GIVEN amounts as the API sends them (strings, to the paisa)
    // WHEN  each is formatted for showing
    // THEN  whole amounts drop the paisa, others keep two decimals, and
    //       thousands group the Bangladeshi way (1,00,000)
    const cases: Array<[string, string]> = [
      ['6670.00', '৳6,670'],
      ['3887.50', '৳3,887.50'],
      ['100000.00', '৳1,00,000'],
      ['0.00', '৳0'],
      ['2223.33', '৳2,223.33'],
    ];
    for (const [amount, shown] of cases) {
      assert.strictEqual(formatTaka(amount), shown, amount);
    }
  });
});
