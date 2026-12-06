import { module, test } from 'qunit';
import {
  mealCount,
  mealText,
  stepped,
  steppedGuests,
} from 'colivo-web/utils/meals';

module('Unit | Utils | meals', function () {
  test('mealText writes meals as the design does: "1", "0.5" and "1+1"', function (assert) {
    // GIVEN own and guest meals as the API sends them ("1.0", "0.5")
    // WHEN  each is written for showing
    // THEN  no guests shows own alone, guests show as "own+guests", and
    //       whole counts drop their ".0"; totals are written the same way
    const cases: Array<[string, string, string]> = [
      ['1.0', '0.0', '1'],
      ['0.5', '0.0', '0.5'],
      ['1.0', '1.0', '1+1'],
      ['0.0', '2.5', '0+2.5'],
      ['0.0', '0.0', '0'],
    ];
    for (const [own, guests, shown] of cases) {
      assert.strictEqual(mealText(own, guests), shown, `${own} + ${guests}`);
    }
    assert.strictEqual(mealCount('10.0'), '10', 'a total of 10');
    assert.strictEqual(mealCount('2.5'), '2.5', 'a total of 2.5');
  });

  test('stepped moves in half steps and stays between 0 and the most', function (assert) {
    // GIVEN counts as the API sends them, and the most a stepper allows
    // WHEN  − or + is pressed
    // THEN  the count moves half a meal, never below 0 or above the most
    const cases: Array<[string, 1 | -1, number, string]> = [
      ['0.0', 1, 1, '0.5'],
      ['0.5', 1, 1, '1'],
      ['1.0', 1, 1, '1'],
      ['1.0', -1, 1, '0.5'],
      ['0.0', -1, 1, '0'],
      ['2.5', 1, Infinity, '3'],
    ];
    for (const [count, step, most, next] of cases) {
      assert.strictEqual(stepped(count, step, most), next, `${count} ${step}`);
    }
  });

  test('steppedGuests moves home guests one whole guest, never below 0', function (assert) {
    // GIVEN home guests at a session
    // WHEN  − or + is pressed
    // THEN  the count moves one guest, and − at 0 stays 0
    const cases: Array<[number, 1 | -1, number]> = [
      [0, 1, 1],
      [1, 1, 2],
      [2, -1, 1],
      [0, -1, 0],
    ];
    for (const [count, step, next] of cases) {
      assert.strictEqual(steppedGuests(count, step), next, `${count} ${step}`);
    }
  });
});
