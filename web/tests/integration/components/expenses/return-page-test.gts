import { module, test } from 'qunit';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { http, HttpResponse } from 'msw';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  type Entry,
  type ReturnFields,
  MARUF,
  entry,
  returnEntry,
  saveReturnApi,
} from 'colivo-web/tests/helpers/entries';
import ReturnPage from 'colivo-web/components/expenses/return-page';
import { GROCERY_FUND } from 'colivo-web/tests/helpers/funds';

/** Maruf's confirmed ৳800 of wire on 12 Dec: ৳300 money given, ৳500 his. */
function wire(fields: Partial<Entry> = {}): Entry {
  return entry({
    amount: '800.00',
    pocket_part: '500.00',
    shared_part: '300.00',
    shared_from: 'given',
    fund: GROCERY_FUND,
    note: 'Wire, 10 m',
    status: 'confirmed',
    decided_by: 'Rabbi Hasan',
    can_return: true,
    returns: [],
    left_to_return: '800.00',
    pocket_left: '500.00',
    ...fields,
  });
}

const NOW = new Date('2026-12-14T06:00:00Z');

module('Integration | Component | expenses/return-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('a member returns wire for a plug and sends it for confirmation', async function (assert) {
    // GIVEN Maruf's confirmed ৳800 of wire, all of it left to return
    // WHEN  he gives back ৳800, took a ৳350 plug with its receipt, picks
    //       Wrong item, adds the slip and presses Send for confirmation
    // THEN  the page says what is left and shows the wire and the shop
    //       credit note; one return is sent with what he typed, dated
    //       today, and the page hands the saved return on
    const sent: ReturnFields[] = [];
    const handed: string[] = [];
    worker.use(
      ...uploadsApi(),
      saveReturnApi((fields) => returnEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member', { id: MARUF.id });
    const original = wire();
    const saved = (each: Entry) => handed.push(each.kind);

    await render(
      <template>
        <ReturnPage @entry={{original}} @now={{NOW}} @onSaved={{saved}} />
      </template>,
    );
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
    assert
      .dom('[data-test-return-left]')
      .hasText('Up to ৳800 left on this entry');
    assert.dom('[data-test-return-original]').includesText('Wire, 10 m');
    assert.dom('[data-test-return-original]').includesText('৳800');
    assert
      .dom('[data-test-return-credit]')
      .includesText('Shop kept the money as credit?');
    assert.dom('[data-test-return-money-back]').hasText('৳450');
    assert.dom('[data-test-save-return]').hasText('Send for confirmation');
    assert
      .dom('[data-test-return-footnote]')
      .hasText(
        'A manager or the owner confirms it. Nothing changes until then, and the original entry stays in its history.',
      );
    await click('[data-test-save-return]');

    const [body] = sent;
    assert.strictEqual(sent.length, 1);
    assert.deepEqual(
      {
        occurred_on: body?.occurred_on,
        returned: body?.returned,
        taken: body?.taken,
        note: body?.note,
        reason: body?.reason,
      },
      {
        occurred_on: '2026-12-14',
        returned: '800',
        taken: '350',
        note: 'Plug, 2-pin',
        reason: 'wrong_item',
      },
    );
    assert.ok(body?.taken_receipt_id, 'the receipt for what was taken');
    assert.ok(body?.receipt_id, 'the slip');
    assert.notEqual(body?.taken_receipt_id, body?.receipt_id);
    assert.deepEqual(handed, ['return']);
  });

  test('the owner saves a return with no footnote', async function (assert) {
    // GIVEN Maruf's confirmed wire, and I am the owner
    // WHEN  I open its return page
    // THEN  the button reads Save return, with no footnote: it is saved
    //       confirmed
    this.owner.lookup('service:session').me = me('owner');
    const original = wire();
    const saved = () => undefined;

    await render(
      <template>
        <ReturnPage @entry={{original}} @onSaved={{saved}} />
      </template>,
    );

    assert.dom('[data-test-save-return]').hasText('Save return');
    assert.dom('[data-test-return-footnote]').doesNotExist();
  });

  test("amounts that can't be sent block the button and say why", async function (assert) {
    // GIVEN Maruf's confirmed ৳800 of wire, all of it left to return
    // WHEN  he gives back ৳850; then ৳300 with a ৳350 plug taken instead
    // THEN  each says why it can't be sent instead of the money back, and
    //       the button reads "Can't send: check the amounts", disabled
    this.owner.lookup('service:session').me = me('member', { id: MARUF.id });
    const original = wire();
    const saved = () => undefined;
    const cases = [
      {
        returned: '850',
        taken: null,
        hint: "Only ৳800 is left on this entry, so you can't return more than that.",
      },
      {
        returned: '300',
        taken: '350',
        hint: 'What you took costs more than you returned. Add the extra as a new entry.',
      },
    ];

    await render(
      <template>
        <ReturnPage @entry={{original}} @onSaved={{saved}} />
      </template>,
    );

    for (const { returned, taken, hint } of cases) {
      await fillIn('[data-test-return-returned]', returned);
      if (taken) {
        await click('[data-test-return-took]');
        await fillIn('[data-test-return-taken]', taken);
      }
      assert.dom('[data-test-return-hint]').hasText(hint);
      assert.dom('[data-test-return-money-back]').doesNotExist();
      assert
        .dom('[data-test-save-return]')
        .hasText("Can't send: check the amounts")
        .isDisabled();
    }
  });

  test("shows the server's refusal and keeps what was typed", async function (assert) {
    // GIVEN Maruf's confirmed ৳800 of wire; meanwhile someone else sent a
    //       return of part of it
    // WHEN  he sends ৳800 back, Not needed, with the slip, and the server
    //       refuses: "Can't return more than is left on this entry."
    // THEN  the refusal shows under the form, ৳800 stays typed and the page
    //       doesn't go on
    const words = "Can't return more than is left on this entry.";
    const handed: string[] = [];
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/:id/returns', () =>
        HttpResponse.json(
          { success: false, message: words, errors: [words] },
          { status: 400 },
        ),
      ),
    );
    this.owner.lookup('service:session').me = me('member', { id: MARUF.id });
    const original = wire();
    const saved = (each: Entry) => handed.push(each.id);

    await render(
      <template>
        <ReturnPage @entry={{original}} @onSaved={{saved}} />
      </template>,
    );
    await fillIn('[data-test-return-returned]', '800');
    await click('[data-test-return-reason="not_needed"]');
    await triggerEvent('[data-test-return-slip] input', 'change', {
      files: [pngFile('slip.png')],
    });
    await click('[data-test-save-return]');

    assert.dom('[data-test-return-error]').hasText(words);
    assert.dom('[data-test-return-returned]').hasValue('800');
    assert.deepEqual(handed, []);
  });

  test('the hint says whether the money back stays in the pocket part or belongs to the fund', async function (assert) {
    // GIVEN Maruf's confirmed ৳800 of wire: ৳300 of grocery money given to
    //       him and ৳500 of his pocket, all of it left to return
    // WHEN  he gives back ৳500; then ৳800
    // THEN  the first says the money back comes out of his pocket part;
    //       the second that the rest belongs to the grocery fund, with him
    //       until he hands it back
    this.owner.lookup('service:session').me = me('member', { id: MARUF.id });
    const original = wire();
    const saved = () => undefined;
    const cases = [
      {
        returned: '500',
        hint: 'The money back comes out of your pocket part first, so you keep the cash and nothing has to be handed over.',
      },
      {
        returned: '800',
        hint: 'Your pocket part is used up, so the rest of the money back belongs to the grocery fund. It shows as money with you until you hand it back to a holder of that fund.',
      },
    ];

    await render(
      <template>
        <ReturnPage @entry={{original}} @onSaved={{saved}} />
      </template>,
    );

    for (const { returned, hint } of cases) {
      await fillIn('[data-test-return-returned]', returned);
      assert.dom('[data-test-return-hint]').hasText(hint);
    }
  });

  test('money back beyond the pocket part goes back to the fund cash a holder holds', async function (assert) {
    // GIVEN Maruf holds the grocery fund and paid ৳800 of wire: ৳300 of the
    //       fund cash he holds and ৳500 of his pocket
    // WHEN  he gives back ৳800
    // THEN  the hint says the rest goes back to the grocery fund cash he
    //       holds
    this.owner.lookup('service:session').me = me('member', { id: MARUF.id });
    const original = wire({ shared_from: 'held' });
    const saved = () => undefined;

    await render(
      <template>
        <ReturnPage @entry={{original}} @onSaved={{saved}} />
      </template>,
    );
    await fillIn('[data-test-return-returned]', '800');

    assert
      .dom('[data-test-return-hint]')
      .hasText(
        'Your pocket part is used up, so the rest of the money back goes back to the grocery fund cash you hold.',
      );
  });
});
