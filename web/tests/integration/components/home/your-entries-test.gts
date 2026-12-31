import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import { ENTRY_ID, MARUF, entry } from 'colivo-web/tests/helpers/entries';
import YourEntries from 'colivo-web/components/home/your-entries';
import { GROCERY_FUND } from 'colivo-web/tests/helpers/funds';

const FUND_IN_ID = '01a1fd00-0000-7000-8000-0000000e0010';

module('Integration | Component | home/your-entries', function (hooks) {
  setupRenderingTest(hooks);

  test('lists my entries someone else rejected or deleted; groceries open their page', async function (assert) {
    // GIVEN Rabbi deleted my ৳450 of groceries as entered twice, and Hijam
    //       rejected my ৳1,000 put in as not received, with a note
    // WHEN  Home shows Your entries
    // THEN  each row says who, what and why, with the note; the groceries
    //       have Details › to their page, the money put in none
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member', { id: MARUF.id });
    this.owner.lookup('service:entries').updates = [
      entry({
        status: 'deleted',
        decided_by: 'Rabbi Hasan',
        delete_reason: 'entered_twice',
      }),
      entry({
        id: FUND_IN_ID,
        kind: 'fund_in',
        amount: '1000.00',
        fund: GROCERY_FUND,
        status: 'rejected',
        decided_by: 'Hijam Shusil',
        reject_reason: 'not_received',
        reject_note: 'Nothing came',
      }),
    ];
    await render(<template><YourEntries /></template>);

    assert.dom('[data-test-your-entries] h2').hasText('Your entries');
    const groceries = `[data-test-entry-update="${ENTRY_ID}"]`;
    const fundIn = `[data-test-entry-update="${FUND_IN_ID}"]`;
    assert
      .dom(groceries)
      .includesText('Rabbi deleted your groceries ৳450 · Entered twice');
    assert.dom(`${groceries} [data-test-entry-update-note]`).doesNotExist();
    assert
      .dom(`${groceries} [data-test-update-details]`)
      .hasAttribute('href', `/expenses/entries/${ENTRY_ID}`);
    assert
      .dom(fundIn)
      .includesText(
        'Hijam rejected your money put in ৳1,000 · Money not received',
      );
    assert
      .dom(`${fundIn} [data-test-entry-update-note]`)
      .hasText('Nothing came');
    assert.dom(`${fundIn} [data-test-update-details]`).doesNotExist();
  });

  test('shows no card when nothing of mine was rejected or deleted', async function (assert) {
    // GIVEN none of my entries were rejected or deleted
    // WHEN  Home shows Your entries
    // THEN  there is no card
    this.owner.lookup('service:entries').updates = [];
    await render(<template><YourEntries /></template>);

    assert.dom('[data-test-your-entries]').doesNotExist();
  });
});
