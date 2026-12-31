import { module, test } from 'qunit';
import { click, fillIn, findAll, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  ENTRY_ID,
  REFUND_ID,
  type RejectFields,
  decideEntryApi,
  entriesApi,
  entriesMonth,
  entry,
  summaryApi,
  refundEntry,
} from 'colivo-web/tests/helpers/entries';
import EntryActions from 'colivo-web/components/expenses/entry-actions';
import EntryStatus from 'colivo-web/components/expenses/entry-status';

module('Integration | Component | expenses/entry-actions', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks, summaryApi());

  const cases = [
    // [case, what the API says I may do, the buttons]
    ['waiting for me', { can_confirm: true }, ['Confirm', 'Reject']],
    ['mine, waiting', { can_withdraw: true }, ['Withdraw']],
    ['anything else', {}, []],
  ] as const;
  for (const [name, may, buttons] of cases) {
    test(`a row shows what I may do with the entry (${name})`, async function (assert) {
      // GIVEN an entry the API says I may: ${JSON.stringify(may)}
      // WHEN  its row's actions are shown
      // THEN  they are: ${buttons.join(', ') || 'none'}
      const shown = entry(may);

      await render(<template><EntryActions @entry={{shown}} /></template>);

      assert.deepEqual(
        findAll('button').map((button) => button.textContent?.trim()),
        [...buttons],
      );
    });
  }

  for (const kind of ['fund_in', 'bill'] as const) {
    test(`the reject dialog says the sender can fix it and send it again (${kind})`, async function (assert) {
      // GIVEN Maruf's ${kind} waits for me
      // WHEN  I press Reject
      // THEN  the dialog says nothing is counted, and Maruf sees the reason
      //       and can fix it and send it again
      const waiting = entry({ kind, can_confirm: true });
      await render(<template><EntryActions @entry={{waiting}} /></template>);

      await click(`[data-test-reject-entry="${ENTRY_ID}"]`);

      assert
        .dom('[data-test-reject-line]')
        .hasText(
          'Nothing is counted. Maruf sees your reason and can fix it and send it again.',
        );
    });
  }

  test('Reject sends the chosen reason and note', async function (assert) {
    // GIVEN Maruf's ৳450 of groceries wait for me
    // WHEN  I press Reject, choose "Receipt not clear", write "Blurry photo"
    //       and press "Reject and tell Maruf"
    // THEN  the dialog said nothing is counted; one reject is sent with the
    //       reason and the note, and the dialog closes
    const rejected: RejectFields[] = [];
    worker.use(
      decideEntryApi(
        entry({ status: 'rejected', reject_reason: 'receipt_unclear' }),
        rejected,
      ),
    );
    const waiting = entry({ can_confirm: true });
    await render(<template><EntryActions @entry={{waiting}} /></template>);

    await click(`[data-test-reject-entry="${ENTRY_ID}"]`);
    assert
      .dom('[data-test-reject-dialog] [data-test-reject-line]')
      .hasText(
        'Nothing is counted. Maruf sees your reason and can fix it and send it again.',
      );
    await click('[data-test-reject-reason="receipt_unclear"]');
    await fillIn('[data-test-reject-note]', 'Blurry photo');
    await click('[data-test-reject-send]');

    assert.dom('[data-test-reject-send]').doesNotExist('the dialog has closed');
    assert.deepEqual(rejected, [
      { reason: 'receipt_unclear', note: 'Blurry photo' },
    ]);
  });

  test('Cancel in the reject dialog sends nothing', async function (assert) {
    // GIVEN Maruf's ৳450 of groceries wait for me
    // WHEN  I press Reject, then Cancel
    // THEN  nothing is sent and the dialog closes
    const log = requestLog();
    worker.use(log.handler);
    const waiting = entry({ can_confirm: true });
    await render(<template><EntryActions @entry={{waiting}} /></template>);

    await click(`[data-test-reject-entry="${ENTRY_ID}"]`);
    await click('[data-test-reject-dialog] [data-test-form-cancel]');

    assert.deepEqual(await log.sent(), []);
    assert.dom('[data-test-reject-dialog]').doesNotExist();
  });

  test('Withdraw on my waiting entry shows it withdrawn, with nothing read again', async function (assert) {
    // GIVEN December lists my ৳450 of groceries, waiting
    // WHEN  I press Withdraw on it
    // THEN  one withdraw is sent; its row reads Withdrawn, with no actions
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [entry({ can_withdraw: true })] })),
      decideEntryApi(entry({ status: 'withdrawn', decided_by: 'Maruf' })),
    );
    const entries = this.owner.lookup('service:entries');
    await entries.readMonth();
    const mine = entries.month!.entries[0]!;
    await render(
      <template>
        <EntryStatus @entry={{mine}} />
        <EntryActions @entry={{mine}} />
      </template>,
    );
    log.clear();

    await click(`[data-test-withdraw-entry="${ENTRY_ID}"]`);

    assert.deepEqual(await log.sent(), [`POST entries/${ENTRY_ID}/withdraw`]);
    assert.dom('[data-test-entry-status]').hasText('Withdrawn');
    assert.dom('button').doesNotExist();
  });

  const refusals = [
    // [case, the button, the entry, status, the API's words]
    [
      'not the confirmer',
      'confirm',
      { can_confirm: true },
      403,
      'Only the owner or a manager confirms this.',
    ],
    ['gone', 'confirm', { can_confirm: true }, 404, 'Entry not found.'],
    [
      'no longer waiting',
      'withdraw',
      { can_withdraw: true },
      409,
      'This entry is already confirmed.',
    ],
  ] as const;
  for (const [name, action, may, status, words] of refusals) {
    test(`a row shows why the API refused its action (${name})`, async function (assert) {
      // GIVEN the API refuses to ${action} Maruf's entry (${status})
      // WHEN  I press ${action} on its row
      // THEN  the row shows the API's words
      worker.use(
        http.post(`*/api/v1/entries/:id/${action}`, () =>
          HttpResponse.json(
            { success: false, message: words, errors: [words] },
            { status },
          ),
        ),
      );
      const shown = entry(may);
      await render(<template><EntryActions @entry={{shown}} /></template>);

      await click(`[data-test-${action}-entry="${ENTRY_ID}"]`);

      assert.dom('[data-test-entry-error]').hasText(words);
    });
  }

  test('a refund is confirmed, or answered Not received for its payer to record again', async function (assert) {
    // GIVEN Rabbi's ৳2,000 refund waits for me
    // WHEN  its actions show, and I press Not received
    // THEN  they are Confirm and Not received; the dialog says what is
    //       rejected, starts at "Money not received" and doesn't offer
    //       Rabbi to fix it and send it again
    const refund = refundEntry({ can_confirm: true });
    await render(<template><EntryActions @entry={{refund}} /></template>);
    assert.deepEqual(
      findAll('button').map((button) => button.textContent?.trim()),
      ['Confirm', 'Not received'],
    );

    await click(`[data-test-reject-entry="${REFUND_ID}"]`);

    assert
      .dom('[data-test-rejecting]')
      .hasText('Rejecting a refund of ৳2,000 from Rabbi');
    assert.dom('[data-test-reject-reason="not_received"] input').isChecked();
    assert
      .dom('[data-test-reject-line]')
      .hasText(
        'Nothing is counted. Rabbi Hasan sees your reason on the entry.',
      );
  });
});
