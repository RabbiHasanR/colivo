import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import { choicesApi } from 'colivo-web/tests/helpers/choices';
import {
  type CorrectionFields,
  type EditFields,
  ENTRY_ID,
  HIJAM,
  ME_ID,
  RECEIPT_ID,
  cashOf,
  correctEntryApi,
  editEntryApi,
  entriesApi,
  entriesMonth,
  spendable,
  spendableApi,
  spends,
  summaryApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import { GROCERY_FUND, GROCERY_FUND_ID } from 'colivo-web/tests/helpers/funds';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  SECOND_PART_ID,
  fish,
  part,
  secondPart,
} from 'colivo-web/tests/helpers/parts';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import EntryPage from 'colivo-web/components/expenses/entry-page';
import ExpensesPage from 'colivo-web/components/expenses/expenses-page';

/** Hijam's ৳50 of the fish, from the grocery fund's cash he holds. */
const fromFund = secondPart({
  pocket_part: '0.00',
  shared_from: 'held',
  fund: GROCERY_FUND,
});

module('Integration | Component | expenses/split-expense', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks, summaryApi());

  const texts = (selector: string) =>
    findAll(selector).map((each) =>
      each.textContent?.replace(/\s+/g, ' ').trim(),
    );
  const chosen = (selector: string) =>
    findAll(selector).map((each) => (each as HTMLSelectElement).value);

  test('an expense in parts is one row, which opens to its parts with no request', async function (assert) {
    // GIVEN Maruf's ৳100 and Hijam's ৳50 of fish, confirmed, Hijam's from the
    //       grocery fund with ৳20 returned and a correction to ৳40 waiting
    // WHEN  Rabbi (owner) sees Expenses, and opens the row's parts
    // THEN  there is one row, "Fish · paid by 2 people", ৳150; it opens to a
    //       line for each part, linked to its page, saying where from, how
    //       much and what was returned or waits; nothing is read
    const log = requestLog();
    const hijams = {
      ...fromFund,
      money_back: '20.00',
      pending_correction: { id: 'correction', amount: '40.00' },
    };
    worker.use(
      log.handler,
      entriesApi(
        entriesMonth({
          entries: [fish({ status: 'confirmed' }, [part(), hijams])],
        }),
      ),
    );
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('owner');
    await this.owner.lookup('service:entries').readMonth();
    await render(<template><ExpensesPage @tab="all" /></template>);
    log.clear();

    assert.dom('[data-test-entry]').exists({ count: 1 });
    assert
      .dom('[data-test-entry]')
      .includesText('Fish · paid by 2 people')
      .includesText('Maruf, Hijam')
      .includesText('৳150');
    assert.dom('[data-test-part-line]').doesNotExist();

    await click('[data-test-show-parts]');

    assert.deepEqual(texts('[data-test-part-line]'), [
      'Maruf Their pocket ৳100',
      'Hijam Grocery fund ৳50 Correction pending · ৳40 Returned ৳20',
    ]);
    assert
      .dom(`[data-test-part-line="${SECOND_PART_ID}"] a`)
      .hasAttribute('href', `/expenses/entries/${SECOND_PART_ID}`);
    assert.deepEqual(await log.sent(), []);
    await click('[data-test-show-parts]');
    assert.dom('[data-test-part-line]').doesNotExist();
  });

  test('with a filter that keeps some of its parts, the row says how much of it', async function (assert) {
    // GIVEN fish for ৳150, ৳50 of it Hijam's
    // WHEN  Rabbi (owner) filters Expenses by Hijam, who is named second
    // THEN  the row stays, and reads "৳50 of ৳150"
    const some = fish({}, [part(), fromFund]);
    const split = { ...some.split!, kept: '50.00' };
    worker.use(entriesApi(entriesMonth({ entries: [{ ...some, split }] })));
    this.owner.lookup('service:session').me = me('owner');
    const entries = this.owner.lookup('service:entries');
    await entries.readMonth();
    await render(<template><ExpensesPage @tab="all" /></template>);

    await select('[data-test-filter-member]', HIJAM.id);

    assert.dom('[data-test-entry]').exists({ count: 1 });
    assert.dom('[data-test-entry-amount]').hasText('৳50 of ৳150');
  });

  test('the entry page lists who paid what, and says which buttons act on the whole expense', async function (assert) {
    // GIVEN I (Rabbi, owner) can delete the confirmed fish, and return or
    //       correct Hijam's ৳50 of it
    // WHEN  I open Hijam's part
    // THEN  it says ৳150, paid by 2 people; Paid by lists both parts, each a
    //       link to its page; Delete is for the whole expense, Return or
    //       exchange and Edit for Hijam's part
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:entries').opened = fish(
      {
        id: SECOND_PART_ID,
        member: HIJAM,
        amount: '50.00',
        pocket_part: '0.00',
        shared_part: '50.00',
        shared_from: 'held',
        fund: GROCERY_FUND,
        status: 'confirmed',
        can_delete: true,
        can_return: true,
        can_correct: true,
        history: [],
      },
      [part(), fromFund],
    );

    await render(<template><EntryPage /></template>);

    assert.dom('[data-test-entry-amount]').hasText('৳150');
    assert
      .dom('[data-test-entry-facts]')
      .hasText('12 Dec 2026 · paid by 2 people');
    assert.deepEqual(texts('[data-test-paid-part]'), [
      'Maruf · Their pocket ৳100',
      'Hijam · Grocery fund ৳50',
    ]);
    assert
      .dom(`[data-test-paid-part="${ENTRY_ID}"]`)
      .hasAttribute('href', `/expenses/entries/${ENTRY_ID}`);
    assert
      .dom(`[data-test-paid-part="${SECOND_PART_ID}"]`)
      .hasAttribute('aria-current', 'page');
    assert
      .dom('[data-test-acts-on]')
      .hasText(
        "Delete is for the whole expense. Return or exchange and Edit are for Hijam's part.",
      );
  });

  const waitingFish = () =>
    fish(
      {
        created_by: 'Maruf',
        member: { id: ME_ID, name: 'Maruf' },
        can_edit: true,
        can_withdraw: true,
        receipt_id: RECEIPT_ID,
        spendable: spendable(),
        history: [],
      },
      [part({ member: { id: ME_ID, name: 'Maruf' } }), secondPart()],
    );

  test('Edit opens the whole expense with its parts, and sends them', async function (assert) {
    // GIVEN my (Maruf's) fish waits: ৳100 from my pocket, ৳50 from Hijam's
    // WHEN  I press Edit, make mine ৳90, and take the other ৳60 from the
    //       grocery fund's cash I hold
    // THEN  the form starts from both parts and ৳150; every part is sent
    const sent: EditFields[] = [];
    worker.use(
      choicesApi(),
      spendableApi([
        spends(
          { id: ME_ID, name: 'Maruf' },
          cashOf(GROCERY_FUND, { held: '60.00' }),
        ),
        spends(HIJAM),
      ]),
      editEntryApi(waitingFish(), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = waitingFish();
    await render(<template><EntryPage /></template>);
    assert
      .dom('[data-test-acts-on]')
      .hasText('Edit and Withdraw are for the whole expense.');

    await click('[data-test-edit-entry]');

    assert.dom('[data-test-groceries-amount]').hasValue('150');
    assert.deepEqual(chosen('[data-test-part-member]'), [ME_ID, HIJAM.id]);
    assert.deepEqual(chosen('[data-test-part-amount]'), ['100', '50']);
    await fillIn('[data-test-part="0"] [data-test-part-amount]', '90');
    await select('[data-test-part="1"] [data-test-part-member]', ME_ID);
    await select(
      '[data-test-part="1"] [data-test-part-source]',
      GROCERY_FUND_ID,
    );
    await fillIn('[data-test-part="1"] [data-test-part-amount]', '60');
    await click('[data-test-save-groceries]');

    assert.deepEqual<unknown[]>(
      sent.map((each) => ('parts' in each ? each.parts : each)),
      [
        [
          { member_id: ME_ID, paid_from: 'pocket', amount: '90' },
          {
            member_id: ME_ID,
            paid_from: 'held',
            fund_id: GROCERY_FUND_ID,
            amount: '60',
          },
        ],
      ],
    );
  });

  test('an edit back to one payer sends one part', async function (assert) {
    // GIVEN my (Maruf's) fish waits: ৳100 from my pocket, ৳50 from Hijam's
    // WHEN  I press Edit, take Hijam's away and make mine ৳150
    // THEN  my row stays, with no ✕; one part of ৳150 is sent
    const sent: EditFields[] = [];
    worker.use(
      choicesApi(),
      spendableApi([spends({ id: ME_ID, name: 'Maruf' }), spends(HIJAM)]),
      editEntryApi(waitingFish(), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = waitingFish();
    await render(<template><EntryPage /></template>);
    await click('[data-test-edit-entry]');

    await click('[data-test-part="1"] [data-test-remove-part]');
    assert.dom('[data-test-remove-part]').doesNotExist();
    await fillIn('[data-test-part="0"] [data-test-part-amount]', '150');
    await click('[data-test-save-groceries]');

    assert.deepEqual<unknown[]>(
      sent.map((each) => ('parts' in each ? each.parts : each)),
      [[{ member_id: ME_ID, paid_from: 'pocket', amount: '150' }]],
    );
  });

  test('Edit on one confirmed part has only its amount, source, receipt and reason', async function (assert) {
    // GIVEN the fish is confirmed; I (Rabbi, owner) open Hijam's ৳50, from
    //       the grocery fund's cash he holds
    // WHEN  I press Edit, make it ৳40 from his pocket, with a new receipt and
    //       why, and save
    // THEN  the form asks nothing of the whole expense: no items, date, Who
    //       paid or Paid to; a correction of the part is sent
    const sent: CorrectionFields[] = [];
    const hijams = fish(
      {
        id: SECOND_PART_ID,
        member: HIJAM,
        amount: '50.00',
        pocket_part: '0.00',
        shared_part: '50.00',
        shared_from: 'held',
        fund: GROCERY_FUND,
        status: 'confirmed',
        can_correct: true,
        spendable: spendable(cashOf(GROCERY_FUND, { held: '80.00' })),
        history: [],
      },
      [part(), fromFund],
    );
    worker.use(
      ...uploadsApi(),
      correctEntryApi(() => ({ ...hijams, amount: '40.00' }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:entries').opened = hijams;
    await render(<template><EntryPage /></template>);

    await click('[data-test-edit-entry]');

    assert.dom('dialog h2').hasText("Edit Hijam's part");
    assert.deepEqual(texts('dialog [data-test-field] label'), [
      'Amount (৳)',
      'Paid from',
      'Reason (required)',
    ]);
    assert.dom('dialog [data-test-receipt]').exists();
    assert.dom('[data-test-part-amount]').hasValue('50');
    assert.dom('[data-test-part-source]').hasValue(GROCERY_FUND_ID);
    await fillIn('[data-test-part-amount]', '40');
    await select('[data-test-part-source]', 'pocket');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await fillIn('[data-test-part-reason]', 'Typed it wrong');
    await click('[data-test-save-part]');

    const [{ id, ...fields }] = sent as [CorrectionFields];
    assert.ok(id);
    assert.deepEqual<unknown>(fields, {
      kind: 'part',
      amount: '40',
      paid_from: 'pocket',
      with_pocket: false,
      receipt_id: RECEIPT_ID,
      reason: 'Typed it wrong',
    });
    assert.dom('dialog').doesNotExist();
  });

  test("a member's correction of their part keeps where it was paid from", async function (assert) {
    // GIVEN my (Hijam's) confirmed ৳50 of the fish, from the grocery fund
    // WHEN  I press Send correction, make it ৳60, with a new receipt and why
    // THEN  Paid from can't be changed; the fund's ৳50 stays, and the rest
    //       is my pocket's
    const sent: CorrectionFields[] = [];
    const mine = { id: ME_ID, name: 'Hijam' };
    const hijams = fish(
      {
        id: SECOND_PART_ID,
        member: mine,
        amount: '50.00',
        pocket_part: '0.00',
        shared_part: '50.00',
        shared_from: 'held',
        fund: GROCERY_FUND,
        status: 'confirmed',
        can_correct: true,
        spendable: spendable(),
        history: [],
      },
      [part(), { ...fromFund, member: mine }],
    );
    worker.use(
      ...uploadsApi(),
      correctEntryApi(() => ({ ...hijams, amount: '60.00' }), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = hijams;
    await render(<template><EntryPage /></template>);

    await click('[data-test-correct-entry]');
    assert.dom('[data-test-part-source]').hasText('Grocery fund').isDisabled();
    await fillIn('[data-test-part-amount]', '60');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await fillIn('[data-test-part-reason]', 'One more fish');
    await click('[data-test-save-part]');

    const [fields] = sent as Array<Record<string, unknown>>;
    assert.deepEqual(
      ['amount', 'paid_from', 'fund_id', 'with_pocket', 'shared_part'].map(
        (field) => fields?.[field],
      ),
      ['60', 'held', GROCERY_FUND_ID, true, '50'],
    );
  });

  test('Fix and send again offers a fund that is empty now as gone', async function (assert) {
    // GIVEN my (Maruf's) rejected fish, ৳50 of it from money given to me
    //       that I handed back since
    // WHEN  I press Fix and send again
    // THEN  that part says its money is no longer there, to be changed
    const parts = [
      part({ member: { id: ME_ID, name: 'Maruf' } }),
      secondPart({
        member: { id: ME_ID, name: 'Maruf' },
        pocket_part: '0.00',
        shared_from: 'given',
        fund: GROCERY_FUND,
      }),
    ];
    worker.use(choicesApi(), spendableApi([spends({ id: ME_ID, name: 'M' })]));
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = fish(
      { status: 'rejected', can_edit: true, history: [] },
      parts,
    );
    await render(<template><EntryPage /></template>);

    await click('[data-test-fix-entry]');

    assert
      .dom('[data-test-part="1"] [data-test-part-source] option:checked')
      .hasText('No longer there');
  });
});
