import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  currentURL,
  fillIn,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import {
  type Entry,
  type ReturnFields,
  ENTRY_ID,
  HIJAM,
  entry,
  entryApi,
  returnEntry,
  saveReturnApi,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';

module('Acceptance | return or exchange', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    'acceptance: a member returns wire for a plug and the owner confirms it',
    async function (assert) {
      // GIVEN Hijam (a member) paid ৳800 for wire on the spot, a Household
      //       bill: ৳300 of home fund money given and ৳500 of his pocket;
      //       it is confirmed
      // WHEN  on its page he presses Return or exchange, gives back ৳800,
      //       took a ৳350 plug instead with its receipt, adds the slip and
      //       sends it; he logs out, Rabbi (owner) logs in and confirms it
      //       from Home's Needs you, then opens the wire
      // THEN  one return is sent: ৳800 back, a ৳350 plug, Wrong item; Money
      //       back reads ৳450; the wire lists it Waiting; Needs you reads
      //       "Hijam Shusil returned ৳800 of a bill · ৳450 back"; once
      //       confirmed the wire reads "Returned ৳450"
      const wire = entry({
        kind: 'bill',
        amount: '800.00',
        pocket_part: '500.00',
        shared_part: '300.00',
        shared_from: 'given',
        fund: 'home',
        member: HIJAM,
        created_by: HIJAM.name,
        note: 'Wire, 10 m',
        bill_category: {
          id: '01a1fd00-0000-7000-8000-0000000bc001',
          name: 'Household',
          bill_class: 'other',
        },
        status: 'confirmed',
        decided_by: 'Rabbi Hasan',
        can_return: true,
        returns: [],
        left_to_return: '800.00',
        pocket_left: '500.00',
        history: [],
      });
      const waiting = returnEntry({ member: HIJAM, created_by: HIJAM.name });
      let current: Entry = wire;
      const sent: ReturnFields[] = [];
      worker.use(
        loggedInAs('member', HIJAM),
        ...uploadsApi(),
        http.get(`*/api/v1/entries/${ENTRY_ID}`, () =>
          HttpResponse.json({ success: true, message: 'Entry', data: current }),
        ),
        saveReturnApi((fields) => {
          current = {
            ...wire,
            can_return: false,
            left_to_return: '0.00',
            returns: [waiting],
          };
          return { ...waiting, id: fields.id };
        }, sent),
        http.post('*/api/v1/auth/log-out', () => {
          worker.use(notLoggedIn);
          return HttpResponse.json({ success: true, message: 'Logged out' });
        }),
      );

      await visit(`/expenses/entries/${ENTRY_ID}`);
      await click('[data-test-return-entry]');
      await fillIn('[data-test-return-returned]', '800');
      await click('[data-test-return-took]');
      await fillIn('[data-test-return-what]', 'Plug, 2-pin');
      await fillIn('[data-test-return-taken]', '350');
      await triggerEvent('[data-test-return-taken-receipt] input', 'change', {
        files: [pngFile('plug.png')],
      });
      await click('[data-test-return-reason="wrong_item"]');
      await triggerEvent('[data-test-return-slip] input', 'change', {
        files: [pngFile('slip.png')],
      });
      assert.dom('[data-test-return-money-back]').hasText('৳450.00');
      await click('[data-test-save-return]');

      assert.deepEqual(
        sent.map((each) => [each.returned, each.taken, each.note, each.reason]),
        [['800', '350', 'Plug, 2-pin', 'wrong_item']],
      );
      assert
        .dom(`[data-test-entry-return="${waiting.id}"]`)
        .includesText('Waiting');

      const toConfirm = { ...waiting, can_confirm: true };
      worker.use(
        waitingEntriesApi([toConfirm]),
        http.post('*/api/v1/entries/:id/confirm', () => {
          const confirmed = { ...waiting, status: 'confirmed' as const };
          current = { ...wire, money_back: '450.00', returns: [confirmed] };
          return HttpResponse.json({
            success: true,
            message: 'Entry confirmed',
            data: { ...confirmed, funds: null, spendable_by: null },
          });
        }),
      );
      await click('[data-test-log-out]');
      // Rabbi logs in on this computer.
      worker.use(loggedInAs('owner'));
      await visit('/');
      assert
        .dom(`[data-test-waiting-entry="${waiting.id}"]`)
        .includesText('Hijam Shusil returned ৳800 of a bill · ৳450 back');
      await click(`[data-test-confirm-entry="${waiting.id}"]`);
      await visit(`/expenses/entries/${ENTRY_ID}`);

      assert.dom('[data-test-entry-returned]').hasText('Returned ৳450');
    },
  );

  test("an entry that can't be returned sends its return page back to the entry", async function (assert) {
    // GIVEN Maruf's waiting ৳450 of groceries, which can't be returned
    // WHEN  its return page is visited
    // THEN  the entry's page opens instead
    worker.use(
      loggedInAs('member'),
      entryApi(entry({ status: 'waiting', can_return: false, history: [] })),
    );

    await visit(`/expenses/entries/${ENTRY_ID}/return`);

    assert.strictEqual(currentURL(), `/expenses/entries/${ENTRY_ID}`);
  });
});
