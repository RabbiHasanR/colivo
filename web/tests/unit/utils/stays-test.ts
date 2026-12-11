import { module, test } from 'qunit';
import { daysAdded, daysMovedOut, stayRows } from 'colivo-web/utils/stays';

type Stay = { id: string; starts_on: string; ends_on: string | null };

/** The rows as the card shows them: what, when, and whose leaving. */
function shown(stays: Stay[]): string[] {
  return stayRows(stays).map(
    (row) => `${row.label} | ${row.dates} | ${row.stay.id}`,
  );
}

module('Unit | Utils | stays', function () {
  test('stayRows shows each stay to its last day here, and the days moved out between', function (assert) {
    // GIVEN stays as the API sends them, latest first; a stay's `ends_on`
    //       is the day they left, the first day they weren't here
    // WHEN  they are made into the card's rows
    // THEN  each stay runs to its last day here, the days moved out have their
    //       own row (tied to the stay whose leaving made them), and stays
    //       that touch have none
    const cases: Array<[string, Stay[], string[]]> = [
      [
        'away one day, back since',
        [
          { id: 'b', starts_on: '2026-12-03', ends_on: null },
          { id: 'a', starts_on: '2026-12-01', ends_on: '2026-12-02' },
        ],
        [
          'Living here | 3 Dec 2026 – now | b',
          'Moved out | 2 Dec 2026 | a',
          'Lived here | 1 Dec 2026 – 1 Dec 2026 | a',
        ],
      ],
      [
        'several stays and times away',
        [
          { id: 'c', starts_on: '2026-12-11', ends_on: null },
          { id: 'b', starts_on: '2026-12-05', ends_on: '2026-12-08' },
          { id: 'a', starts_on: '2026-11-29', ends_on: '2026-12-01' },
        ],
        [
          'Living here | 11 Dec 2026 – now | c',
          'Moved out | 8 Dec 2026 – 10 Dec 2026 | b',
          'Lived here | 5 Dec 2026 – 7 Dec 2026 | b',
          'Moved out | 1 Dec 2026 – 4 Dec 2026 | a',
          'Lived here | 29 Nov 2026 – 30 Nov 2026 | a',
        ],
      ],
      [
        'away four days',
        [
          { id: 'b', starts_on: '2026-12-05', ends_on: null },
          { id: 'a', starts_on: '2026-11-29', ends_on: '2026-12-01' },
        ],
        [
          'Living here | 5 Dec 2026 – now | b',
          'Moved out | 1 Dec 2026 – 4 Dec 2026 | a',
          'Lived here | 29 Nov 2026 – 30 Nov 2026 | a',
        ],
      ],
      [
        'left and not back',
        [{ id: 'a', starts_on: '2026-11-29', ends_on: '2026-12-01' }],
        [
          'Moved out | since 1 Dec 2026 | a',
          'Lived here | 29 Nov 2026 – 30 Nov 2026 | a',
        ],
      ],
      [
        'back the day they left',
        [
          { id: 'b', starts_on: '2026-12-02', ends_on: null },
          { id: 'a', starts_on: '2026-12-01', ends_on: '2026-12-02' },
        ],
        [
          'Living here | 2 Dec 2026 – now | b',
          'Lived here | 1 Dec 2026 – 1 Dec 2026 | a',
        ],
      ],
      [
        'left the day they came',
        [{ id: 'a', starts_on: '2026-12-01', ends_on: '2026-12-01' }],
        [
          'Moved out | since 1 Dec 2026 | a',
          'Lived here | 1 Dec 2026, left the same day | a',
        ],
      ],
    ];
    for (const [name, stays, rows] of cases) {
      assert.deepEqual(shown(stays), rows, name);
    }
  });

  test('daysAdded is the days a change adds to a stay, before today', function (assert) {
    // GIVEN a stay, its new start and new day they left, and today, 3 Dec
    // WHEN  the days added are worked out
    // THEN  an earlier start adds the days before the old one; a later day
    //       they left adds the days from the old one; never today or later,
    //       which count usual meals; anything else adds none
    const open = { starts_on: '2026-11-21', ends_on: null };
    const left = { starts_on: '2026-11-01', ends_on: '2026-12-02' };
    const today = '2026-12-03';
    const cases: Array<[string, string[], string[]]> = [
      [
        'an earlier start',
        daysAdded(open, '2026-11-19', null, today),
        ['2026-11-19', '2026-11-20'],
      ],
      [
        'a later day they left',
        daysAdded(left, '2026-11-01', '2026-12-03', today),
        ['2026-12-02'],
      ],
      [
        'a day they left after today',
        daysAdded(left, '2026-11-01', '2026-12-09', today),
        ['2026-12-02'],
      ],
      [
        'both',
        daysAdded(left, '2026-10-31', '2026-12-03', today),
        ['2026-10-31', '2026-12-02'],
      ],
      ['a later start', daysAdded(open, '2026-11-25', null, today), []],
    ];
    for (const [name, got, days] of cases) {
      assert.deepEqual(got, days, name);
    }
  });

  test('daysMovedOut is the days an undo brings back: to the next stay, or before today', function (assert) {
    // GIVEN a stay they left on 8 Dec, and today, 10 Dec
    // WHEN  the days moved out are worked out with a next stay from 9 Dec, or none
    // THEN  they are 8 Dec; or 8 and 9 Dec, today counting usual meals
    const left = { starts_on: '2026-12-05', ends_on: '2026-12-08' };
    assert.deepEqual(daysMovedOut(left, '2026-12-09', '2026-12-10'), [
      '2026-12-08',
    ]);
    assert.deepEqual(daysMovedOut(left, undefined, '2026-12-10'), [
      '2026-12-08',
      '2026-12-09',
    ]);
  });
});
