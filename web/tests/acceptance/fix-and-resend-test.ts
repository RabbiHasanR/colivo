import { module, test } from 'qunit';
import { click, fillIn, triggerEvent, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  type FundInEditFields,
  type GroceryEditFields,
  ENTRY_ID,
  HIJAM,
  MARUF,
  RECEIPT_ID,
  editEntryApi,
  entry,
  entryApi,
  historyRow,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  fundsApi,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';

module('Acceptance | fix and resend', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: a member fixes a rejected payment and sends it again',
    async function (assert) {
      // GIVEN Maruf's ৳3,887.50 rent he paid Hijam, which Hijam rejected as
      //       "Amount doesn't match"
      // WHEN  he opens it, presses Fix and send again, makes it ৳4,000, adds a
      //       new receipt and presses Send again
      // THEN  the edit sends ৳4,000 with the new receipt; the page reads
      //       Waiting, and its history shows Sent again over Rejected
      const created = historyRow();
      const rejectedRow = historyRow({
        action: 'rejected',
        by: HIJAM.name,
        reason: 'amount_mismatch',
      });
      const rejected = entry({
        kind: 'fund_in',
        amount: '3887.50',
        pocket_part: '3887.50',
        fund: 'home',
        holder: HIJAM,
        paid_for: 'rent',
        method: 'bkash',
        note: null,
        receipt_id: '01a1fd00-0000-7000-8000-0000000f00aa',
        status: 'rejected',
        decided_by: HIJAM.name,
        reject_reason: 'amount_mismatch',
        can_edit: true,
        can_withdraw: true,
        history: [rejectedRow, created],
      });
      const sentAgain = entry({
        ...rejected,
        amount: '4000.00',
        pocket_part: '4000.00',
        receipt_id: RECEIPT_ID,
        status: 'waiting',
        decided_by: null,
        reject_reason: null,
        waiting_for: HIJAM,
        history: [
          historyRow({
            action: 'sent_again',
            changes: [
              { field: 'amount', old: '3887.50', new: '4000.00' },
              { field: 'receipt', old: 'old', new: 'new' },
            ],
          }),
          rejectedRow,
          created,
        ],
      });
      const sent: Array<GroceryEditFields | FundInEditFields> = [];
      worker.use(
        loggedInAs('member', MARUF),
        ...uploadsApi(),
        ...fundsApi([
          groceryFund(),
          homeFund({ holders: [holder(HIJAM, '0.00')] }),
        ]),
        entryApi(rejected),
        editEntryApi(sentAgain, sent),
      );

      await visit(`/expenses/entries/${ENTRY_ID}`);
      await click('[data-test-fix-entry]');
      await fillIn('[data-test-payment-amount]', '4000');
      await triggerEvent('[data-test-payment-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-payment]');

      assert.deepEqual(
        sent.map((each) => [each.amount, each.receipt_id]),
        [['4000', RECEIPT_ID]],
      );
      assert.dom('[data-test-entry-status]').hasText('Waiting');
      assert
        .dom('[data-test-history-row]:nth-child(1)')
        .includesText('Sent again');
      assert
        .dom('[data-test-history-row]:nth-child(2)')
        .includesText('Rejected');
    },
  );
});
