import { module, test } from 'qunit';
import { mealCount, mealText, stepped } from 'colivo-web/utils/meals';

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
});
