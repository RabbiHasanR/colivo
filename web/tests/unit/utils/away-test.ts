import { module, test } from 'qunit';
import {
  awayText,
  gridWithAway,
  todayWithAway,
  withAway,
} from 'colivo-web/utils/away';
import {
  HIJAM_ID,
  MARUF_ID,
  RABBI_ID,
  awayDay,
  gridMember,
  mealMonth,
} from 'colivo-web/tests/helpers/meals';

module('Unit | Utils | away', function () {
  test('awayText names everyone away from today, by first name', function (assert) {
    // GIVEN who lives in the home today, and away days from today
    // WHEN  Home's line is written
    // THEN  each away days in turn, by first name, with their days; none:
    //       no line
    const members = [
      { membership_id: MARUF_ID, name: 'Maruf' },
      { membership_id: HIJAM_ID, name: 'Hijam Shusil' },
    ];
    const away = (
      membership_id: string,
      first_day: string,
      last_day: string,
    ) => ({
      membership_id,
      first_day,
      last_day,
    });
    const cases: Array<[string, ReturnType<typeof away>[], string | null]> = [
      [
        'one',
        [away(MARUF_ID, '2026-11-20', '2026-11-22')],
        'Away: Maruf, 20–22 Nov',
      ],
      [
        'two',
        [
          away(MARUF_ID, '2026-11-20', '2026-11-22'),
          away(HIJAM_ID, '2026-11-26', '2026-11-27'),
        ],
        'Away: Maruf, 20–22 Nov; Hijam, 26–27 Nov',
      ],
      [
        'one day',
        [away(HIJAM_ID, '2026-11-26', '2026-11-26')],
        'Away: Hijam, 26 Nov',
      ],
      [
        'across months',
        [away(HIJAM_ID, '2026-11-30', '2026-12-02')],
        'Away: Hijam, 30 Nov – 2 Dec',
      ],
      ['none', [], null],
    ];

    for (const [name, list, text] of cases) {
      assert.strictEqual(awayText(list, members), text, name);
    }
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

  test("todayWithAway puts an answer's away days in Home's list", function (assert) {
    // GIVEN on 21 Nov (the month ends 30 Nov), Home lists Maruf 20-22 Nov
    //       and Hijam 26-27 Nov
    // WHEN  an answer comes back: Maruf's new 24-25 Nov, his 20-22 Nov
    //       changed to 20-23 Nov, Hijam's cancelled, Maruf's in December,
    //       or Maruf's request for 18 Nov
    // THEN  the list is earliest first: the new one between the others,
    //       the changed one in place of its old days, the cancelled one
    //       gone; December's and a request change nothing
    const shown = (
      id: string,
      membership_id: string,
      first: string,
      last: string,
    ) => ({
      id,
      membership_id,
      first_day: first,
      last_day: last,
    });
    const marufs = shown('m', MARUF_ID, '2026-11-20', '2026-11-22');
    const hijams = shown('h', HIJAM_ID, '2026-11-26', '2026-11-27');
    const list = [marufs, hijams];
    const cases: Array<[string, ReturnType<typeof awayDay>, unknown[]]> = [
      [
        'new',
        awayDay('n', '2026-11-24', '2026-11-25'),
        [marufs, shown('n', MARUF_ID, '2026-11-24', '2026-11-25'), hijams],
      ],
      [
        'changed',
        awayDay('m', '2026-11-20', '2026-11-23'),
        [shown('m', MARUF_ID, '2026-11-20', '2026-11-23'), hijams],
      ],
      [
        'cancelled',
        awayDay('h', '2026-11-26', '2026-11-27', {
          membership_id: HIJAM_ID,
          status: 'cancelled',
        }),
        [marufs],
      ],
      ['in December', awayDay('d', '2026-12-01', '2026-12-02'), list],
      [
        'a request',
        awayDay('r', '2026-11-18', '2026-11-18', { status: 'pending' }),
        list,
      ],
    ];

    for (const [name, answer, after] of cases) {
      assert.deepEqual(
        todayWithAway(list, answer, '2026-11-21', '2026-11-30'),
        after,
        name,
      );
    }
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
