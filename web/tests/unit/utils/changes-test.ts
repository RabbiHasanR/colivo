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
});
