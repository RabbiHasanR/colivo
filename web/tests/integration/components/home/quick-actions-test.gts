import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { me } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  type GroceryFields,
  entriesApi,
  entriesMonth,
  entry,
  saveGroceriesApi,
  spends,
} from 'colivo-web/tests/helpers/entries';
import { mealMonth, mealMonthApi } from 'colivo-web/tests/helpers/meals';
import { member, membersApi, owner } from 'colivo-web/tests/helpers/members';
import QuickActions from 'colivo-web/components/home/quick-actions';

module('Integration | Component | home/quick-actions', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('Add groceries opens the form in a dialog; only the owner or a manager chooses who bought them', async function (assert) {
    // GIVEN the owner, a manager or a member is on Home
    // WHEN  they press Quick actions → Add groceries
    // THEN  the Add groceries dialog opens; the owner and a manager get
    //       Bought by, from the members; a member gets none
    worker.use(...membersApi([owner, member()]), entriesApi());
    for (const role of ['owner', 'manager'] as const) {
      this.owner.lookup('service:session').me = me(role);
      await render(<template><QuickActions /></template>);

      assert.dom('[data-test-quick-actions] h2').hasText('Quick actions', role);
      await click('[data-test-quick-add-groceries]');

      assert.dom('[data-test-add-groceries-dialog]').exists(role);
      assert
        .dom('[data-test-groceries-bought-by]')
        .includesText('Maruf', `${role} chooses from the members`);
    }

    this.owner.lookup('service:session').me = me('member');
    await render(<template><QuickActions /></template>);
    await click('[data-test-quick-add-groceries]');

    assert.dom('[data-test-add-groceries-dialog]').exists('member');
    assert.dom('[data-test-groceries-bought-by]').doesNotExist('member');
  });

  const readers = [
    // [who opens Add groceries, what opening it reads]
    ['owner', ['GET entries', 'GET members']],
    ['manager', ['GET entries', 'GET members']],
    ['member', ['GET entries']],
  ] as const;
  for (const [role, reads] of readers) {
    test(`Add groceries reads what I can spend only when it opens (${role})`, async function (assert) {
      // GIVEN I (${role}) can spend ৳1,550 of the grocery fund
      // WHEN  Home shows Quick actions, then I press Add groceries
      // THEN  nothing is read until then; opening it reads the entries,
      //       and the members for the owner and managers; Paid from offers
      //       Grocery fund (৳1,550)
      const log = requestLog();
      const mine = me(role);
      worker.use(
        log.handler,
        ...membersApi([owner]),
        entriesApi(
          entriesMonth({
            spendable_by: [
              spends(mine.membership, { grocery_fund: '1550.00' }),
            ],
          }),
        ),
      );
      this.owner.lookup('service:session').me = mine;
      await render(<template><QuickActions /></template>);
      assert.deepEqual(await log.sent(), [], 'closed');

      await click('[data-test-quick-add-groceries]');

      assert.deepEqual((await log.sent()).sort(), [...reads]);
      assert
        .dom('[data-test-groceries-paid-from]')
        .includesText('Grocery fund (৳1,550)');
    });
  }

  test('saving closes the dialog; a refusal shows in it and it stays open', async function (assert) {
    // GIVEN Maruf (a member) opened Quick actions → Add groceries
    // WHEN  he saves ৳450 of groceries with a receipt, and the API saves
    //       them, or refuses them (400)
    // THEN  saved, the groceries were sent and the dialog closes; refused,
    //       the dialog stays open with the API's message
    const sent: GroceryFields[] = [];
    this.owner.lookup('service:session').me = me('member');
    const fillAndSave = async () => {
      await click('[data-test-quick-add-groceries]');
      await fillIn('[data-test-groceries-date]', '2026-12-12');
      await fillIn('[data-test-groceries-amount]', '450');
      await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-groceries]');
    };
    worker.use(
      ...uploadsApi(),
      entriesApi(),
      saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
      mealMonthApi(mealMonth()),
    );
    await render(<template><QuickActions /></template>);

    await fillAndSave();

    assert.strictEqual(sent.length, 1, 'sent');
    assert
      .dom('[data-test-add-groceries-dialog]')
      .doesNotExist('saved: closed');

    worker.use(
      http.post('*/api/v1/entries/groceries', () =>
        HttpResponse.json(
          { success: false, message: "Groceries can't be dated after today." },
          { status: 400 },
        ),
      ),
    );
    await fillAndSave();

    assert.dom('[data-test-add-groceries-dialog]').exists('refused: open');
    assert
      .dom('[data-test-groceries-error]')
      .hasText("Groceries can't be dated after today.");
  });

  test('Quick actions has Bills to pay for every role', async function (assert) {
    // GIVEN the owner, a manager or a member is on Home
    // WHEN  Quick actions shows
    // THEN  it links to Bills to pay
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    for (const role of ['owner', 'manager', 'member'] as const) {
      this.owner.lookup('service:session').me = me(role);
      await render(<template><QuickActions /></template>);

      assert
        .dom('[data-test-quick-bills-to-pay]')
        .hasAttribute('href', '/bills-to-pay', role);
    }
  });
});
