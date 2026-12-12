import { module, test } from 'qunit';
import { awayTodayText, withAway } from 'colivo-web/utils/away';
import { awayDay } from 'colivo-web/tests/helpers/meals';

module('Unit | Utils | away', function () {
  test('awayTodayText names everyone away today, by first name', function (assert) {
    // GIVEN who lives in the home today, some away until a day
    // WHEN  Home's line is written
    // THEN  one away: "Away today: Maruf, until 23 Nov"; two: each in turn,
    //       by first name; nobody away: no line
    const rabbi = { name: 'Rabbi Hasan', away_until: null };
    const maruf = { name: 'Maruf', away_until: '2026-11-23' };
    const sadia = { name: 'Sadia Islam', away_until: '2026-12-02' };

    assert.strictEqual(
      awayTodayText([rabbi, maruf]),
      'Away today: Maruf, until 23 Nov',
    );
    assert.strictEqual(
      awayTodayText([maruf, rabbi, sadia]),
      'Away today: Maruf, until 23 Nov; Sadia, until 2 Dec',
    );
    assert.strictEqual(awayTodayText([rabbi]), null);
  });

  test('withAway keeps the list latest first, as the answer says', function (assert) {
    // GIVEN Maruf's away days 25-27 Nov and 2-3 Nov, latest first
    // WHEN  an answer comes back: new days 10-12 Nov, the 2-3 Nov ones
    //       changed to 2-4 Nov, or the 25-27 Nov ones cancelled
    // THEN  the new days sit between the others; the changed ones replace
    //       theirs; the cancelled ones are gone
    const late = awayDay('late', '2026-11-25', '2026-11-27');
    const early = awayDay('early', '2026-11-02', '2026-11-03');
    const middle = awayDay('middle', '2026-11-10', '2026-11-12');
    const longer = { ...early, last_day: '2026-11-04' };
    const cancelled = { ...late, status: 'cancelled' as const };

    assert.deepEqual(withAway([late, early], middle), [late, middle, early]);
    assert.deepEqual(withAway([late, early], longer), [late, longer]);
    assert.deepEqual(withAway([late, early], cancelled), [early]);
  });
});
