import { module, test } from 'qunit';
import { planUntil, timeOfDay } from 'colivo-web/utils/dates';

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

  test('timeOfDay reads a plain time, as a session closes', function (assert) {
    // GIVEN closing times as the API sends them, with no date
    // WHEN  each is written for showing
    // THEN  "12:30:00" is "12:30 pm" and "07:00:00" is "7:00 am"
    assert.strictEqual(timeOfDay('12:30:00'), '12:30 pm');
    assert.strictEqual(timeOfDay('07:00:00'), '7:00 am');
  });

  test('planUntil is the last date a Plan days choice covers', function (assert) {
    // GIVEN a From date and a For choice
    // WHEN  the last date is worked out
    // THEN  one day ends on From; the next 3 days from 30 Nov end on 2 Dec;
    //       the rest of the month from 21 Nov ends on 30 Nov
    const cases: Array<[Parameters<typeof planUntil>, string]> = [
      [['2026-11-21', 'one', 3], '2026-11-21'],
      [['2026-11-30', 'days', 3], '2026-12-02'],
      [['2026-11-21', 'month', 3], '2026-11-30'],
      [['2026-12-31', 'days', 1], '2026-12-31'],
    ];
    for (const [given, last] of cases) {
      assert.strictEqual(planUntil(...given), last, given.join(' '));
    }
  });
});
