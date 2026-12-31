import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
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
  entriesMonth,
  saveGroceriesApi,
  spendableApi,
  spends,
  spent,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { fish, part, secondPart } from 'colivo-web/tests/helpers/parts';
import { requestLog } from 'colivo-web/tests/helpers/requests';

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

  test('acceptance: a member adds fish paid by two people, and it is one row in Expenses', async function (assert) {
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

    assert.deepEqual<unknown[]>(sent, [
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
  });

  test('a save in parts makes one request, and with a filter on reads the list once more', async function (assert) {
    // GIVEN Rabbi (owner) has December's Expenses open
    // WHEN  he adds ৳150 of fish, ৳50 of it Hijam's, with no filter; then
    //       again, with Expenses filtered by Hijam
    // THEN  the first is one save and no read; the second is one save and one
    //       read of the list as filtered, whose row says "৳50 of ৳150"
    const log = requestLog();
    const saved = (id: string) =>
      fish({ status: 'confirmed', created_by: 'Rabbi Hasan' }, [
        part({ id }),
        secondPart({ id: `${id}-2` }),
      ]);
    const kept = saved('01a1fd00-0000-7000-8000-0000000e0b01');
    worker.use(
      log.handler,
      loggedInAs('owner'),
      spendableApi([spends(HIJAM), spends(MARUF)]),
      http.get('*/api/v1/entries', ({ request }) => {
        const filtered = new URL(request.url).searchParams.has('member_id');
        const split = { ...kept.split!, kept: '50.00' };
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: entriesMonth(
            filtered
              ? { entries: [{ ...kept, split }], spent: spent('50.00') }
              : {},
          ),
        });
      }),
      ...uploadsApi(),
      saveGroceriesApi(({ id }) => ({ ...saved(id), spent: spent('150.00') })),
    );
    await visit('/expenses');
    await click('[data-test-add-expense]');
    log.clear();

    await addFish();

    assert.deepEqual(await log.sent(), [
      'POST attachments',
      'POST entries/groceries',
    ]);

    await select('[data-test-filter-member]', HIJAM.id);
    await click('[data-test-add-expense]');
    log.clear();

    await addFish();

    assert.deepEqual(await log.sent(), [
      'POST attachments',
      'POST entries/groceries',
      `GET entries?member_id=${HIJAM.id}`,
    ]);
    assert.dom('[data-test-entry]').exists({ count: 1 });
    assert.dom('[data-test-entry-amount]').hasText('৳50 of ৳150');
  });
});
