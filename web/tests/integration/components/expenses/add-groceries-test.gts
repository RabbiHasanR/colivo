import { module, test } from 'qunit';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { me } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HIJAM,
  MARUF,
  ME_ID,
  RECEIPT_ID,
  type GroceryFields,
  entry,
  saveGroceriesApi,
} from 'colivo-web/tests/helpers/entries';
import AddGroceries from 'colivo-web/components/expenses/add-groceries';

/** A UUID, as the form makes one for each new entry (NFR-08). */
const UUID =
  /^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

module('Integration | Component | expenses/add-groceries', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("a member's form has no Bought by and sends groceries from their pocket", async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  he adds ৳450 of "Potatoes, onions, eggs" bought on 12 Dec, with
    //       a receipt, and presses Save groceries
    // THEN  the form has no Bought by and says who confirms it; one save is
    //       sent with a new id, the date, amount, items, receipt and his pocket
    const sent: GroceryFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries /></template>);

    assert.dom('[data-test-groceries-bought-by]').doesNotExist();
    assert
      .dom('[data-test-groceries-who-confirms]')
      .hasText('The owner or a manager confirms it before it counts.');
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.true(UUID.test(id), `${id} is a UUIDv7`);
    assert.deepEqual(fields, {
      occurred_on: '2026-12-12',
      amount: '450',
      items: 'Potatoes, onions, eggs',
      receipt_id: RECEIPT_ID,
      paid_from: 'pocket',
    });
  });

  const staff = [
    ['owner', 'As the owner your entry is saved right away.'],
    ['manager', 'As a manager your entry is saved right away.'],
  ] as const;
  for (const [role, line] of staff) {
    test(`the ${role}'s form has Bought by, me first, and records for anyone`, async function (assert) {
      // GIVEN the home's current members: Maruf, Hijam and me (the ${role})
      // WHEN  I add groceries bought by Maruf
      // THEN  Bought by lists me first, then the others A to Z; the form
      //       says mine are saved right away and Maruf paid from his
      //       pocket; the save names Maruf
      const sent: GroceryFields[] = [];
      worker.use(
        ...uploadsApi(),
        saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
      );
      this.owner.lookup('service:session').me = me(role);
      const members = [MARUF, HIJAM, { id: ME_ID, name: 'Rabbi Hasan' }];
      await render(<template><AddGroceries @members={{members}} /></template>);

      assert.deepEqual(
        [
          ...document.querySelectorAll(
            '[data-test-groceries-bought-by] option',
          ),
        ].map((option) => option.textContent?.trim()),
        ['Rabbi Hasan', 'Hijam Shusil', 'Maruf'],
      );
      assert.dom('[data-test-groceries-who-confirms]').hasText(line);
      await fillIn('[data-test-groceries-bought-by]', MARUF.id);
      assert
        .dom('[data-test-groceries-paid-from] option:checked')
        .hasText('Their pocket');
      await fillIn('[data-test-groceries-amount]', '450');
      await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-groceries]');

      assert.strictEqual(sent[0]?.member_id, MARUF.id);
    });
  }

  test('Save asks for the receipt until one is uploaded', async function (assert) {
    // GIVEN Maruf filled in ৳450 of "Potatoes, onions, eggs"
    // WHEN  he presses Save groceries without a receipt
    // THEN  nothing is sent and the form asks for the receipt
    const log = requestLog();
    worker.use(log.handler);
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries /></template>);
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');

    await click('[data-test-save-groceries]');

    assert.deepEqual(await log.sent(), []);
    assert
      .dom('[data-test-receipt-error]')
      .hasText('Add a receipt, screenshot or photo.');
  });
});
