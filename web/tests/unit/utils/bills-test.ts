import { module, test } from 'qunit';
import { billStatusText } from 'colivo-web/utils/bills';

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
});
