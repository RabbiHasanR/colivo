import { module, test } from 'qunit';
import { fundInEntry } from 'colivo-web/tests/helpers/entries';
import { waitingText } from 'colivo-web/utils/entries';
import { moveText } from 'colivo-web/utils/moves';
import {
  methodText,
  paidForText,
  purposeText,
} from 'colivo-web/utils/payments';
import { HOME_FUND } from 'colivo-web/tests/helpers/funds';

module('Unit | Utils | payments', function () {
  test('paidForText says what a payment was for, as Put money in says it', function (assert) {
    // GIVEN each purpose as the API sends it
    // WHEN  it is put in words
    // THEN  it reads as Put money in's purposes do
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

  test("a general payment's own words show in place of General payment", function (assert) {
    // GIVEN Maruf's ৳1,000 for the home fund, a general payment: for "New
    //       sofa", then without words
    // WHEN  its name, its row on Funds and its line on Needs you are said
    // THEN  each says "New sofa", then "General payment"
    for (const [note, words] of [
      ['New sofa', 'New sofa'],
      [null, 'General payment'],
    ] as const) {
      const paid = fundInEntry({ fund: HOME_FUND, paid_for: 'general', note });

      assert.deepEqual(
        [purposeText(paid), moveText(paid), waitingText(paid)],
        [words, words, `Maruf paid you ৳1,000 · ${words}`],
      );
    }
  });
});
