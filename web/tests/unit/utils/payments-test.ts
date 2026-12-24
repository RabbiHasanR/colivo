import { module, test } from 'qunit';
import { methodText, paidForText } from 'colivo-web/utils/payments';

module('Unit | Utils | payments', function () {
  test("paidForText says what a payment was for, as I paid's purposes say it", function (assert) {
    // GIVEN each purpose as the API sends it
    // WHEN  it is put in words
    // THEN  it reads as I paid's purpose chips do
    const cases: Array<[string, string]> = [
      ['rent', 'Rent'],
      ['prepaid', 'Prepaid utilities'],
      ['postpaid', 'Postpaid utilities'],
      ['general', 'General payment'],
    ];
    for (const [paidFor, words] of cases) {
      assert.strictEqual(paidForText(paidFor), words, paidFor);
    }
  });

  test('methodText says how a payment was made, as the Method list says it', function (assert) {
    // GIVEN each method as the API sends it
    // WHEN  it is put in words
    // THEN  it reads bKash, Nagad, Cash or Bank
    const cases: Array<[string, string]> = [
      ['bkash', 'bKash'],
      ['nagad', 'Nagad'],
      ['cash', 'Cash'],
      ['bank', 'Bank'],
    ];
    for (const [method, words] of cases) {
      assert.strictEqual(methodText(method), words, method);
    }
  });
});
