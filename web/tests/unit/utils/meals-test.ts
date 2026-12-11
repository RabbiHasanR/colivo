import { module, test } from 'qunit';
import {
  answerOf,
  daysText,
  mealCount,
  mealText,
  myDefaultsIn,
  planDoneText,
  plannedText,
  stepped,
  steppedGuests,
} from 'colivo-web/utils/meals';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  plannedRun,
} from 'colivo-web/tests/helpers/meals';

module('Unit | Utils | meals', function () {
  test('answerOf reads eating or not eating from the mark and the count', function (assert) {
    // GIVEN a meal marked with own 1 or 0.5, marked with own 0, or unmarked
    // WHEN  its answer is read
    // THEN  marked above 0 is eating, marked 0 is not eating, and unmarked
    //       is no answer, whatever its count
    const cases: Array<[boolean, string, 'eating' | 'not-eating' | null]> = [
      [true, '1.0', 'eating'],
      [true, '0.5', 'eating'],
      [true, '0.0', 'not-eating'],
      [false, '1.0', null],
      [false, '0.0', null],
    ];
    for (const [sure, own, answer] of cases) {
      assert.strictEqual(
        answerOf({ meal_session_id: 'x', own, guests: '0.0', sure }),
        answer,
        `marked ${sure}, own ${own}`,
      );
    }
  });

  test('mealText writes meals as the design does: "1", "0.5" and "1+1"', function (assert) {
    // GIVEN own and guest meals as the API sends them ("1.0", "0.5")
    // WHEN  each is written for showing
    // THEN  no guests shows own alone, guests show as "own+guests", and
    //       whole counts drop their ".0"; totals are written the same way
    const cases: Array<[string, string, string]> = [
      ['1.0', '0.0', '1'],
      ['0.5', '0.0', '0.5'],
      ['1.0', '1.0', '1+1'],
      ['0.0', '2.5', '0+2.5'],
      ['0.0', '0.0', '0'],
    ];
    for (const [own, guests, shown] of cases) {
      assert.strictEqual(mealText(own, guests), shown, `${own} + ${guests}`);
    }
    assert.strictEqual(mealCount('10.0'), '10', 'a total of 10');
    assert.strictEqual(mealCount('2.5'), '2.5', 'a total of 2.5');
  });

  test('stepped moves in half steps and stays between 0 and the most', function (assert) {
    // GIVEN counts as the API sends them, and the most a stepper allows
    // WHEN  − or + is pressed
    // THEN  the count moves half a meal, never below 0 or above the most
    const cases: Array<[string, 1 | -1, number, string]> = [
      ['0.0', 1, 1, '0.5'],
      ['0.5', 1, 1, '1'],
      ['1.0', 1, 1, '1'],
      ['1.0', -1, 1, '0.5'],
      ['0.0', -1, 1, '0'],
      ['2.5', 1, Infinity, '3'],
    ];
    for (const [count, step, most, next] of cases) {
      assert.strictEqual(stepped(count, step, most), next, `${count} ${step}`);
    }
  });

  test('steppedGuests moves home guests one whole guest, never below 0', function (assert) {
    // GIVEN home guests at a session
    // WHEN  − or + is pressed
    // THEN  the count moves one guest, and − at 0 stays 0
    const cases: Array<[number, 1 | -1, number]> = [
      [0, 1, 1],
      [1, 1, 2],
      [2, -1, 1],
      [0, -1, 0],
    ];
    for (const [count, step, next] of cases) {
      assert.strictEqual(steppedGuests(count, step), next, `${count} ${step}`);
    }
  });

  test("myDefaultsIn leaves out what follows the home's default", function (assert) {
    // GIVEN lunch (the home's 1), dinner (the home's 1, my own 2) and
    //       breakfast, off, with my own 0.5
    // WHEN  My default meals is saved with lunch and dinner at some counts,
    //       using the home's default or not
    // THEN  using it, a session at the home's count is left out (it follows
    //       the home's); not using it, every session is sent; breakfast,
    //       off and not shown, keeps my own
    const sessions = [
      { meal_session_id: 'b', is_on: false, home: '0', mine: '0.5' },
      { meal_session_id: 'l', is_on: true, home: '1.0', mine: null },
      { meal_session_id: 'd', is_on: true, home: '1.0', mine: '2.0' },
    ];
    const cases: Array<[boolean, string, string, string[]]> = [
      [true, '1', '1', ['b 0.5']],
      [true, '2', '2', ['b 0.5', 'l 2', 'd 2']],
      [false, '0', '1', ['b 0.5', 'l 0', 'd 1']],
    ];
    for (const [usesHome, lunch, dinner, sent] of cases) {
      const saved = myDefaultsIn(sessions, { l: lunch, d: dinner }, usesHome);
      assert.strictEqual(saved.uses_home_default, usesHome);
      assert.deepEqual(
        saved.defaults.map((each) => `${each.meal_session_id} ${each.own}`),
        sent,
        `${usesHome ? 'using' : 'not using'} the home's, lunch ${lunch}, dinner ${dinner}`,
      );
    }
  });

  test('plannedText writes a planned run as Plan days lists it', function (assert) {
    // GIVEN planned runs: not eating, eating with counts, across months,
    //       and one day
    // WHEN  each is written
    // THEN  the answer, the days and the sessions, a count only when it
    //       isn't 1
    const sessions = [
      { id: LUNCH_ID, name: 'Lunch' },
      { id: DINNER_ID, name: 'Dinner' },
    ];
    const cases: Array<[Parameters<typeof plannedRun>, string]> = [
      [
        [
          '2026-11-27',
          '2026-11-29',
          [
            [LUNCH_ID, '0.0'],
            [DINNER_ID, '0.0'],
          ],
        ],
        '✗ Not eating · 27–29 Nov · Lunch, Dinner',
      ],
      [
        [
          '2026-12-01',
          '2026-12-05',
          [
            [LUNCH_ID, '2.0'],
            [DINNER_ID, '1.0'],
          ],
        ],
        '✓ Eating · 1–5 Dec · Lunch 2, Dinner',
      ],
      [
        ['2026-11-30', '2026-12-02', [[LUNCH_ID, '1.5']]],
        '✓ Eating · 30 Nov – 2 Dec · Lunch 1.5',
      ],
      [
        ['2026-11-27', '2026-11-27', [[DINNER_ID, '0.0']]],
        '✗ Not eating · 27 Nov · Dinner',
      ],
    ];
    for (const [run, text] of cases) {
      assert.strictEqual(plannedText(plannedRun(...run), sessions), text);
    }
  });

  test('planDoneText names the member of a plan for others, and a confirmed skip reads "confirmed"', function (assert) {
    // GIVEN a plan saved 2 and skipped Maruf's confirmed lunch on 26 Nov
    //       and Rabbi's closed dinner on 27 Nov
    // WHEN  its text is written for my own plan, or with the members named
    // THEN  my own plan has no names; a plan for others names each member
    const sessions = [
      { id: LUNCH_ID, name: 'Lunch' },
      { id: DINNER_ID, name: 'Dinner' },
    ];
    const skipped = [
      {
        membership_id: MARUF_ID,
        meal_session_id: LUNCH_ID,
        served_on: '2026-11-26',
        reason: 'confirmed' as const,
      },
      {
        membership_id: RABBI_ID,
        meal_session_id: DINNER_ID,
        served_on: '2026-11-27',
        reason: 'locked' as const,
      },
    ];
    const members = [
      { membership_id: MARUF_ID, name: 'Maruf' },
      { membership_id: RABBI_ID, name: 'Rabbi Hasan' },
    ];

    assert.strictEqual(
      planDoneText(2, skipped, sessions),
      'Saved 2. Skipped: Lunch, 26 Nov, confirmed · Dinner, 27 Nov, closed',
    );
    assert.strictEqual(
      planDoneText(2, skipped, sessions, members),
      'Saved 2. Skipped: Maruf, Lunch, 26 Nov, confirmed · Rabbi Hasan, Dinner, 27 Nov, closed',
    );
  });

  test('daysText writes a run of days as the screens do', function (assert) {
    // GIVEN one day, days in one month, and days across two months
    // WHEN  each is written
    // THEN  "21 Nov", "21–23 Nov", "30 Nov – 2 Dec"
    assert.strictEqual(daysText('2026-11-21', '2026-11-21'), '21 Nov');
    assert.strictEqual(daysText('2026-11-21', '2026-11-23'), '21–23 Nov');
    assert.strictEqual(daysText('2026-11-30', '2026-12-02'), '30 Nov – 2 Dec');
  });
});
