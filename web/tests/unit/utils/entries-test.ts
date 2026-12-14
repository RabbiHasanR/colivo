import { module, test } from 'qunit';
import {
  filterEntries,
  paidFromText,
  type EntryFilters,
} from 'colivo-web/utils/entries';
import { HIJAM, ME_ID, entry } from 'colivo-web/tests/helpers/entries';

const MARUF_ID = '01a1fd00-0000-7000-8000-0000000003b1';

module('Unit | Utils | entries', function () {
  // Rabbi's (mine) confirmed, Maruf's waiting, and Hijam's paid from
  // somewhere other than his pocket (later groups' grocery fund).
  const mine = entry({
    id: 'mine',
    member: { id: ME_ID, name: 'Rabbi Hasan' },
    status: 'confirmed',
  });
  const marufs = entry({ id: 'marufs' });
  const hijams = entry({
    id: 'hijams',
    member: HIJAM,
    pocket_part: '0.00',
    status: 'confirmed',
  });
  const any: EntryFilters = { member: '', source: '', status: '' };

  const cases: Array<[string, Partial<EntryFilters>, string[]]> = [
    ['no filter', {}, ['mine', 'marufs', 'hijams']],
    ['Maruf', { member: MARUF_ID }, ['marufs']],
    ['own pocket', { source: 'pocket' }, ['mine', 'marufs']],
    ['waiting', { status: 'waiting' }, ['marufs']],
    [
      'all three',
      { member: ME_ID, source: 'pocket', status: 'confirmed' },
      ['mine'],
    ],
  ];
  for (const [name, chosen, kept] of cases) {
    test(`the filters keep the rows chosen (${name})`, function (assert) {
      // GIVEN my confirmed entry, Maruf's waiting one, and Hijam's not from
      //       his pocket
      // WHEN  the rows are filtered by ${JSON.stringify(chosen)}
      // THEN  they are ${kept.join(', ')}
      const rows = filterEntries([mine, marufs, hijams], { ...any, ...chosen });

      assert.deepEqual(
        rows.map((each) => each.id),
        kept,
      );
    });
  }

  test('Paid from says "My pocket" for my entries and "Their pocket" for others\'', function (assert) {
    // GIVEN my groceries and Maruf's, both from the buyer's pocket
    // WHEN  their Paid from is shown to me
    // THEN  mine reads "My pocket", Maruf's "Their pocket"
    assert.strictEqual(paidFromText(mine, ME_ID), 'My pocket');
    assert.strictEqual(paidFromText(marufs, ME_ID), 'Their pocket');
  });
});
