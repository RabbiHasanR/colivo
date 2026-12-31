import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, findAll, render, select } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { household } from 'colivo-web/tests/helpers/bill-categories';
import { choicesApi } from 'colivo-web/tests/helpers/choices';
import {
  COOK_BILL_ID,
  type BillEditFields,
  type BillRemoveFields,
  bill,
  billApi,
  billPage,
  editBillApi,
  removeBillApi,
} from 'colivo-web/tests/helpers/bills';
import { rahima, speedNet } from 'colivo-web/tests/helpers/contacts';
import { HIJAM, entry, historyRow } from 'colivo-web/tests/helpers/entries';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import BillPage from 'colivo-web/components/bills/bill-page';

const PAYMENT_ID = '01a1fd00-0000-7000-8000-0000000e0b03';

/** The cook's bill, ৳1,000 of it paid by Hijam, raised from ৳2,000. */
const cooks = billPage({
  paid: '1000.00',
  left: '1500.00',
  status: 'part_paid',
  payments: [
    entry({
      id: PAYMENT_ID,
      kind: 'bill',
      occurred_on: '2026-12-10',
      amount: '1000.00',
      member: HIJAM,
      status: 'confirmed',
    }),
  ],
  history: [
    historyRow({
      action: 'edited',
      by: 'Rabbi Hasan',
      changes: [
        { field: 'amount', old: '2000.00', new: '2500.00' },
        { field: 'due_on', old: null, new: '2026-12-31' },
      ],
      note: 'Raise from December',
    }),
    historyRow({ action: 'created', by: 'Rabbi Hasan' }),
  ],
});

/** The history table's Change and Reason cells, row by row. */
const history = () =>
  findAll('[data-test-history-row]').map((row) =>
    [...row.querySelectorAll('td')]
      .slice(1)
      .map((cell) => cell.textContent?.trim()),
  );

module('Integration | Component | bills/bill-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  hooks.beforeEach(function () {
    this.owner.lookup('service:session').me = me('owner');
  });

  test('shows the bill with its payments and history; Edit sends the amount, due date, note and why', async function (assert) {
    // GIVEN the cook's ৳2,500 for December, raised from ৳2,000 with a due
    //       date of 31 Dec, and ৳1,000 of it paid by Hijam
    // WHEN  the owner opens it, presses Edit, makes it ৳2,800 due 5 Jan
    //       "December salary", why "New rate", and saves
    // THEN  the page lists Hijam's ৳1,000 and the history ("Amount ৳2,000 →
    //       ৳2,500 · Due date — → 31 Dec", "Raise from December"; Created);
    //       PUT /bills/<id> carries 2800, 5 Jan, the note, why and
    //       Rahima, whom it is still owed to
    const sent: BillEditFields[] = [];
    worker.use(
      choicesApi([], [rahima]),
      billApi(cooks),
      editBillApi((fields) => bill({ amount: String(fields.amount) }), sent),
    );
    await this.owner.lookup('service:bills').open(COOK_BILL_ID);

    await render(<template><BillPage /></template>);

    assert
      .dom(`[data-test-bill-payment="${PAYMENT_ID}"]`)
      .includesText('10 Dec')
      .includesText('Hijam')
      .includesText('৳1,000');
    assert.deepEqual(history(), [
      ['Amount ৳2,000 → ৳2,500 · Due date — → 31 Dec', '"Raise from December"'],
      ['Created', ''],
    ]);
    await click('[data-test-edit-bill]');
    assert.dom('[data-test-edit-bill-amount]').hasValue('2500');
    await fillIn('[data-test-edit-bill-amount]', '2800');
    await fillIn('[data-test-edit-bill-due]', '2027-01-05');
    await fillIn('[data-test-edit-bill-reason]', 'New rate');
    await click('[data-test-save-bill-edit]');

    assert.deepEqual(sent, [
      {
        amount: '2800',
        due_on: '2027-01-05',
        note: 'December salary',
        reason: 'New rate',
        paid_to_contact_id: rahima.id,
      },
    ]);
  });

  test('Remove sends why and goes back; a refusal shows in its dialog', async function (assert) {
    // GIVEN the cook's bill; the server first refuses to remove it (400),
    //       then removes it
    // WHEN  the owner presses Remove, gives why "Entered twice" and confirms,
    //       twice
    // THEN  the refusal shows in the dialog; then POST /bills/<id>/remove
    //       carries why, and the page says it was removed
    const refused = "This bill has payments. It can't be removed.";
    const sent: BillRemoveFields[] = [];
    let removed = false;
    worker.use(
      billApi(billPage()),
      http.post('*/api/v1/bills/:id/remove', () =>
        HttpResponse.json(
          { success: false, message: refused, errors: [refused] },
          { status: 400 },
        ),
      ),
    );
    await this.owner.lookup('service:bills').open(COOK_BILL_ID);
    const onRemoved = () => (removed = true);

    await render(<template><BillPage @onRemoved={{onRemoved}} /></template>);
    await click('[data-test-remove-bill]');
    await fillIn('[data-test-remove-bill-reason]', 'Entered twice');
    await click('[data-test-confirm-remove-bill]');

    assert.dom('[data-test-remove-bill-error]').hasText(refused);
    assert.false(removed, 'still on its page');

    worker.use(
      removeBillApi(bill({ removed_at: '2026-12-22T10:00:00Z' }), sent),
    );
    await click('[data-test-confirm-remove-bill]');

    assert.deepEqual(sent, [{ reason: 'Entered twice' }]);
    assert.true(removed, 'goes back to Expenses → Bills');
  });

  test("a bill that isn't in our bills has its own name as its title", async function (assert) {
    // GIVEN the home owes ৳800 under Household for "Door lock repair"
    // WHEN  its page shows
    // THEN  its title is "Door lock repair · December 2026"
    this.owner.lookup('service:bills').opened = billPage({
      name: 'Door lock repair',
      bill_category: household,
    });

    await render(<template><BillPage /></template>);

    assert.dom('h1').hasText('Door lock repair · December 2026');
  });

  test('Edit changes whom the bill is owed to', async function (assert) {
    // GIVEN the cook's bill is owed to Rahima Begum; SpeedNet is a contact too
    // WHEN  the owner presses Edit, picks SpeedNet as Paid to, and saves
    // THEN  Paid to started with Rahima; the edit sends SpeedNet
    const sent: BillEditFields[] = [];
    worker.use(
      choicesApi([], [rahima, speedNet]),
      billApi(cooks),
      editBillApi(() => bill(), sent),
    );
    await this.owner.lookup('service:bills').open(COOK_BILL_ID);
    await render(<template><BillPage /></template>);

    await click('[data-test-edit-bill]');
    assert.dom('[data-test-expense-paid-to]').hasValue(rahima.id);
    await select('[data-test-expense-paid-to]', speedNet.id);
    await click('[data-test-save-bill-edit]');

    assert.deepEqual(
      sent.map(({ paid_to_contact_id }) => paid_to_contact_id),
      [speedNet.id],
    );
  });

  test('Edit on a bill not paid yet asks only for the choices', async function (assert) {
    // GIVEN the page of the cook's bill, not paid yet, is open
    // WHEN  the owner presses Edit
    // THEN  only the choices are asked for, not the contacts
    const log = requestLog();
    worker.use(log.handler, choicesApi());
    this.owner.lookup('service:bills').opened = billPage();
    await render(<template><BillPage /></template>);
    log.clear();

    await click('[data-test-edit-bill]');

    assert.deepEqual(await log.sent(), ['GET entries/choices']);
  });
});
