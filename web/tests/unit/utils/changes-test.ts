import { module, test } from 'qunit';
import { changedFields } from 'colivo-web/utils/changes';

module('Unit | Utils | changes', function () {
  test('changedFields gives only the fields that differ', function (assert) {
    // GIVEN Our Flat as saved, and the form's values after editing
    // WHEN  the changes are worked out: once with a new address and the same
    //       phones, once with nothing changed
    // THEN  only the address comes back the first time; nothing the second
    const saved: { name: string; address: string | null; phones: string[] } = {
      name: 'Our Flat',
      address: null,
      phones: ['01711-234567'],
    };

    const edited = changedFields(saved, {
      ...saved,
      address: 'House 12',
      phones: ['01711-234567'],
    });

    assert.deepEqual(edited, { address: 'House 12' });
    assert.deepEqual(changedFields(saved, { ...saved }), {});
  });

  test('extra spaces are no change, nor are spaces and dashes in a phone', function (assert) {
    // GIVEN Rabbi Hasan with the phone 01711-234567, as saved
    // WHEN  each is typed again with other spacing, or really changed
    // THEN  only a different value counts as a change
    const phone = (value: string) => [{ kind: 'phone', value, label: null }];
    const saved = { name: 'Rabbi Hasan', methods: phone('01711-234567') };

    for (const name of ['Rabbi Hasan ', '  Rabbi Hasan', 'Rabbi   Hasan']) {
      assert.deepEqual(changedFields(saved, { ...saved, name }), {}, name);
    }
    for (const value of ['01711 234567', '01711234567', ' 01711-234-567 ']) {
      const methods = phone(value);
      assert.deepEqual(changedFields(saved, { ...saved, methods }), {}, value);
    }
    assert.deepEqual(
      changedFields(saved, {
        name: 'RabbiHasan',
        methods: phone('01711-234568'),
      }),
      { name: 'RabbiHasan', methods: phone('01711-234568') },
    );
  });
});
