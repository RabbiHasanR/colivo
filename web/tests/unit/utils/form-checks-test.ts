import { module, test } from 'qunit';
import {
  amount,
  checkFields,
  required,
  wholeNumber,
} from 'colivo-web/utils/form-checks';

module('Unit | Utils | form-checks', function () {
  test('required, wholeNumber and amount say what is wrong, or nothing', function (assert) {
    // GIVEN values as typed into a form
    // WHEN  each is checked
    // THEN  a missing, fractional or non-numeric value gets its message;
    //       a good one gets none
    assert.strictEqual(required('  ', 'Room name'), 'Room name is required.');
    assert.strictEqual(required('Room A', 'Room name'), null);
    assert.strictEqual(
      wholeNumber('1.5', 'Beds', 1),
      'Beds must be a whole number of 1 or more.',
    );
    assert.strictEqual(
      wholeNumber('0', 'Beds', 1),
      'Beds must be a whole number of 1 or more.',
    );
    assert.strictEqual(wholeNumber('2', 'Beds', 1), null);
    assert.strictEqual(
      amount('25o0', 'Estimate'),
      'Estimate must be an amount, like 2500 or 2500.50.',
    );
    assert.strictEqual(amount('2500.50', 'Estimate'), null);
    assert.strictEqual(
      amount('', 'Estimate'),
      null,
      'empty is left to required',
    );
  });

  test('checkFields keeps only the fields with a message', function (assert) {
    // GIVEN a form's checks, one failing and one passing
    // WHEN  they are gathered
    // THEN  only the failing field has messages, in the API's 422 shape
    assert.deepEqual(
      checkFields({ name: 'Room name is required.', beds: null }),
      { name: ['Room name is required.'] },
    );
  });
});
