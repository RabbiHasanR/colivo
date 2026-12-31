import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { awayDay, changeRequest } from 'colivo-web/tests/helpers/meals';
import {
  EDITED_SINCE,
  ENTRY_ID,
  HIJAM,
  RETURN_ID,
  type ConfirmFields,
  decideEntryApi,
  editedSinceApi,
  entry,
  returnEntry,
} from 'colivo-web/tests/helpers/entries';
import {
  MARUF,
  SHUSIL,
  keeper,
  GROCERY_FUND,
  HOME_FUND,
} from 'colivo-web/tests/helpers/funds';
import { fish } from 'colivo-web/tests/helpers/parts';
import NeedsYou from 'colivo-web/components/home/needs-you';

module('Integration | Component | home/needs-you', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('an expense in parts is one line, and Confirm takes it away with one request', async function (assert) {
    // GIVEN Maruf sent ৳150 of fish, paid by him and Hijam
    // WHEN  the owner sees Needs you, and presses Confirm
    // THEN  it counts 1 and reads "Fish ৳150 · paid by 2 people", with its
    //       Details; one confirm is sent, and the line leaves
    const log = requestLog();
    worker.use(log.handler, decideEntryApi(fish({ status: 'confirmed' })));
    this.owner.lookup('service:entries').waiting = [
      fish({ kind: 'bill', bill_name: 'Fish', can_confirm: true }),
    ];
    await render(<template><NeedsYou @runsHome={{true}} /></template>);

    assert.dom('[data-test-waiting]').hasText('1');
    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"] > span`)
      .hasText('Fish ৳150 · paid by 2 people');
    assert.dom(`[data-test-entry-details="${ENTRY_ID}"]`).exists();
    await click(`[data-test-confirm-entry="${ENTRY_ID}"]`);

    assert.deepEqual(await log.sent(), [`POST entries/${ENTRY_ID}/confirm`]);
    assert.dom('[data-test-waiting-entry]').doesNotExist();
  });

  test('lists waiting groceries with the meal and away requests; Confirm takes the row away', async function (assert) {
    // GIVEN Maruf asked to change a lunch and to be away, and sent ৳450 of
    //       groceries
    // WHEN  the owner sees Needs you on Home and presses Confirm on the
    //       groceries
    // THEN  it counts 3 and lists "Maruf · ৳450 · Potatoes, onions, eggs";
    //       one confirm is sent, the row leaves and it counts 2
    const log = requestLog();
    worker.use(
      log.handler,
      decideEntryApi(entry({ status: 'confirmed', decided_by: 'Rabbi Hasan' })),
    );
    const meals = this.owner.lookup('service:meals');
    meals.requests = [changeRequest()];
    meals.awayRequests = [awayDay('away', '2026-12-18', '2026-12-19')];
    this.owner.lookup('service:entries').waiting = [
      entry({ can_confirm: true }),
    ];
    await render(<template><NeedsYou @runsHome={{true}} /></template>);

    assert.dom('[data-test-change-requests] h2').hasText('Needs you');
    assert.dom('[data-test-waiting]').hasText('3');
    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Maruf · ৳450 · Potatoes, onions, eggs');
    await click(`[data-test-confirm-entry="${ENTRY_ID}"]`);

    assert.deepEqual(await log.sent(), [`POST entries/${ENTRY_ID}/confirm`]);
    assert.dom(`[data-test-waiting-entry="${ENTRY_ID}"]`).doesNotExist();
    assert.dom('[data-test-waiting]').hasText('2');
  });

  test('groceries a member recorded for someone else say who added them', async function (assert) {
    // GIVEN Maruf recorded ৳450 of "Rice, oil" that Hijam Shusil bought,
    //       waiting for me
    // WHEN  Needs you lists them
    // THEN  the row reads "Hijam Shusil · ৳450 · Rice, oil · added by Maruf"
    this.owner.lookup('service:entries').waiting = [
      entry({
        member: HIJAM,
        note: 'Rice, oil',
        created_by: 'Maruf',
        can_confirm: true,
      }),
    ];

    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Hijam Shusil · ৳450 · Rice, oil · added by Maruf');
  });

  test('acceptance: groceries edited since are not confirmed, and the row shows them as they are now', async function (assert) {
    // GIVEN Needs you shows Maruf's ৳450 of groceries, which he has since
    //       edited to ৳5,000
    // WHEN  the owner presses Confirm, then checks the row and presses it
    //       again
    // THEN  first the row says why, now with ৳5,000; then the version with
    //       ৳5,000 is confirmed and the row leaves
    const sent: ConfirmFields[] = [];
    worker.use(...editedSinceApi(sent));
    this.owner.lookup('service:entries').waiting = [
      entry({ can_confirm: true }),
    ];
    await render(<template><NeedsYou @runsHome={{true}} /></template>);
    const row = `[data-test-waiting-entry="${ENTRY_ID}"]`;

    await click(`[data-test-confirm-entry="${ENTRY_ID}"]`);

    assert.dom(`${row} [data-test-entry-error]`).hasText(EDITED_SINCE);
    assert.dom(row).includesText('Maruf · ৳5,000 · Potatoes, onions, eggs');
    await click(`[data-test-confirm-entry="${ENTRY_ID}"]`);
    assert.dom(row).doesNotExist();
    assert.deepEqual(
      sent.map((seen) => seen.updated_at),
      ['2026-12-12T15:02:00Z', '2026-12-12T16:30:00Z'],
    );
  });

  test('lists money put in waiting for its holder; Reject starts at "Money not received"', async function (assert) {
    // GIVEN Maruf put ৳2,000 in the grocery fund for Shusil, who is looking
    // WHEN  Shusil sees Needs you and presses Reject on it
    // THEN  it reads "Maruf put ৳2,000 in the grocery fund", with Confirm
    //       and Reject; the reject dialog has "Money not received" chosen
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'fund_in',
        amount: '2000.00',
        pocket_part: '2000.00',
        fund: GROCERY_FUND,
        holder: keeper(SHUSIL),
        note: null,
        can_confirm: true,
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Maruf put ৳2,000 in the grocery fund');
    assert.dom(`[data-test-confirm-entry="${ENTRY_ID}"]`).exists();
    await click(`[data-test-reject-entry="${ENTRY_ID}"]`);

    assert.dom('[data-test-reject-reason="not_received"] input').isChecked();
  });
  test('lists a payment waiting for its holder by its purpose', async function (assert) {
    // GIVEN Maruf paid Hijam ৳3,887.50 of rent into the home fund; Hijam
    //       is looking
    // WHEN  Hijam sees Needs you
    // THEN  it reads "Maruf paid you ৳3,887.50 · Rent", with Confirm and
    //       Reject
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'fund_in',
        amount: '3887.50',
        pocket_part: '3887.50',
        fund: HOME_FUND,
        holder: HIJAM,
        note: null,
        paid_for: 'rent',
        method: 'bkash',
        can_confirm: true,
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Maruf paid you ৳3,887.50 · Rent');
    assert.dom(`[data-test-confirm-entry="${ENTRY_ID}"]`).hasText('Confirm');
    assert.dom(`[data-test-reject-entry="${ENTRY_ID}"]`).hasText('Reject');
  });

  test('lists my payment someone else recorded, naming its fund', async function (assert) {
    // GIVEN Rabbi Hasan recorded ৳3,887.50 of Maruf's rent that Hijam got;
    //       Maruf is looking
    // WHEN  he sees Needs you
    // THEN  it reads "Rabbi Hasan recorded ৳3,887.50 you put in the home
    //       fund"
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'fund_in',
        amount: '3887.50',
        pocket_part: '3887.50',
        fund: HOME_FUND,
        holder: HIJAM,
        note: null,
        paid_for: 'rent',
        method: 'cash',
        created_by: 'Rabbi Hasan',
        waiting_for: MARUF,
        can_confirm: true,
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Rabbi Hasan recorded ৳3,887.50 you put in the home fund');
  });

  test('lists grocery money handed back to its holder; Not received starts at "Money not received"', async function (assert) {
    // GIVEN Maruf Hasan hands ৳80 of grocery money given to him back to
    //       Shusil, who is looking
    // WHEN  Shusil sees Needs you and presses Not received on it
    // THEN  it reads "Maruf Hasan hands back ৳80 of grocery money", with
    //       Confirm and Not received; the reject dialog has "Money not
    //       received" chosen
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'handover',
        member: { id: MARUF.id, name: 'Maruf Hasan' },
        amount: '80.00',
        pocket_part: '0.00',
        shared_from: 'given',
        fund: GROCERY_FUND,
        holder: keeper(SHUSIL),
        note: null,
        can_confirm: true,
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Maruf Hasan hands back ৳80 of grocery money');
    assert.dom(`[data-test-confirm-entry="${ENTRY_ID}"]`).exists();
    await click(`[data-test-reject-entry="${ENTRY_ID}"]`);

    assert.dom('[data-test-reject-reason="not_received"] input').isChecked();
  });

  test('lists cash handed over to its receiver, with Confirm and Not received', async function (assert) {
    // GIVEN Hijam Shusil hands ৳1,000 of the home fund to Shusil, who is
    //       looking
    // WHEN  Shusil sees Needs you and presses Not received on it
    // THEN  it reads "Hijam Shusil hands over ৳1,000 of the home fund",
    //       with Confirm and Not received; the reject dialog has "Money not
    //       received" chosen
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'handover',
        member: { id: MARUF.id, name: 'Hijam Shusil' },
        amount: '1000.00',
        pocket_part: '0.00',
        shared_from: 'held',
        fund: HOME_FUND,
        holder: keeper(SHUSIL),
        note: null,
        can_confirm: true,
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Hijam Shusil hands over ৳1,000 of the home fund');
    assert.dom(`[data-test-confirm-entry="${ENTRY_ID}"]`).hasText('Confirm');
    assert
      .dom(`[data-test-reject-entry="${ENTRY_ID}"]`)
      .hasText('Not received');
    await click(`[data-test-reject-entry="${ENTRY_ID}"]`);

    assert.dom('[data-test-reject-reason="not_received"] input').isChecked();
  });

  test("a member's own meal and away requests aren't theirs to answer", async function (assert) {
    // GIVEN Maruf (a member) asked to change a lunch and to be away, and was
    //       given ৳500 for groceries
    // WHEN  he sees Needs you
    // THEN  it counts 1, the money given; neither request is listed
    const meals = this.owner.lookup('service:meals');
    meals.requests = [changeRequest()];
    meals.awayRequests = [awayDay('away', '2026-12-18', '2026-12-19')];
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'give',
        fund: GROCERY_FUND,
        holder: HIJAM,
        waiting_for: MARUF,
        can_confirm: true,
      }),
    ];

    await render(<template><NeedsYou /></template>);

    assert.dom('[data-test-waiting]').hasText('1');
    assert.dom('[data-test-change-request]').doesNotExist();
    assert.dom('[data-test-away-request]').doesNotExist();
  });

  test('names the bill money given to me is for', async function (assert) {
    // GIVEN Rabbi Hasan gave Maruf ৳1,500 of the home fund for the cook's
    //       bill; Maruf is looking
    // WHEN  he sees Needs you
    // THEN  it reads "Rabbi Hasan gave you ৳1,500 · Cook", with Confirm and
    //       Not received
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'give',
        amount: '1500.00',
        pocket_part: '0.00',
        shared_from: 'held',
        fund: HOME_FUND,
        holder: { id: 'rabbi', name: 'Rabbi Hasan' },
        note: null,
        created_by: 'Rabbi Hasan',
        waiting_for: MARUF,
        can_confirm: true,
        bill: {
          id: 'cook-bill',
          name: 'Cook',
          month: '2026-12-01',
          due_on: '2026-12-31',
          note: 'December salary',
        },
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Rabbi Hasan gave you ৳1,500 · Cook');
    assert.dom(`[data-test-confirm-entry="${ENTRY_ID}"]`).hasText('Confirm');
    assert
      .dom(`[data-test-reject-entry="${ENTRY_ID}"]`)
      .hasText('Not received');
  });

  test('lists money given to me, with Confirm and Not received, which names the giver', async function (assert) {
    // GIVEN Hijam Shusil gave Maruf ৳500 for groceries; Maruf is looking
    // WHEN  he sees Needs you and presses Not received on it
    // THEN  it reads "Hijam Shusil gave you ৳500 for groceries", with
    //       Confirm; the dialog has "Money not received" chosen and says
    //       Hijam Shusil sees the reason
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'give',
        amount: '500.00',
        pocket_part: '0.00',
        shared_from: 'held',
        fund: GROCERY_FUND,
        holder: HIJAM,
        note: null,
        created_by: HIJAM.name,
        waiting_for: MARUF,
        can_confirm: true,
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Hijam Shusil gave you ৳500 for groceries');
    assert.dom(`[data-test-confirm-entry="${ENTRY_ID}"]`).hasText('Confirm');
    assert
      .dom(`[data-test-reject-entry="${ENTRY_ID}"]`)
      .hasText('Not received');
    await click(`[data-test-reject-entry="${ENTRY_ID}"]`);

    assert.dom('[data-test-reject-reason="not_received"] input').isChecked();
    assert
      .dom('[data-test-reject-line]')
      .hasText(
        'Nothing is counted. Hijam Shusil sees your reason on the entry.',
      );
  });

  test('lists my money someone else recorded; Reject starts at "Amount doesn\'t match" and names them', async function (assert) {
    // GIVEN Hijam Shusil recorded ৳1,000 of Maruf's money that Shusil got;
    //       Maruf is looking
    // WHEN  he sees Needs you and presses Reject on it
    // THEN  it reads "Hijam Shusil recorded ৳1,000 you put in the grocery
    //       fund", with Confirm; the dialog has "Amount doesn't match"
    //       chosen and says Hijam Shusil sees the reason and can fix it
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'fund_in',
        amount: '1000.00',
        pocket_part: '1000.00',
        fund: GROCERY_FUND,
        holder: keeper(SHUSIL),
        note: null,
        created_by: HIJAM.name,
        waiting_for: MARUF,
        can_confirm: true,
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Hijam Shusil recorded ৳1,000 you put in the grocery fund');
    assert.dom(`[data-test-confirm-entry="${ENTRY_ID}"]`).hasText('Confirm');
    assert.dom(`[data-test-reject-entry="${ENTRY_ID}"]`).hasText('Reject');
    await click(`[data-test-reject-entry="${ENTRY_ID}"]`);

    assert.dom('[data-test-reject-reason="amount_mismatch"] input').isChecked();
    assert
      .dom('[data-test-reject-line]')
      .hasText(
        'Nothing is counted. Hijam Shusil sees your reason and can fix it and send it again.',
      );
  });

  test("a waiting grocery row's Details › opens the entry's page", async function (assert) {
    // GIVEN Maruf's ৳450 of groceries wait for me
    // WHEN  Needs you lists them
    // THEN  the row's Details › goes to the entry's page
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:entries').waiting = [
      entry({ can_confirm: true }),
    ];

    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-entry-details="${ENTRY_ID}"]`)
      .hasText('Details ›')
      .hasAttribute('href', `/expenses/entries/${ENTRY_ID}`);
  });

  test("lists a fund keeper's bill payment by its bill", async function (assert) {
    // GIVEN Hijam, a home fund keeper, paid ৳1,000 of the cook's bill from
    //       the home fund; the owner is looking
    // WHEN  the owner sees Needs you
    // THEN  it reads "Hijam Shusil paid ৳1,000 · Cook", with Confirm and
    //       Reject
    this.owner.lookup('service:entries').waiting = [
      entry({
        kind: 'bill',
        amount: '1000.00',
        pocket_part: '0.00',
        shared_part: '1000.00',
        shared_from: 'held',
        fund: HOME_FUND,
        member: HIJAM,
        note: null,
        bill_category: {
          id: '01a1fd00-0000-7000-8000-0000000000d1',
          name: 'Cook',
          bill_class: 'postpaid',
          starting: null,
        },
        can_confirm: true,
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${ENTRY_ID}"]`)
      .includesText('Hijam Shusil paid ৳1,000 · Cook');
    assert.dom(`[data-test-confirm-entry="${ENTRY_ID}"]`).hasText('Confirm');
    assert.dom(`[data-test-reject-entry="${ENTRY_ID}"]`).hasText('Reject');
  });

  test('lists a waiting return by what went back and the money back', async function (assert) {
    // GIVEN Hijam gave back ৳800 of a bill he paid, ৳450 of it as money
    //       back; the owner is looking
    // WHEN  the owner sees Needs you
    // THEN  it reads "Hijam Shusil returned ৳800 of a bill · ৳450 back"
    this.owner.lookup('service:entries').waiting = [
      returnEntry({
        member: HIJAM,
        original_kind: 'bill',
        status: 'waiting',
        can_confirm: true,
      }),
    ];
    await render(<template><NeedsYou /></template>);

    assert
      .dom(`[data-test-waiting-entry="${RETURN_ID}"]`)
      .includesText('Hijam Shusil returned ৳800 of a bill · ৳450 back');
  });
});
