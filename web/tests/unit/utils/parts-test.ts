import { module, test } from 'qunit';
import { stillToAdd } from 'colivo-web/utils/parts';

module('Unit | Utils | parts', function () {
  const cases: Array<[string, string, string[], string]> = [
    // [what, the total, the parts typed, what is still to add]
    ['under', '150', ['100'], '50.00'],
    ['under by a few paisa', '100.10', ['33.37', '33.37'], '33.36'],
    ['over', '150', ['100', '70.50'], '-20.50'],
    ['equal', '0.30', ['0.1', '0.2'], '0.00'],
    ['one that is not an amount adds nothing', '150', ['100', 'abc'], '50.00'],
    ['no total typed yet', '', ['100'], '-100.00'],
  ];
  for (const [what, total, amounts, left] of cases) {
    test(`stillToAdd is the total less the parts, to the paisa (${what})`, function (assert) {
      // GIVEN a total of "${total}" and parts of ${amounts}
      // WHEN  what is still to add is worked out
      // THEN  it is ${left}
      assert.strictEqual(stillToAdd(total, amounts), left);
    });
  }
});
