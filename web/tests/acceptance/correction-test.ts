import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, triggerEvent, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import {
  type CorrectionFields,
  type Entry,
  CORRECTION_ID,
  ENTRY_ID,
  MARUF,
  correctEntryApi,
  correctionEntry,
  entry,
  entryApi,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';

module('Acceptance | correction', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: a member sends a correction and the owner confirms it',
    async function (assert) {
      // GIVEN Maruf's (a member) confirmed ৳340 of eggs and bread
      // WHEN  on its page he presses Send correction, types ৳430, adds the
      //       new receipt and "Receipt says 430" and sends it; he logs out,
      //       Rabbi (owner) logs in and confirms it from Home's Needs you,
      //       then opens the old entry
      // THEN  one correction is sent; the page reads "Correction pending ·
      //       ৳430"; Needs you reads `Maruf sent a correction "Eggs, bread"
      //       ৳340 → ৳430`; the old entry reads "Corrected · see the
      //       current one ›"
      const eggs = entry({
        amount: '340.00',
        pocket_part: '340.00',
        note: 'Eggs, bread',
        status: 'confirmed',
        decided_by: 'Rabbi Hasan',
        can_correct: true,
        history: [],
      });
      const correction = correctionEntry({ history: [] });
      let current: Entry = eggs;
      const sent: CorrectionFields[] = [];
      worker.use(
        loggedInAs('member', MARUF),
        ...uploadsApi(),
        http.get(`*/api/v1/entries/${ENTRY_ID}`, () =>
          HttpResponse.json({ success: true, message: 'Entry', data: current }),
        ),
        correctEntryApi(() => {
          current = {
            ...eggs,
            can_correct: false,
            pending_correction: { id: CORRECTION_ID, amount: '430.00' },
          };
          return correction;
        }, sent),
        http.post('*/api/v1/auth/log-out', () => {
          worker.use(notLoggedIn);
          return HttpResponse.json({ success: true, message: 'Logged out' });
        }),
      );

      await visit(`/expenses/entries/${ENTRY_ID}`);
      await click('[data-test-correct-entry]');
      await fillIn('[data-test-groceries-amount]', '430');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await fillIn('[data-test-groceries-reason]', 'Receipt says 430');
      await click('[data-test-save-groceries]');

      assert.strictEqual(sent.length, 1);
      assert
        .dom('[data-test-entry-status]')
        .hasText('Correction pending · ৳430');

      worker.use(
        waitingEntriesApi([{ ...correction, can_confirm: true }]),
        entryApi({ ...correction, status: 'confirmed' }),
        http.post(`*/api/v1/entries/${CORRECTION_ID}/confirm`, () => {
          current = {
            ...eggs,
            can_correct: false,
            status: 'replaced',
            replaced_by: CORRECTION_ID,
          };
          return HttpResponse.json({
            success: true,
            message: 'Entry confirmed',
            data: {
              ...correction,
              status: 'confirmed',
              funds: null,
              spendable_by: null,
            },
          });
        }),
      );
      await click('[data-test-log-out]');
      // Rabbi logs in on this computer.
      worker.use(loggedInAs('owner'));
      await visit('/');
      assert
        .dom(`[data-test-waiting-entry="${CORRECTION_ID}"]`)
        .includesText('Maruf sent a correction "Eggs, bread" ৳340 → ৳430');
      await click(`[data-test-confirm-entry="${CORRECTION_ID}"]`);
      await visit(`/expenses/entries/${ENTRY_ID}`);

      assert
        .dom('[data-test-current-version]')
        .hasText('Corrected · see the current one ›');
    },
  );
});
