import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import Avatar from 'colivo-web/components/ui/avatar';

module('Integration | Component | ui/avatar', function (hooks) {
  setupRenderingTest(hooks);

  test('shows the photo instead of the initials when there is one', async function (assert) {
    // GIVEN Maruf with a profile photo, and Hijam Shusil with none
    // WHEN  their avatars are rendered
    // THEN  Maruf's shows his photo and no initials; Hijam's shows "HS"
    const photo = 'http://storage.test/colivo/view/maruf';
    await render(
      <template>
        <Avatar @name="Maruf" @photoUrl={{photo}} data-test-avatar="Maruf" />
        <Avatar
          @name="Hijam Shusil"
          @photoUrl={{null}}
          data-test-avatar="Hijam"
        />
      </template>,
    );

    assert.dom('[data-test-avatar="Maruf"] img').hasAttribute('src', photo);
    assert.dom('[data-test-avatar="Maruf"]').hasNoText();
    assert.dom('[data-test-avatar="Hijam"]').hasText('HS');
    assert.dom('[data-test-avatar="Hijam"] img').doesNotExist();
  });
});
