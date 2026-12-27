import { module, test } from 'qunit';
import { billStatusText, toPayChoiceText } from 'colivo-web/utils/bills';
import { household } from 'colivo-web/tests/helpers/bill-categories';
import { toPayLine } from 'colivo-web/tests/helpers/bills';

module('Unit | Utils | bills', function () {
  test('billStatusText says how much of a bill is paid', function (assert) {
    // GIVEN each bill status as the API sends it
    // WHEN  it is put in words
    // THEN  it reads Not paid, Part paid or Paid
    const cases: Array<[string, string]> = [
      ['not_paid', 'Not paid'],
      ['part_paid', 'Part paid'],
      ['paid', 'Paid'],
    ];
    for (const [status, words] of cases) {
      assert.strictEqual(billStatusText(status), words, status);
    }
  });

  test("a bill to pay that isn't in our bills is chosen by its own name", function (assert) {
    // GIVEN ৳800 is owed under Household for "Door lock repair"
    // WHEN  Give money lists it
    // THEN  it reads by its own name
    const line = toPayLine({
      name: 'Door lock repair',
      bill_category: household,
      amount: '800.00',
    });

    assert.strictEqual(
      toPayChoiceText(line, '2026-12-01'),
      'Door lock repair · ৳800 to pay',
    );
  });
});
