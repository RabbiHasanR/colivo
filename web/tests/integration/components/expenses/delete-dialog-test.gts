import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, me } from 'colivo-web/tests/helpers/accounts';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  type DeleteFields,
  deleteEntryApi,
  entry,
} from 'colivo-web/tests/helpers/entries';
import DeleteDialog from 'colivo-web/components/expenses/delete-dialog';

module('Integration | Component | expenses/delete-dialog', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('Delete sends the chosen reason and note, then says it is deleted', async function (assert) {
    // GIVEN Maruf's ৳450 of groceries wait
    // WHEN  I open Delete, choose Wrong amount, write "Was ৳405" and press
    //       Delete
    // THEN  the dialog offers Entered twice, Wrong amount, Wrong date and
    //       Other, and says "It leaves every total. Its history keeps
    //       it."; it sends Wrong amount with the note, then says the
    //       entry is deleted (the page goes on), not just closed
    const sent: DeleteFields[] = [];
    worker.use(
      deleteEntryApi(
        entry({ status: 'deleted', delete_reason: 'wrong_amount' }),
        sent,
      ),
    );
    const waiting = entry({ can_delete: true });
    let closed = 0;
    const close = () => closed++;
    let deleted = 0;
    const onDeleted = () => deleted++;
    await render(
      <template>
        <DeleteDialog
          @entry={{waiting}}
          @onClose={{close}}
          @onDeleted={{onDeleted}}
        />
      </template>,
    );

    assert.deepEqual(
      findAll('[data-test-delete-reason]').map((each) =>
        each.textContent?.trim(),
      ),
      ['Entered twice', 'Wrong amount', 'Wrong date', 'Other'],
    );
    assert
      .dom('[data-test-delete-line]')
      .hasText('It leaves every total. Its history keeps it.');
    await click('[data-test-delete-reason="wrong_amount"]');
    await fillIn('[data-test-delete-note]', 'Was ৳405');
    await click('[data-test-delete-send]');

    assert.deepEqual(sent, [{ reason: 'wrong_amount', note: 'Was ৳405' }]);
    assert.strictEqual(deleted, 1);
    assert.strictEqual(closed, 0);
  });

  test('Cancel sends nothing', async function (assert) {
    // GIVEN the delete dialog is open on Maruf's groceries
    // WHEN  I press Cancel
    // THEN  nothing is sent and the dialog closes
    const log = requestLog();
    worker.use(log.handler);
    const waiting = entry({ can_delete: true });
    let closed = 0;
    const close = () => closed++;
    const deleted = () => assert.ok(false, 'nothing is deleted');
    await render(
      <template>
        <DeleteDialog
          @entry={{waiting}}
          @onClose={{close}}
          @onDeleted={{deleted}}
        />
      </template>,
    );

    await click('[data-test-form-cancel]');

    assert.deepEqual(await log.sent(), []);
    assert.strictEqual(closed, 1);
  });

  const refusals = [
    [
      403,
      'Only the owner or a manager deletes this; its sender only while it waits.',
    ],
    [404, 'Entry not found.'],
    [409, 'This entry is already deleted.'],
  ] as const;
  test("the dialog shows the API's refusal and stays open", async function (assert) {
    // GIVEN an API that refuses the delete (403, 404 or 409)
    // WHEN  I press Delete
    // THEN  the dialog shows the API's words and is not closed
    this.owner.lookup('service:session').me = me('member');
    const waiting = entry({ can_delete: true });
    let closed = 0;
    const close = () => closed++;
    const deleted = () => assert.ok(false, 'nothing is deleted');

    for (const [status, words] of refusals) {
      worker.use(
        // A 403 reads who I am again: my role may have changed.
        loggedInAs('member'),
        http.post('*/api/v1/entries/:id/delete', () =>
          HttpResponse.json(
            { success: false, message: words, errors: [words] },
            { status },
          ),
        ),
      );
      await render(
        <template>
          <DeleteDialog
            @entry={{waiting}}
            @onClose={{close}}
            @onDeleted={{deleted}}
          />
        </template>,
      );

      await click('[data-test-delete-send]');

      assert.dom('[data-test-delete-error]').hasText(words, `${status}`);
    }
    assert.strictEqual(closed, 0);
  });
});
