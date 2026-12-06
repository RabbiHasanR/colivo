import { module, test } from 'qunit';
import { amountToType, formatTaka, gapText } from 'colivo-web/utils/money';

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

  test("gapText says how the rooms compare with the landlord's rent", function (assert) {
    // GIVEN gaps as the API sends them: rooms' total minus the landlord's rent
    // WHEN  each is put in words
    // THEN  below 0 is "short", above 0 "over", 0 "matches"; none says nothing
    const cases: Array<[string | null, string]> = [
      ['-1200.00', '৳1,200 short of landlord'],
      ['300.50', '৳300.50 over landlord'],
      ['0.00', "Matches the landlord's rent"],
      [null, ''],
    ];
    for (const [gap, words] of cases) {
      assert.strictEqual(gapText(gap), words, String(gap));
    }
  });

  test('amountToType shows an amount the same way however it was written', function (assert) {
    // GIVEN amounts as the API sends them and as people type them
    // WHEN  each is made ready for a form's field
    // THEN  the same amount is the same text, with paisa only when there are
    //       some; what isn't an amount stays as typed, for the form's check
    for (const [amount, shown] of [
      ['15645.00', '15645'],
      [' 15645 ', '15645'],
      ['15645', '15645'],
      ['15645.50', '15645.50'],
      ['15645.5', '15645.50'],
      ['0.00', '0'],
      [null, ''],
      [undefined, ''],
      ['15,645', '15,645'],
      ['1.234', '1.234'],
    ] as const) {
      assert.strictEqual(amountToType(amount), shown, String(amount));
    }
  });
});
