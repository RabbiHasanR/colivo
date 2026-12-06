import { module, test } from 'qunit';
import { byName, initials } from 'colivo-web/utils/names';

module('Unit | Utils | names', function () {
  test('initials are the first letters of the first and last name', function (assert) {
    // GIVEN a person's name
    // WHEN  it is shown as an avatar
    // THEN  it reads as one or two capital letters, as on WebHomeEmpty.html
    const cases: Array<[string, string]> = [
      ['Rabbi Hasan', 'RH'],
      ['Maruf', 'M'],
      ['  hijam  ahmed shusil ', 'HS'],
    ];

    for (const [name, shown] of cases) {
      assert.strictEqual(initials(name), shown, name);
    }
  });

  test('byName sorts A to Z whatever the capitals, leaving the list as it was', function (assert) {
    // GIVEN Rabbi, maruf (in small letters) and Hijam, in that order
    // WHEN  they are sorted by name
    // THEN  they are Hijam, maruf, Rabbi, and the list given is unchanged
    const people = [{ name: 'Rabbi' }, { name: 'maruf' }, { name: 'Hijam' }];

    const sorted = byName(people);

    const names = (list: typeof people) => list.map((each) => each.name);
    assert.deepEqual(names(sorted), ['Hijam', 'maruf', 'Rabbi']);
    assert.deepEqual(names(people), ['Rabbi', 'maruf', 'Hijam']);
  });
});
