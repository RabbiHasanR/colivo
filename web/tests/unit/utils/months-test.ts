import { module, test } from 'qunit';
import {
  firstMonthChoices,
  formatMonth,
  monthsFrom,
  thisMonthLabel,
} from 'colivo-web/utils/months';

module('Unit | Utils | months', function () {
  test('first-month choices are this month and next in the home time zone', function (assert) {
    // GIVEN two moments: mid-November, and 30 Nov 19:00 UTC (already 1 Dec in Dhaka)
    // WHEN  the first-month choices are made for a home in Asia/Dhaka
    // THEN  they are this month and the next, as Dhaka sees them
    const cases: Array<[string, string[]]> = [
      [
        '2026-11-21T10:00:00Z',
        ['2026-11-01 November 2026', '2026-12-01 December 2026'],
      ],
      [
        '2026-11-30T19:00:00Z',
        ['2026-12-01 December 2026', '2027-01-01 January 2027'],
      ],
    ];

    for (const [now, expected] of cases) {
      const choices = firstMonthChoices(new Date(now), 'Asia/Dhaka');

      assert.deepEqual(
        choices.map((choice) => `${choice.value} ${choice.label}`),
        expected,
        now,
      );
    }
  });

  test('this month is named as the home time zone sees it', function (assert) {
    // GIVEN 30 Nov 19:00 UTC, already 1 Dec in Dhaka
    // WHEN  the month is named for a home in Asia/Dhaka
    // THEN  it is December 2026, as in the WebHomeEmpty.html header
    const label = thisMonthLabel(
      new Date('2026-11-30T19:00:00Z'),
      'Asia/Dhaka',
    );

    assert.strictEqual(label, 'December 2026');
  });

  test('a date from the API reads as its month and year', function (assert) {
    // GIVEN the join date 2026-11-21
    // WHEN  it is shown as "member since …"
    // THEN  it reads "November 2026"
    assert.strictEqual(formatMonth('2026-11-21'), 'November 2026');
  });

  test("a page offers the home's first month to this month, in the home time zone", function (assert) {
    // GIVEN a home in Asia/Dhaka; its first month is this month, or last
    //       November with January now, or it is 30 Nov 19:00 UTC (already
    //       1 Dec in Dhaka)
    // WHEN  the months to choose from are made
    // THEN  they run from the first month to this month as Dhaka sees it
    const cases: Array<[string, string, string[]]> = [
      ['2026-12-01', '2026-12-21T10:00:00Z', ['2026-12-01']],
      [
        '2026-11-01',
        '2027-01-05T10:00:00Z',
        ['2026-11-01', '2026-12-01', '2027-01-01'],
      ],
      ['2026-11-01', '2026-11-30T19:00:00Z', ['2026-11-01', '2026-12-01']],
    ];

    for (const [first, now, months] of cases) {
      assert.deepEqual(monthsFrom(first, new Date(now), 'Asia/Dhaka'), months);
    }
  });
});
