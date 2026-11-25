import { module, test } from 'qunit';
import { click, fillIn, find, render } from '@ember/test-helpers';
import { tracked } from '@glimmer/tracking';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import ContactMethodsEditor from 'colivo-web/components/contacts/contact-methods-editor';
import { withAPhone, type MethodDraft } from 'colivo-web/utils/contacts';

/** Holds the editor's list, as a form does. */
class Host {
  @tracked methods: MethodDraft[] = withAPhone([]);
  change = (methods: MethodDraft[]) => (this.methods = methods);
}

module(
  'Integration | Component | contacts/contact-methods-editor',
  function (hooks) {
    setupRenderingTest(hooks);

    test('"+ Add phone" adds a row, × removes one, and Primary moves', async function (assert) {
      // GIVEN the editor with one empty phone row, primary
      // WHEN  the owner types a phone, adds a second, makes it primary, then
      //       removes the first
      // THEN  rows come and go, and one phone stays primary throughout
      const host = new Host();
      await render(
        <template>
          <ContactMethodsEditor
            @methods={{host.methods}}
            @onChange={{host.change}}
          />
        </template>,
      );

      await fillIn('[data-test-method-value="phone-0"]', '01711-234567');
      await click('[data-test-add-phone]');
      assert.dom('[data-test-method-row^="phone-"]').exists({ count: 2 });
      assert.dom('[data-test-method-primary="phone-0"]').isChecked();
      await click('[data-test-method-primary="phone-1"]');
      assert.dom('[data-test-method-primary="phone-0"]').isNotChecked();
      assert.deepEqual(
        host.methods.map((each) => each.is_primary),
        [false, true],
        'only the chosen phone is primary',
      );
      await fillIn('[data-test-method-value="phone-1"]', '01811-765432');
      await click('[data-test-method-remove="phone-0"]');

      assert.deepEqual(
        host.methods.map((each) => [each.value, each.is_primary]),
        [['01811-765432', true]],
      );
    });

    test('typing in a phone keeps the focus in that box', async function (assert) {
      // GIVEN the editor with one empty phone row
      // WHEN  the owner types "01" into the phone
      // THEN  the same box is still there and still has the focus
      const host = new Host();
      await render(
        <template>
          <ContactMethodsEditor
            @methods={{host.methods}}
            @onChange={{host.change}}
          />
        </template>,
      );
      const box = find('[data-test-method-value="phone-0"]');

      await fillIn('[data-test-method-value="phone-0"]', '01');

      assert.strictEqual(find('[data-test-method-value="phone-0"]'), box);
      assert.dom('[data-test-method-value="phone-0"]').isFocused();
    });
  },
);
