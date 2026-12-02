import { module, test } from 'qunit';
import { rentLine } from 'colivo-web/utils/rents';
import { rent } from 'colivo-web/tests/helpers/contacts';

module('Unit | Utils | rents', function () {
  test("rentLine says a rent's amount, month, difference and reason", function (assert) {
    // GIVEN a rise, a fall and the home's first rent
    // WHEN  each is written for the rent history
    // THEN  the rise has "+", the fall "−", and the first only its month
    const rise = rent({
      starts_on: '2027-01-01',
      amount: '21000.00',
      difference: '1000.00',
      reason: 'Yearly increase',
    });
    const fall = rent({
      starts_on: '2026-06-01',
      amount: '19500.50',
      difference: '-499.50',
      reason: 'Lift broken',
    });

    assert.strictEqual(
      rentLine(rise),
      '৳21,000 from Jan 2027 · +৳1,000 · Yearly increase',
    );
    assert.strictEqual(
      rentLine(fall),
      '৳19,500.50 from Jun 2026 · −৳499.50 · Lift broken',
    );
    assert.strictEqual(rentLine(rent()), '৳20,000 from Nov 2026');
  });
});
