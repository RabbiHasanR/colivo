import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import Dialog from 'colivo-web/components/ui/dialog';

module('Integration | Component | ui/dialog', function (hooks) {
  setupRenderingTest(hooks);

  test('the × at the top right closes it', async function (assert) {
    // GIVEN an open popup
    // WHEN  its × is pressed
    // THEN  it is told to close; the × is named "Close" for screen readers
    let closed = 0;
    const onClose = () => (closed += 1);
    await render(
      <template>
        <Dialog @title="Remove Room A?" @onClose={{onClose}}>Sure?</Dialog>
      </template>,
    );

    assert.dom('dialog [data-test-dialog-close]').hasAria('label', 'Close');
    await click('[data-test-dialog-close]');

    assert.strictEqual(closed, 1);
  });
});
