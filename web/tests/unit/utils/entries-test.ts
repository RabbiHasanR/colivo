import { module, test } from 'qunit';
import {
  SOURCE_FILTERS,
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
  const given = [
    // [the case, the entry's pocket part of ৳450, its Paid from]
    ['all from the money given', '0.00', 'Grocery money given'],
    ['with the pocket', '50.00', 'Grocery money given + pocket'],
  ] as const;
  for (const [name, pocketPart, words] of given) {
    test(`Paid from and the source filter read grocery money given (${name})`, function (assert) {
      // GIVEN Maruf's ৳450 of groceries paid from money given to him, with
      //       ৳${pocketPart} from his pocket; and my own from my pocket
      // WHEN  Paid from is shown, and the rows are filtered by given money
      // THEN  it reads "${words}"; the filter offers Grocery money given
      //       and keeps only Maruf's
      const marufsGiven = entry({
        id: 'marufs-given',
        pocket_part: pocketPart,
        shared_from: 'given',
      });

      assert.strictEqual(paidFromText(marufsGiven, ME_ID), words);
      assert.deepEqual(
        SOURCE_FILTERS.map((each) => each.label),
        ['Any source', 'Own pocket', 'Grocery fund', 'Grocery money given'],
      );
      assert.deepEqual(
        filterEntries([mine, marufsGiven, hijams], {
          ...any,
          source: 'given',
        }).map((each) => each.id),
        ['marufs-given'],
      );
    });
  }
});
