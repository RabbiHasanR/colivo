import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { entry } from 'colivo-web/tests/helpers/entries';
import EntryStatus from 'colivo-web/components/expenses/entry-status';

module('Integration | Component | expenses/entry-status', function (hooks) {
  setupRenderingTest(hooks);

  test('a rejected entry shows the reason and the note', async function (assert) {
    // GIVEN Maruf's ৳450 of groceries were rejected: the amount doesn't
    //       match, "The receipt shows ৳400"
    // WHEN  its status is shown
    // THEN  it reads "Rejected · Amount doesn't match" with the note under it
    const rejected = entry({
      status: 'rejected',
      decided_by: 'Rabbi Hasan',
      decided_at: '2026-12-12T15:10:00+06:00',
      reject_reason: 'amount_mismatch',
      reject_note: 'The receipt shows ৳400',
    });

    await render(<template><EntryStatus @entry={{rejected}} /></template>);

    assert
      .dom('[data-test-entry-status]')
      .hasText("Rejected · Amount doesn't match");
    assert.dom('[data-test-rejected-note]').hasText('The receipt shows ৳400');
  });
});
