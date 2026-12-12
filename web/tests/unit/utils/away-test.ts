import { module, test } from 'qunit';
import { awayTodayText, gridWithAway, withAway } from 'colivo-web/utils/away';
import {
  MARUF_ID,
  RABBI_ID,
  awayDay,
  gridMember,
  mealMonth,
} from 'colivo-web/tests/helpers/meals';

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

  test("gridWithAway puts an answer's away days on the grid", function (assert) {
    // GIVEN November's grid: Maruf away 2-3 Nov and 25-27 Nov
    // WHEN  an answer comes back for Maruf: new days 10-12 Nov, the 2-3 Nov
    //       ones changed to 2-4 Nov, the 25-27 Nov ones cancelled, a request
    //       for 15 Nov, or days in December only
    // THEN  his away days are first day first: the new ones between the
    //       others, the changed ones in place of theirs, the cancelled ones
    //       gone; a request and December's change nothing; Rabbi's stay none
    const early = {
      id: 'early',
      first_day: '2026-11-02',
      last_day: '2026-11-03',
    };
    const late = {
      id: 'late',
      first_day: '2026-11-25',
      last_day: '2026-11-27',
    };
    const grid = mealMonth({
      members: [
        { ...gridMember(MARUF_ID, 'Maruf'), away: [early, late] },
        gridMember(RABBI_ID, 'Rabbi Hasan'),
      ],
    });
    const marufs = (answer: ReturnType<typeof awayDay>) =>
      gridWithAway(grid, answer).members.map(({ away }) => away);
    const middle = {
      id: 'middle',
      first_day: '2026-11-10',
      last_day: '2026-11-12',
    };
    const cases: Array<[string, ReturnType<typeof awayDay>, object[]]> = [
      [
        'new',
        awayDay('middle', '2026-11-10', '2026-11-12'),
        [early, middle, late],
      ],
      [
        'changed',
        awayDay('early', '2026-11-02', '2026-11-04'),
        [{ ...early, last_day: '2026-11-04' }, late],
      ],
      [
        'cancelled',
        awayDay('late', '2026-11-25', '2026-11-27', { status: 'cancelled' }),
        [early],
      ],
      [
        'a request',
        awayDay('asked', '2026-11-15', '2026-11-15', { status: 'pending' }),
        [early, late],
      ],
      [
        'December',
        awayDay('december', '2026-12-02', '2026-12-04'),
        [early, late],
      ],
    ];
    for (const [name, answer, expected] of cases) {
      assert.deepEqual(marufs(answer), [expected, []], name);
    }
  });
});
