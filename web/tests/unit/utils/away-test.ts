import { module, test } from 'qunit';
import { awayTodayText } from 'colivo-web/utils/away';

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
});
