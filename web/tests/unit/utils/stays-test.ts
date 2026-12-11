import { module, test } from 'qunit';
import { stayRows } from 'colivo-web/utils/stays';

type Stay = { id: string; starts_on: string; ends_on: string | null };

/** The rows as the card shows them: what, when, and whose leaving. */
function shown(stays: Stay[]): string[] {
  return stayRows(stays).map(
    (row) => `${row.label} | ${row.dates} | ${row.stay.id}`,
  );
}

module('Unit | Utils | stays', function () {
  test('stayRows shows each stay to its last day here, and the days away between', function (assert) {
    // GIVEN stays as the API sends them, latest first; a stay's `ends_on`
    //       is the day they left, the first day they weren't here
    // WHEN  they are made into the card's rows
    // THEN  each stay runs to its last day here, the days away have their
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
          'Away | 2 Dec 2026 | a',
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
          'Away | 8 Dec 2026 – 10 Dec 2026 | b',
          'Lived here | 5 Dec 2026 – 7 Dec 2026 | b',
          'Away | 1 Dec 2026 – 4 Dec 2026 | a',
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
          'Away | 1 Dec 2026 – 4 Dec 2026 | a',
          'Lived here | 29 Nov 2026 – 30 Nov 2026 | a',
        ],
      ],
      [
        'left and not back',
        [{ id: 'a', starts_on: '2026-11-29', ends_on: '2026-12-01' }],
        [
          'Away | since 1 Dec 2026 | a',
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
          'Away | since 1 Dec 2026 | a',
          'Lived here | 1 Dec 2026, left the same day | a',
        ],
      ],
    ];
    for (const [name, stays, rows] of cases) {
      assert.deepEqual(shown(stays), rows, name);
    }
  });
});
