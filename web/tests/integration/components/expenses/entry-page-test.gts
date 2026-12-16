import { module, test } from 'qunit';
import { click, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { uploadsApi, viewUrl } from 'colivo-web/tests/helpers/files';
import {
  RECEIPT_ID,
  entry,
  historyRow,
} from 'colivo-web/tests/helpers/entries';
import EntryPage from 'colivo-web/components/expenses/entry-page';

module('Integration | Component | expenses/entry-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  const texts = (selector: string) =>
    findAll(selector).map((each) =>
      each.textContent?.replace(/\s+/g, ' ').trim(),
    );

  test("the page shows the entry's facts, its receipt and its status", async function (assert) {
    // GIVEN Maruf's ৳480 of rice and oil on 12 Oct, priced, with a
    //       receipt; rejected: the amount doesn't match, "The receipt
    //       shows ৳450"
    // WHEN  I open it
    // THEN  it reads "Grocery entry · October", "Rice, Oil" as its title,
    //       ৳480, "12 Oct 2026 · bought by Maruf · paid from their
    //       pocket", each item with its price, and its status with the
    //       reason and note; Open receipt opens it in a new tab
    worker.use(...uploadsApi());
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      occurred_on: '2026-10-12',
      amount: '480.00',
      pocket_part: '480.00',
      note: null,
      lines: [
        { name: 'Rice', price: '300.00' },
        { name: 'Oil', price: '180.00' },
      ],
      status: 'rejected',
      decided_by: 'Hijam Shusil',
      decided_at: '2026-10-12T15:10:00Z',
      reject_reason: 'amount_mismatch',
      reject_note: 'The receipt shows ৳450',
      history: [],
    });
    const tab = { location: { href: '' } };
    const realOpen = window.open.bind(window);
    window.open = (() => tab) as unknown as typeof window.open;

    await render(<template><EntryPage /></template>);
    try {
      await click('[data-test-open-receipt]');
    } finally {
      window.open = realOpen;
    }

    assert.dom('[data-test-entry-eyebrow]').hasText('Grocery entry · October');
    assert.dom('[data-test-entry-title]').hasText('Rice, Oil');
    assert.dom('[data-test-entry-amount]').hasText('৳480');
    assert
      .dom('[data-test-entry-facts]')
      .hasText('12 Oct 2026 · bought by Maruf · paid from their pocket');
    assert.deepEqual(texts('[data-test-entry-line]'), [
      'Rice ৳300',
      'Oil ৳180',
    ]);
    assert
      .dom('[data-test-entry-status]')
      .hasText("Rejected · Amount doesn't match");
    assert.dom('[data-test-rejected-note]').hasText('The receipt shows ৳450');
    assert.strictEqual(tab.location.href, viewUrl(RECEIPT_ID));
  });

  test('History lists when, who, what changed and why, latest first', async function (assert) {
    // GIVEN Maruf created his groceries at 8:40 pm on 12 Oct, edited the
    //       amount from ৳1,420 to ৳1,240 at 9:02 pm ("typo"), and Hijam
    //       rejected them at 9:30 pm: the amount doesn't match, "Short by
    //       ৳20"
    // WHEN  I open the entry
    // THEN  History's columns are When, Who, Change and Reason, and its
    //       rows read latest first, as the API lists them
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      occurred_on: '2026-10-12',
      history: [
        historyRow({
          at: '2026-10-12T15:30:00Z',
          by: 'Hijam Shusil',
          action: 'rejected',
          reason: 'amount_mismatch',
          note: 'Short by ৳20',
        }),
        historyRow({
          at: '2026-10-12T15:02:00Z',
          action: 'edited',
          changes: [{ field: 'amount', old: '1420.00', new: '1240.00' }],
          note: 'typo',
        }),
        historyRow({ at: '2026-10-12T14:40:00Z' }),
      ],
    });

    await render(<template><EntryPage /></template>);

    assert.deepEqual(texts('[data-test-history] thead th'), [
      'When',
      'Who',
      'Change',
      'Reason',
    ]);
    const rows = findAll('[data-test-history-row]').map((row) =>
      [...row.children].map((cell) =>
        cell.textContent?.replace(/\s+/g, ' ').trim(),
      ),
    );
    assert.deepEqual(rows, [
      [
        '12 Oct, 9:30 pm',
        'Hijam',
        'Rejected',
        'Amount doesn\'t match · "Short by ৳20"',
      ],
      ['12 Oct, 9:02 pm', 'Maruf', 'Amount ৳1,420 → ৳1,240', '"typo"'],
      ['12 Oct, 8:40 pm', 'Maruf', 'Created', ''],
    ]);
  });

  test('the page offers what I may do with the entry, and nothing else', async function (assert) {
    // GIVEN an entry I may edit and delete, one waiting for me, one I may
    //       withdraw, and one I may do nothing with
    // WHEN  each is open
    // THEN  Edit, Delete, Confirm and Reject, and Withdraw show only when
    //       the API says I may
    const buttons = [
      '[data-test-edit-entry]',
      '[data-test-delete-entry]',
      '[data-test-confirm-entry]',
      '[data-test-reject-entry]',
      '[data-test-withdraw-entry]',
    ];
    const cases = [
      {
        may: { can_edit: true, can_delete: true },
        shown: ['[data-test-edit-entry]', '[data-test-delete-entry]'],
      },
      {
        may: { can_confirm: true },
        shown: ['[data-test-confirm-entry]', '[data-test-reject-entry]'],
      },
      { may: { can_withdraw: true }, shown: ['[data-test-withdraw-entry]'] },
      { may: {}, shown: [] },
    ];
    this.owner.lookup('service:session').me = me('member');
    const entries = this.owner.lookup('service:entries');

    for (const { may, shown } of cases) {
      entries.opened = entry({ ...may, history: [] });
      await render(<template><EntryPage /></template>);

      assert.deepEqual(
        buttons.filter((button) => document.querySelector(button)),
        shown,
        JSON.stringify(may),
      );
    }
  });
});
