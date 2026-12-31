import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  type GroceryFields,
  HIJAM,
  MARUF,
  RECEIPT_ID,
  entriesApi,
  saveGroceriesApi,
  spendableApi,
  spends,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { fish, part, secondPart } from 'colivo-web/tests/helpers/parts';

module('Acceptance | split expense', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  /** Type ৳150 of fish on 12 Dec, ৳100 mine and ৳50 Hijam's, and save it. */
  async function addFish() {
    await fillIn('[data-test-groceries-items]', 'Fish');
    await fillIn('[data-test-groceries-amount]', '150');
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await click('[data-test-add-part]');
    await fillIn('[data-test-part="0"] [data-test-part-amount]', '100');
    await select('[data-test-part="1"] [data-test-part-member]', HIJAM.id);
    await fillIn('[data-test-part="1"] [data-test-part-amount]', '50');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');
  }

  test.todo(
    'acceptance: a member adds fish paid by two people, and it is one row in Expenses',
    async function (assert) {
      // GIVEN Maruf (a member) lives with Hijam
      // WHEN  he adds ৳150 of fish, ৳100 from his pocket and ৳50 from Hijam's,
      //       with a receipt
      // THEN  one save has both parts; Expenses has one row, "Fish · paid by 2
      //       people", ৳150, which opens to Maruf's ৳100 and Hijam's ৳50
      const sent: GroceryFields[] = [];
      worker.use(
        loggedInAs('member', MARUF),
        spendableApi([spends(HIJAM), spends(MARUF)]),
        entriesApi(),
        ...uploadsApi(),
        saveGroceriesApi(
          ({ id }) =>
            fish({ created_by: MARUF.name }, [part({ id }), secondPart()]),
          sent,
        ),
      );
      await visit('/expenses?add=groceries');

      await addFish();

      assert.deepEqual(sent, [
        {
          id: sent[0]!.id,
          occurred_on: '2026-12-12',
          amount: '150',
          items: 'Fish',
          receipt_id: RECEIPT_ID,
          parts: [
            { member_id: MARUF.id, paid_from: 'pocket', amount: '100' },
            { member_id: HIJAM.id, paid_from: 'pocket', amount: '50' },
          ],
        },
      ]);
      assert.dom('[data-test-saved]').hasText('Fish ৳150 is saved.');
      assert.dom('[data-test-entry]').exists({ count: 1 });
      assert
        .dom('[data-test-entry]')
        .includesText('Fish')
        .includesText('paid by 2 people')
        .includesText('৳150');
      await click('[data-test-show-parts]');
      assert.deepEqual<unknown>(
        findAll('[data-test-part-line]').map((line) =>
          line.textContent?.replace(/\s+/g, ' ').trim(),
        ),
        ['Maruf My pocket ৳100', 'Hijam Their pocket ৳50'],
      );
    },
  );
});
