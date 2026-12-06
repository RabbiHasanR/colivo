import { module, test } from 'qunit';
import { timeOfDay } from 'colivo-web/utils/dates';

module('Unit | Utils | dates', function () {
  test('timeOfDay writes the clock time the API sends, as the design does', function (assert) {
    // GIVEN times as the API sends them, in the home's time zone
    // WHEN  each is written for showing
    // THEN  "2:10 pm", with 12 for noon and midnight, and no seconds
    const cases: Array<[string, string]> = [
      ['2026-11-21T14:10:00+06:00', '2:10 pm'],
      ['2026-11-21T09:30:15.123456+06:00', '9:30 am'],
      ['2026-11-21T12:00:00+06:00', '12:00 pm'],
      ['2026-11-21T00:05:00+06:00', '12:05 am'],
    ];
    for (const [sent, shown] of cases) {
      assert.strictEqual(timeOfDay(sent), shown, sent);
    }
  });
});
