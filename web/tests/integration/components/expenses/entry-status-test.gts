import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { CORRECTION_ID, entry } from 'colivo-web/tests/helpers/entries';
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

  test('a deleted entry shows the reason and the note', async function (assert) {
    // GIVEN Maruf's ৳450 of groceries were deleted: entered twice, "Same
    //       as the 11 Dec one"
    // WHEN  its status is shown
    // THEN  it reads "Deleted · Entered twice" with the note under it
    const deleted = entry({
      status: 'deleted',
      decided_by: 'Rabbi Hasan',
      decided_at: '2026-12-12T15:10:00+06:00',
      delete_reason: 'entered_twice',
      delete_note: 'Same as the 11 Dec one',
    });

    await render(<template><EntryStatus @entry={{deleted}} /></template>);

    assert.dom('[data-test-entry-status]').hasText('Deleted · Entered twice');
    assert.dom('[data-test-deleted-note]').hasText('Same as the 11 Dec one');
  });

  test("an entry's money back from its returns reads Returned; ৳0 reads nothing", async function (assert) {
    // GIVEN Maruf's confirmed ৳800 of wire with ৳450 back from its returns,
    //       and his ৳800 of rope with ৳0 back (all of a shop credit used)
    // WHEN  their status is shown, as a Groceries or Bills row and the
    //       entry page show it
    // THEN  the wire reads "Returned ৳450"; the rope reads nothing more
    const wire = entry({ status: 'confirmed', money_back: '450.00' });
    const rope = entry({ status: 'confirmed', money_back: '0.00' });

    await render(
      <template>
        <div data-test-wire><EntryStatus @entry={{wire}} /></div>
        <div data-test-rope><EntryStatus @entry={{rope}} /></div>
      </template>,
    );

    assert
      .dom('[data-test-wire] [data-test-entry-returned]')
      .hasText('Returned ৳450');
    assert.dom('[data-test-rope] [data-test-entry-returned]').doesNotExist();
  });

  test('an entry with a correction waiting reads its amount, linked to it', async function (assert) {
    // GIVEN Maruf's confirmed ৳340 with his correction to ৳430 waiting
    // WHEN  its status is shown
    // THEN  it reads "Correction pending · ৳430" instead of Confirmed,
    //       linked to the correction's page
    const corrected = entry({
      status: 'confirmed',
      pending_correction: { id: CORRECTION_ID, amount: '430.00' },
    });

    await render(<template><EntryStatus @entry={{corrected}} /></template>);

    assert.dom('[data-test-entry-status]').hasText('Correction pending · ৳430');
    assert.dom('a[data-test-pending-correction]').exists();
  });

  test('a replaced version reads Replaced', async function (assert) {
    // GIVEN the version of Maruf's groceries a correction replaced
    // WHEN  its status is shown
    // THEN  it reads "Replaced"
    const replaced = entry({ status: 'replaced', replaced_by: CORRECTION_ID });

    await render(<template><EntryStatus @entry={{replaced}} /></template>);

    assert.dom('[data-test-entry-status]').hasText('Replaced');
  });
});
