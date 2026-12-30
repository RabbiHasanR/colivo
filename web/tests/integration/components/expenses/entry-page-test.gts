import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  settled,
  triggerEvent,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi, viewUrl } from 'colivo-web/tests/helpers/files';
import {
  spendable,
  cashOf,
  ENTRY_ID,
  HIJAM,
  ME_ID,
  RETURN_ID,
  RECEIPT_ID,
  CORRECTION_ID,
  type BillCorrection,
  type CorrectionFields,
  type EditFields,
  type FundInEditFields,
  type GroceryEditFields,
  correctEntryApi,
  correctionEntry,
  editEntryApi,
  entry,
  entryApi,
  fundInEntry,
  giveEntry,
  handoverEntry,
  historyRow,
  refundEntry,
  returnEntry,
} from 'colivo-web/tests/helpers/entries';
import {
  GROCERY_FUND_ID,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  GROCERY_FUND,
  HOME_FUND,
  SOFA,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import {
  billCategory,
  household,
  paidToRahima,
} from 'colivo-web/tests/helpers/bill-categories';
import { choicesApi } from 'colivo-web/tests/helpers/choices';
import { rahima } from 'colivo-web/tests/helpers/contacts';
import { COOK, COOK_BILL_REF } from 'colivo-web/tests/helpers/bills';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import EntryPage from 'colivo-web/components/expenses/entry-page';

module('Integration | Component | expenses/entry-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  const texts = (selector: string) =>
    findAll(selector).map((each) =>
      each.textContent?.replace(/\s+/g, ' ').trim(),
    );

  test("the page shows the entry's facts, its receipt and its status", async function (assert) {
    // GIVEN Maruf's ৳480 of rice and oil on 12 Oct, priced, with a
    //       receipt; rejected: the amount doesn't match, "The receipt
    //       shows ৳450"
    // WHEN  I open it
    // THEN  it reads "Grocery entry · October", "Rice, Oil" as its title,
    //       ৳480, "12 Oct 2026 · bought by Maruf · paid from their
    //       pocket", each item with its price, and its status with the
    //       reason and note; Open receipt opens it in a new tab
    worker.use(...uploadsApi());
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      occurred_on: '2026-10-12',
      amount: '480.00',
      pocket_part: '480.00',
      note: null,
      lines: [
        { name: 'Rice', price: '300.00' },
        { name: 'Oil', price: '180.00' },
      ],
      status: 'rejected',
      decided_by: 'Hijam Shusil',
      decided_at: '2026-10-12T15:10:00Z',
      reject_reason: 'amount_mismatch',
      reject_note: 'The receipt shows ৳450',
      history: [],
    });
    const tab = { location: { href: '' } };
    const realOpen = window.open.bind(window);
    window.open = (() => tab) as unknown as typeof window.open;

    await render(<template><EntryPage /></template>);
    try {
      await click('[data-test-open-receipt]');
    } finally {
      window.open = realOpen;
    }

    assert.dom('[data-test-entry-eyebrow]').hasText('Grocery entry · October');
    assert.dom('[data-test-entry-title]').hasText('Rice, Oil');
    assert.dom('[data-test-entry-amount]').hasText('৳480');
    assert
      .dom('[data-test-entry-facts]')
      .hasText('12 Oct 2026 · bought by Maruf · paid from their pocket');
    assert.deepEqual(texts('[data-test-entry-line]'), [
      'Rice ৳300',
      'Oil ৳180',
    ]);
    assert
      .dom('[data-test-entry-status]')
      .hasText("Rejected · Amount doesn't match");
    assert.dom('[data-test-rejected-note]').hasText('The receipt shows ৳450');
    assert.strictEqual(tab.location.href, viewUrl(RECEIPT_ID));
  });

  test('the page lists what each source paid', async function (assert) {
    // GIVEN I (Maruf) bought ৳1,240 of groceries: ৳800 from the grocery
    //       fund I hold and ৳440 from my pocket
    // WHEN  I open the entry
    // THEN  under the amount it lists "Grocery fund ৳800" and "My pocket
    //       ৳440"
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      member: { id: ME_ID, name: 'Maruf' },
      amount: '1240.00',
      pocket_part: '440.00',
      shared_part: '800.00',
      shared_from: 'held',
      fund: GROCERY_FUND,
      history: [],
    });

    await render(<template><EntryPage /></template>);

    assert.deepEqual(texts('[data-test-entry-paid]'), [
      'Grocery fund ৳800',
      'My pocket ৳440',
    ]);
  });

  for (const { type, picture, pdf } of [
    { type: 'image/jpeg', picture: true, pdf: false },
    { type: 'application/pdf', picture: false, pdf: true },
  ]) {
    test(`the receipt box shows the receipt itself (${type})`, async function (assert) {
      // GIVEN Maruf's groceries with a receipt of this type
      // WHEN  I open them
      // THEN  a photo shows as a picture from the API's link; a PDF as a
      //       "PDF" tile; Open receipt is there either way
      this.owner.lookup('service:session').me = me('member');
      this.owner.lookup('service:entries').opened = entry({
        history: [],
        receipt_url: 'data:image/jpeg;base64,',
        receipt_type: type,
      });

      await render(<template><EntryPage /></template>);

      if (picture) {
        assert
          .dom('[data-test-receipt-picture]')
          .hasAttribute('src', 'data:image/jpeg;base64,');
      } else {
        assert.dom('[data-test-receipt-picture]').doesNotExist();
      }
      if (pdf) {
        assert.dom('[data-test-receipt-pdf]').hasText('PDF');
      } else {
        assert.dom('[data-test-receipt-pdf]').doesNotExist();
      }
      assert.dom('[data-test-open-receipt]').exists();
    });
  }

  test('a click on the receipt picture opens it in a new tab', async function (assert) {
    // GIVEN Maruf's groceries with a photo of the receipt
    // WHEN  I click the picture
    // THEN  the receipt opens in a new tab from a fresh link
    worker.use(...uploadsApi());
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      history: [],
      receipt_url: 'data:image/jpeg;base64,',
      receipt_type: 'image/jpeg',
    });
    const tab = { location: { href: '' } };
    const realOpen = window.open.bind(window);
    window.open = (() => tab) as unknown as typeof window.open;

    await render(<template><EntryPage /></template>);
    try {
      await click('[data-test-receipt-picture]');
    } finally {
      window.open = realOpen;
    }

    assert.strictEqual(tab.location.href, viewUrl(RECEIPT_ID));
  });

  test('‹ Expenses goes back to the month of the entry', async function (assert) {
    // GIVEN Maruf's groceries of 12 Oct
    // WHEN  I open them
    // THEN  ‹ Expenses links to October's Expenses
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      occurred_on: '2026-10-12',
      history: [],
    });

    await render(<template><EntryPage /></template>);

    assert
      .dom('[data-test-back-to-expenses]')
      .hasText('‹ Expenses')
      .hasAttribute('href', '/expenses?month=2026-10-01');
  });

  test('History lists when, who, what changed and why, latest first', async function (assert) {
    // GIVEN Maruf created his groceries at 8:40 pm on 12 Oct, edited the
    //       amount from ৳1,420 to ৳1,240 at 9:02 pm ("typo"), and Hijam
    //       rejected them at 9:30 pm: the amount doesn't match, "Short by
    //       ৳20"
    // WHEN  I open the entry
    // THEN  History's columns are When, Who, Change and Reason, and its
    //       rows read latest first, as the API lists them
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      occurred_on: '2026-10-12',
      history: [
        historyRow({
          at: '2026-10-12T15:30:00Z',
          by: 'Hijam Shusil',
          action: 'rejected',
          reason: 'amount_mismatch',
          note: 'Short by ৳20',
        }),
        historyRow({
          at: '2026-10-12T15:02:00Z',
          action: 'edited',
          changes: [{ field: 'amount', old: '1420.00', new: '1240.00' }],
          note: 'typo',
        }),
        historyRow({ at: '2026-10-12T14:40:00Z' }),
      ],
    });

    await render(<template><EntryPage /></template>);

    assert.deepEqual(texts('[data-test-history] thead th'), [
      'When',
      'Who',
      'Change',
      'Reason',
    ]);
    const rows = findAll('[data-test-history-row]').map((row) =>
      [...row.children].map((cell) =>
        cell.textContent?.replace(/\s+/g, ' ').trim(),
      ),
    );
    assert.deepEqual(rows, [
      [
        '12 Oct, 9:30 pm',
        'Hijam',
        'Rejected',
        'Amount doesn\'t match · "Short by ৳20"',
      ],
      ['12 Oct, 9:02 pm', 'Maruf', 'Amount ৳1,420 → ৳1,240', '"typo"'],
      ['12 Oct, 8:40 pm', 'Maruf', 'Created', ''],
    ]);
  });

  test('the page offers what I may do with the entry, and nothing else', async function (assert) {
    // GIVEN an entry I may edit and delete, one waiting for me, one I may
    //       withdraw, and one I may do nothing with
    // WHEN  each is open
    // THEN  Edit, Delete, Confirm and Reject, and Withdraw show only when
    //       the API says I may
    const buttons = [
      '[data-test-edit-entry]',
      '[data-test-delete-entry]',
      '[data-test-confirm-entry]',
      '[data-test-reject-entry]',
      '[data-test-withdraw-entry]',
    ];
    const cases = [
      {
        may: { can_edit: true, can_delete: true },
        shown: ['[data-test-edit-entry]', '[data-test-delete-entry]'],
      },
      {
        may: { can_confirm: true },
        shown: ['[data-test-confirm-entry]', '[data-test-reject-entry]'],
      },
      { may: { can_withdraw: true }, shown: ['[data-test-withdraw-entry]'] },
      { may: {}, shown: [] },
    ];
    this.owner.lookup('service:session').me = me('member');
    const entries = this.owner.lookup('service:entries');

    for (const { may, shown } of cases) {
      entries.opened = entry({ ...may, history: [] });
      await render(<template><EntryPage /></template>);

      assert.deepEqual(
        buttons.filter((button) => document.querySelector(button)),
        shown,
        JSON.stringify(may),
      );
    }
  });

  test('Edit opens the form filled from the entry and sends the changes with why', async function (assert) {
    // GIVEN my ৳450 of 12 Dec wait: ৳300 from the grocery fund and ৳150
    //       from my pocket, "Potatoes, onions, eggs", with a receipt
    // WHEN  I press Edit, write "typo" as why and press Save changes
    // THEN  the form shows the date, amount, items, Paid from and the
    //       fund's part, has no Bought by and says nothing of who
    //       confirms; it sends them with "typo" and no id or member; the
    //       popup closes on the answer
    const sent: GroceryEditFields[] = [];
    const mine = entry({
      member: { id: ME_ID, name: 'Maruf' },
      pocket_part: '150.00',
      shared_part: '300.00',
      shared_from: 'held',
      fund: GROCERY_FUND,
      can_edit: true,
      history: [],
      spendable: spendable(cashOf(GROCERY_FUND, { held: '500.00' })),
    });
    worker.use(choicesApi(), editEntryApi({ ...mine, amount: '450.00' }, sent));
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = mine;
    await render(<template><EntryPage /></template>);

    await click('[data-test-edit-entry]');
    assert.dom('[data-test-groceries-date]').hasValue('2026-12-12');
    assert.dom('[data-test-groceries-amount]').hasValue('450');
    assert
      .dom('[data-test-groceries-items]')
      .hasValue('Potatoes, onions, eggs');
    assert.dom('[data-test-groceries-paid-from]').hasValue(GROCERY_FUND_ID);
    assert.dom('[data-test-groceries-shared-part]').hasValue('300');
    assert.dom('[data-test-groceries-bought-by]').doesNotExist();
    assert.dom('[data-test-groceries-who-confirms]').doesNotExist();
    assert.dom('[data-test-save-groceries]').hasText('Save changes');
    await fillIn('[data-test-groceries-reason]', 'typo');
    await click('[data-test-save-groceries]');

    assert.deepEqual(sent, [
      {
        kind: 'grocery',
        occurred_on: '2026-12-12',
        amount: '450',
        items: 'Potatoes, onions, eggs',
        receipt_id: RECEIPT_ID,
        paid_from: 'held',
        fund_id: GROCERY_FUND_ID,
        with_pocket: true,
        shared_part: '300',
        reason: 'typo',
      },
    ]);
    assert.dom('[data-test-add-groceries]').doesNotExist();
  });

  test('Fix and send again on my rejected groceries opens the form wanting a new receipt', async function (assert) {
    // GIVEN my ৳450 of groceries, rejected, with a receipt
    // WHEN  I press Fix and send again, add a new receipt and press Send
    //       again
    // THEN  there is no Edit; the form's receipt is empty, reading "+ New
    //       receipt (required)", and Send again is off until one is added;
    //       the edit sends the new receipt, and the page reads Waiting
    const sent: GroceryEditFields[] = [];
    const rejected = entry({
      member: { id: ME_ID, name: 'Maruf' },
      receipt_id: '01a1fd00-0000-7000-8000-0000000f00aa',
      status: 'rejected',
      decided_by: 'Rabbi Hasan',
      reject_reason: 'receipt_unclear',
      can_edit: true,
      history: [],
      spendable: spendable(),
    });
    worker.use(
      choicesApi(),
      ...uploadsApi(),
      editEntryApi(
        {
          ...rejected,
          receipt_id: RECEIPT_ID,
          status: 'waiting',
          decided_by: null,
          reject_reason: null,
        },
        sent,
      ),
    );
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = rejected;
    await render(<template><EntryPage /></template>);

    assert.dom('[data-test-edit-entry]').doesNotExist();
    await click('[data-test-fix-entry]');
    assert.dom('[data-test-receipt]').hasText('+ New receipt (required)');
    assert.dom('[data-test-save-groceries]').hasText('Send again').isDisabled();
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      sent.map((each) => each.receipt_id),
      [RECEIPT_ID],
    );
    assert.dom('[data-test-entry-status]').hasText('Waiting');
  });

  test('Fix and send again on my rejected bill paid opens the bill form for that bill', async function (assert) {
    // GIVEN my ৳1,000 of 12 Dec toward the cook's bill, paid to Rahima from
    //       my pocket, rejected
    // WHEN  I press Fix and send again, add a new receipt and press Send
    //       again
    // THEN  the bill form shows the cook's bill, which can't be changed,
    //       and ৳1,000; it sends the bill paid with the new receipt and no
    //       bill
    const sent: EditFields[] = [];
    const rejected = entry({
      kind: 'bill',
      member: { id: ME_ID, name: 'Maruf' },
      amount: '1000.00',
      pocket_part: '1000.00',
      bill_category: COOK,
      bill: COOK_BILL_REF,
      paid_to: { id: paidToRahima.id, name: paidToRahima.name },
      note: null,
      receipt_id: '01a1fd00-0000-7000-8000-0000000f00aa',
      status: 'rejected',
      decided_by: 'Rabbi Hasan',
      reject_reason: 'amount_mismatch',
      can_edit: true,
      history: [],
      spendable: spendable(),
    });
    worker.use(
      ...uploadsApi(),
      editEntryApi(
        {
          ...rejected,
          receipt_id: RECEIPT_ID,
          status: 'waiting',
          decided_by: null,
          reject_reason: null,
        },
        sent,
      ),
    );
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = rejected;
    await render(<template><EntryPage /></template>);

    await click('[data-test-fix-entry]');
    assert.dom('[data-test-expense-bill]').hasText('Cook').isDisabled();
    assert.dom('[data-test-expense-amount]').hasValue('1000');
    assert.dom('[data-test-save-expense]').hasText('Send again').isDisabled();
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(sent, [
      {
        kind: 'bill',
        occurred_on: '2026-12-12',
        amount: '1000',
        paid_from: 'pocket',
        with_pocket: false,
        note: null,
        paid_to_contact_id: paidToRahima.id,
        receipt_id: RECEIPT_ID,
      },
    ]);
    assert.dom('[data-test-entry-status]').hasText('Waiting');
  });

  test('household things show their items, and Edit starts from them and sends the changes', async function (assert) {
    // GIVEN my LED bulbs ৳180 and bucket ৳250.50 wait, paid from my pocket
    // WHEN  I press Edit, make the bucket ৳260 and press Save changes
    // THEN  the page lists both items with their prices; the form starts
    //       from them, with their sum and no "What was it?"; it sends both,
    //       the bucket at ৳260, with no amount or note
    const sent: EditFields[] = [];
    const mine = entry({
      kind: 'bill',
      member: { id: ME_ID, name: 'Maruf' },
      amount: '430.50',
      pocket_part: '430.50',
      note: null,
      lines: [
        { name: 'LED bulbs', price: '180.00' },
        { name: 'Bucket', price: '250.50' },
      ],
      bill_category: {
        id: household.id,
        name: household.name,
        bill_class: 'other',
        starting: 'household',
      },
      bill_name: 'LED bulbs, Bucket',
      can_edit: true,
      history: [],
      spendable: spendable(),
    });
    worker.use(choicesApi([household]), editEntryApi(mine, sent));
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = mine;
    await render(<template><EntryPage /></template>);

    assert.deepEqual(texts('[data-test-entry-line]'), [
      'LED bulbs ৳180',
      'Bucket ৳250.50',
    ]);
    await click('[data-test-edit-entry]');
    assert.dom('[data-test-expense-note]').doesNotExist();
    assert.dom('[data-test-expense-amount]').hasValue('430.50');
    await fillIn('[data-test-line="1"] [data-test-line-price]', '260');
    await click('[data-test-save-expense]');

    assert.deepEqual(sent, [
      {
        kind: 'bill',
        occurred_on: '2026-12-12',
        lines: [
          { name: 'LED bulbs', price: '180' },
          { name: 'Bucket', price: '260' },
        ],
        paid_from: 'pocket',
        with_pocket: false,
        paid_to_contact_id: null,
        receipt_id: RECEIPT_ID,
      },
    ]);
    assert.dom('[data-test-bill-form]').doesNotExist();
  });

  test('a payment says what it was for, how it was paid and to whom', async function (assert) {
    // GIVEN Maruf paid ৳3,887.50 of rent to Hijam by bKash on 12 Dec,
    //       transaction ID 8F3K2Q
    // WHEN  I open it
    // THEN  it reads "Payment · December", "Rent" as its title, ৳3,887.50,
    //       "12 Dec 2026 · paid by Maruf to Hijam · bKash · Transaction ID
    //       8F3K2Q", and no pocket line
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      kind: 'fund_in',
      occurred_on: '2026-12-12',
      amount: '3887.50',
      pocket_part: '3887.50',
      fund: HOME_FUND,
      holder: { id: HIJAM.id, name: HIJAM.name },
      paid_for: 'rent',
      method: 'bkash',
      transaction_ref: '8F3K2Q',
      note: null,
      lines: [],
      history: [],
    });

    await render(<template><EntryPage /></template>);

    assert.dom('[data-test-entry-eyebrow]').hasText('Payment · December');
    assert.dom('[data-test-entry-title]').hasText('Rent');
    assert.dom('[data-test-entry-amount]').hasText('৳3,887.50');
    assert
      .dom('[data-test-entry-facts]')
      .hasText(
        '12 Dec 2026 · paid by Maruf to Hijam · bKash · Transaction ID 8F3K2Q',
      );
    assert.dom('[data-test-entry-paid]').doesNotExist();
  });

  const moves = [
    // [the money that moved, its title, its facts]
    [
      giveEntry({ fund: HOME_FUND, bill_name: 'Plumber' }),
      'Given for Plumber',
      '12 Dec 2026 · from Hijam to Maruf · home fund',
    ],
    [
      handoverEntry(),
      'Handed over',
      '12 Dec 2026 · from Maruf to Hijam · home fund',
    ],
    [
      handoverEntry({ fund: GROCERY_FUND, shared_from: 'given' }),
      'Handed back',
      '12 Dec 2026 · from Maruf to Hijam · grocery fund',
    ],
    [
      refundEntry({ transaction_ref: '8F3K2Q' }),
      'Refund',
      '12 Dec 2026 · from Rabbi to Hijam · home fund · bKash · Transaction ID 8F3K2Q',
    ],
    [
      handoverEntry({ member: HIJAM, holder: HIJAM, to_fund: SOFA }),
      'Moved to New sofa',
      '12 Dec 2026 · from the home fund to New sofa · Hijam keeps it',
    ],
    [
      handoverEntry({ fund: SOFA, to_fund: HOME_FUND }),
      'Moved to the home fund',
      '12 Dec 2026 · from New sofa to the home fund · from Maruf to Hijam',
    ],
  ] as const;
  for (const [moved, title, facts] of moves) {
    test(`money that moved says what it was, between whom, and goes back to Funds (${title})`, async function (assert) {
      // GIVEN an entry of 12 December: ${title}
      // WHEN  I open it
      // THEN  it reads "Money moved · December", "${title}" as its title and
      //       "${facts}", with no pocket line; "‹ Funds" goes to December's
      //       Funds
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      this.owner.lookup('service:session').me = me('member');
      this.owner.lookup('service:entries').opened = { ...moved, history: [] };

      await render(<template><EntryPage /></template>);

      assert.dom('[data-test-entry-eyebrow]').hasText('Money moved · December');
      assert.dom('[data-test-entry-title]').hasText(title);
      assert.dom('[data-test-entry-facts]').hasText(facts);
      assert.dom('[data-test-entry-paid]').doesNotExist();
      assert
        .dom('[data-test-back-to-funds]')
        .hasText('‹ Funds')
        .hasAttribute('href', '/funds?month=2026-12-01');
    });
  }

  test('money put in goes back to Funds too', async function (assert) {
    // GIVEN Maruf's ৳1,000 put in the grocery fund on 12 December
    // WHEN  I open it
    // THEN  "‹ Funds" goes to December's Funds
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = fundInEntry({ history: [] });

    await render(<template><EntryPage /></template>);

    assert
      .dom('[data-test-back-to-funds]')
      .hasText('‹ Funds')
      .hasAttribute('href', '/funds?month=2026-12-01');
  });

  test('a bill paid names its bill, who paid it and whom it was paid to', async function (assert) {
    // GIVEN Maruf's ৳1,600 of 12 Dec toward the cook's bill, paid to Rahima
    //       Begum from his pocket
    // WHEN  I (a member) open it
    // THEN  the eyebrow reads "Bill entry · December", the title "Cook",
    //       and the facts "12 Dec 2026 · paid by Maruf to Rahima Begum · paid
    //       from their pocket"
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      kind: 'bill',
      amount: '1600.00',
      pocket_part: '1600.00',
      bill_category: COOK,
      bill: COOK_BILL_REF,
      paid_to: { id: paidToRahima.id, name: paidToRahima.name },
      note: null,
      history: [],
    });

    await render(<template><EntryPage /></template>);

    assert.dom('[data-test-entry-eyebrow]').hasText('Bill entry · December');
    assert.dom('[data-test-entry-title]').hasText('Cook');
    assert
      .dom('[data-test-entry-facts]')
      .hasText(
        '12 Dec 2026 · paid by Maruf to Rahima Begum · paid from their pocket',
      );
  });

  test('Edit on a waiting payment opens the payment form filled in and sends the changes with why', async function (assert) {
    // GIVEN my ৳3,887.50 of rent of 12 Dec to Hijam by bKash, transaction
    //       ID 8F3K2Q, with a receipt, waits; Rabbi and Hijam hold the
    //       home fund
    // WHEN  I press Edit, choose Cash, write "wrong method" as why and
    //       press Save changes
    // THEN  the form shows the date, amount, method, transaction ID and
    //       Hijam as who got it, says nothing of who confirms, and sends
    //       the payment with its purpose, no transaction ID and "wrong
    //       method"; the popup
    //       closes on the answer
    const sent: Array<GroceryEditFields | FundInEditFields> = [];
    const rent = entry({
      kind: 'fund_in',
      member: { id: ME_ID, name: 'Maruf' },
      occurred_on: '2026-12-12',
      amount: '3887.50',
      pocket_part: '3887.50',
      fund: HOME_FUND,
      holder: { id: HIJAM.id, name: HIJAM.name },
      paid_for: 'rent',
      method: 'bkash',
      transaction_ref: '8F3K2Q',
      note: null,
      lines: [],
      can_edit: true,
      history: [],
    });
    worker.use(
      ...fundsApi([
        groceryFund(),
        homeFund({
          holders: [holder(owner, '0.00', 'owner'), holder(HIJAM)],
        }),
      ]),
      editEntryApi({ ...rent, method: 'cash', transaction_ref: null }, sent),
    );
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = rent;
    await render(<template><EntryPage /></template>);

    await click('[data-test-edit-entry]');
    assert.dom('[data-test-payment-date]').hasValue('2026-12-12');
    assert.dom('[data-test-payment-amount]').hasValue('3887.50');
    assert.dom('[data-test-payment-method]').hasValue('bkash');
    assert.dom('[data-test-payment-ref]').hasValue('8F3K2Q');
    assert.dom('[data-test-who-got-it]').hasValue(HIJAM.id);
    assert.dom('[data-test-payment-who-confirms]').doesNotExist();
    assert.dom('[data-test-save-payment]').hasText('Save changes');
    await fillIn('[data-test-payment-method]', 'cash');
    await fillIn('[data-test-payment-reason]', 'wrong method');
    await click('[data-test-save-payment]');

    assert.deepEqual(sent, [
      {
        kind: 'fund_in',
        occurred_on: '2026-12-12',
        amount: '3887.50',
        receipt_id: RECEIPT_ID,
        paid_for: 'rent',
        method: 'cash',
        holder_id: HIJAM.id,
        reason: 'wrong method',
      },
    ]);
    assert.dom('[data-test-payment-form]').doesNotExist();
  });

  test('a return shows what went back, what was taken, both receipts and its entry', async function (assert) {
    // GIVEN Maruf's waiting return on 14 Dec: ৳800 of wire back, a ৳350
    //       plug taken instead, Wrong item, with the slip and the plug's
    //       receipt; I am the owner
    // WHEN  I open it and open each receipt
    // THEN  it reads "Return · December" with ৳450, lists Value returned
    //       ৳800, Taken instead Plug, 2-pin ৳350, Money back ৳450 and
    //       Reason Wrong item, links to its entry, opens both receipts, and
    //       offers Confirm and Reject
    worker.use(...uploadsApi());
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:entries').opened = returnEntry({
      status: 'waiting',
      can_confirm: true,
      history: [],
    });
    const tab = { location: { href: '' } };
    const opened: string[] = [];
    const realOpen = window.open.bind(window);
    window.open = (() => tab) as unknown as typeof window.open;

    await render(<template><EntryPage /></template>);
    try {
      await click('[data-test-open-receipt]');
      opened.push(tab.location.href);
      await click('[data-test-open-taken-receipt]');
      opened.push(tab.location.href);
    } finally {
      window.open = realOpen;
    }

    assert.dom('[data-test-entry-eyebrow]').hasText('Return · December');
    assert.dom('[data-test-entry-amount]').hasText('৳450');
    assert.deepEqual(texts('[data-test-entry-return-fact]'), [
      'Value returned ৳800',
      'Taken instead Plug, 2-pin ৳350',
      'Money back ৳450',
      'Reason Wrong item',
    ]);
    assert
      .dom('[data-test-return-of]')
      .hasAttribute('href', `/expenses/entries/${ENTRY_ID}`);
    assert.deepEqual(opened, [
      viewUrl('01a1fd00-0000-7000-8000-0000000f0e01'),
      viewUrl('01a1fd00-0000-7000-8000-0000000f0e02'),
    ]);
    assert.dom(`[data-test-confirm-entry="${RETURN_ID}"]`).exists();
    assert.dom(`[data-test-reject-entry="${RETURN_ID}"]`).exists();
  });

  test('an entry shows its money back and lists its returns; Return or exchange only while it can be returned', async function (assert) {
    // GIVEN Maruf's confirmed ৳800 of wire: a confirmed return with ৳450
    //       back, and a waiting one with ৳100 back; it can still be
    //       returned
    // WHEN  I open it; then it can't be returned any more
    // THEN  it reads "Returned ৳450", lists each return with its day,
    //       money back and status, linked to it, and offers Return or
    //       exchange; then it doesn't
    const later = '01a1fd00-0000-7000-8000-0000000e0e02';
    const entries = this.owner.lookup('service:entries');
    this.owner.lookup('service:session').me = me('member');
    const wire = (canReturn: boolean) =>
      entry({
        amount: '800.00',
        pocket_part: '800.00',
        status: 'confirmed',
        money_back: '450.00',
        can_return: canReturn,
        returns: [
          returnEntry({
            id: later,
            amount: '100.00',
            returned: '100.00',
            taken: '0.00',
            occurred_on: '2026-12-15',
          }),
          returnEntry({ status: 'confirmed' }),
        ],
        history: [],
      });
    entries.opened = wire(true);

    await render(<template><EntryPage /></template>);

    assert.dom('[data-test-entry-returned]').hasText('Returned ৳450');
    assert.deepEqual(texts('[data-test-entry-return]'), [
      '15 Dec · ৳100 back · Waiting',
      '14 Dec · ৳450 back · Confirmed',
    ]);
    assert
      .dom(`[data-test-entry-return="${RETURN_ID}"]`)
      .hasAttribute('href', `/expenses/entries/${RETURN_ID}`);
    assert
      .dom('[data-test-return-entry]')
      .hasAttribute('href', `/expenses/entries/${ENTRY_ID}/return`);

    entries.opened = wire(false);
    await settled();

    assert.dom('[data-test-return-entry]').doesNotExist();
  });

  test('Send correction on my confirmed groceries sends it, and the page says it is pending', async function (assert) {
    // GIVEN my confirmed ৳340 of eggs and bread
    // WHEN  I press Send correction, write why and send it
    // THEN  there is no Edit; the popup is titled "Send correction" and
    //       closes; the entry, read again, has its correction pending
    const eggs = entry({
      member: { id: ME_ID, name: 'Maruf' },
      amount: '340.00',
      pocket_part: '340.00',
      note: 'Eggs, bread',
      status: 'confirmed',
      can_correct: true,
      history: [],
    });
    worker.use(
      choicesApi(),
      correctEntryApi(() => correctionEntry()),
      entryApi({
        ...eggs,
        can_correct: false,
        pending_correction: { id: CORRECTION_ID, amount: '340.00' },
      }),
    );
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = eggs;
    await render(<template><EntryPage /></template>);

    assert.dom('[data-test-edit-entry]').doesNotExist();
    await click('[data-test-correct-entry]');
    assert.dom('dialog h2').hasText('Send correction');
    await fillIn('[data-test-groceries-reason]', 'Wrong date');
    await click('[data-test-save-groceries]');

    assert.dom('[data-test-add-groceries]').doesNotExist();
    assert.dom('[data-test-correct-entry]').doesNotExist();
    assert.dom('[data-test-entry-status]').hasText('Correction pending · ৳340');
  });

  test("the owner's Edit on a confirmed bill paid on the spot saves a correction and opens it", async function (assert) {
    // GIVEN Maruf's confirmed ৳300 of bulbs under Household, paid on the
    //       spot from his pocket
    // WHEN  Rabbi (owner) presses Edit, chooses Cook as the bill, writes
    //       why and saves
    // THEN  there is no Send correction; the form offers the home's bills
    //       and contacts and "Save correction"; the new version's page opens
    const sent: CorrectionFields[] = [];
    const opened: unknown[] = [];
    const bulbs = entry({
      kind: 'bill',
      amount: '300.00',
      pocket_part: '300.00',
      bill_category: {
        id: household.id,
        name: household.name,
        bill_class: 'other',
        starting: 'household',
      },
      note: 'Bulbs',
      status: 'confirmed',
      can_correct: true,
      history: [],
      spendable: spendable(),
    });
    worker.use(
      choicesApi([household, billCategory()], [rahima]),
      correctEntryApi(
        () => correctionEntry({ kind: 'bill', status: 'confirmed' }),
        sent,
      ),
    );
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:entries').opened = bulbs;
    const router = this.owner.lookup('service:router');
    router.transitionTo = ((...to: unknown[]) => {
      opened.push(to);
    }) as unknown as typeof router.transitionTo;
    await render(<template><EntryPage /></template>);

    assert.dom('[data-test-correct-entry]').doesNotExist();
    await click('[data-test-edit-entry]');
    assert.dom('[data-test-save-expense]').hasText('Save correction');
    assert.dom('[data-test-expense-paid-to]').includesText(rahima.name);
    await fillIn('[data-test-expense-bill]', billCategory().id);
    await fillIn('[data-test-expense-reason]', 'Wrong bill');
    await click('[data-test-save-expense]');

    assert.deepEqual(
      (sent as BillCorrection[]).map((each) => each.bill_category_id),
      [billCategory().id],
    );
    assert.deepEqual(opened, [['authenticated.expenses.entry', CORRECTION_ID]]);
  });

  test('a corrected entry links to its current version and offers no Edit', async function (assert) {
    // GIVEN Maruf's groceries, replaced by their correction
    // WHEN  I open the old version
    // THEN  it reads "Corrected · see the current one ›", linked to the
    //       current one, with nothing to edit or correct
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:entries').opened = entry({
      status: 'replaced',
      replaced_by: CORRECTION_ID,
      history: [],
    });

    await render(<template><EntryPage /></template>);

    assert
      .dom('[data-test-current-version]')
      .hasText('Corrected · see the current one ›')
      .hasAttribute('href', `/expenses/entries/${CORRECTION_ID}`);
    assert.dom('[data-test-edit-entry]').doesNotExist();
    assert.dom('[data-test-correct-entry]').doesNotExist();
  });

  test("a payment of a bill the home owed links to that bill's page", async function (assert) {
    // GIVEN Maruf's ৳1,000 toward the cook's bill, then ৳300 of bulbs, of no
    //       bill the home owed
    // WHEN  each one's page shows
    // THEN  the first has "See the bill ›" to the cook's bill; the bulbs
    //       don't
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member');
    const entries = this.owner.lookup('service:entries');
    entries.opened = entry({
      kind: 'bill',
      bill_category: COOK,
      bill: COOK_BILL_REF,
      history: [],
    });
    await render(<template><EntryPage /></template>);

    assert
      .dom('[data-test-see-bill]')
      .hasText('See the bill ›')
      .hasAttribute('href', `/expenses/bills/${COOK_BILL_REF.id}`);

    entries.opened = entry({ kind: 'bill', note: 'Bulbs', history: [] });
    await settled();
    assert.dom('[data-test-see-bill]').doesNotExist();
  });

  test("a bill's page shows its note", async function (assert) {
    // GIVEN Maruf's payment toward the cook's bill, noted "December salary"
    // WHEN  I (a member) open it
    // THEN  its page says so
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = entry({
      kind: 'bill',
      bill_category: COOK,
      bill: COOK_BILL_REF,
      note: null,
      history: [],
    });

    await render(<template><EntryPage /></template>);

    assert.dom('[data-test-entry-note]').hasText('December salary');
  });

  test('groceries say whom they were paid to, and Edit starts with them', async function (assert) {
    // GIVEN my ৳450 of groceries of 12 Dec, paid to Karim Store, wait; Karim
    //       Store has left the contacts since
    // WHEN  I open them, press Edit, take Karim Store off and save
    // THEN  the page says they were bought from Karim Store; Paid to starts
    //       with them; the edit sends no one
    const sent: GroceryEditFields[] = [];
    const karim = {
      id: '01a1fd00-0000-7000-8000-0000000001c9',
      name: 'Karim Store',
    };
    const mine = entry({
      member: { id: ME_ID, name: 'Maruf' },
      paid_to: karim,
      can_edit: true,
      history: [],
      spendable: spendable(),
    });
    worker.use(choicesApi([], [rahima]), editEntryApi(mine, sent));
    this.owner.lookup('service:session').me = me('member');
    this.owner.lookup('service:entries').opened = mine;
    await render(<template><EntryPage /></template>);
    assert
      .dom('[data-test-entry-facts]')
      .hasText(
        '12 Dec 2026 · bought by Maruf from Karim Store · paid from my pocket',
      );

    await click('[data-test-edit-entry]');
    assert.dom('[data-test-expense-paid-to]').hasValue(karim.id);
    await select('[data-test-expense-paid-to]', '');
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      sent.map(({ paid_to_contact_id }) => paid_to_contact_id),
      [null],
    );
  });

  test('an expense says it was paid from a new fund by the name it was given', async function (assert) {
    // GIVEN Maruf's groceries paid from New sofa and his pocket
    // WHEN  Rabbi (owner) opens them
    // THEN  it says "paid from New sofa + pocket", its name as it is
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:entries').opened = entry({
      pocket_part: '50.00',
      shared_part: '400.00',
      shared_from: 'held',
      fund: SOFA,
      history: [],
    });

    await render(<template><EntryPage /></template>);

    assert
      .dom('[data-test-entry-facts]')
      .includesText('paid from New sofa + pocket');
  });

  test("an expense a closed fund paid says why it can't change", async function (assert) {
    // GIVEN Maruf's groceries paid from New sofa, closed since: the API lets
    //       nobody change them and says why
    // WHEN  Rabbi (owner) opens them
    // THEN  the page says it, with no button to return, edit, correct or
    //       delete them
    const why = "New sofa is closed, so what it paid for can't change.";
    this.owner.lookup('service:session').me = me('owner');
    this.owner.lookup('service:entries').opened = entry({
      status: 'confirmed',
      pocket_part: '0.00',
      shared_part: '450.00',
      shared_from: 'held',
      fund: SOFA,
      history: [],
      cant_change: why,
    });

    await render(<template><EntryPage /></template>);

    assert.dom('[data-test-cant-change]').hasText(why);
    for (const button of [
      'return-entry',
      'edit-entry',
      'correct-entry',
      'delete-entry',
    ]) {
      assert.dom(`[data-test-${button}]`).doesNotExist();
    }
  });

  const editable = {
    status: 'waiting' as const,
    can_edit: true,
    history: [],
    spendable: spendable(),
  };
  for (const [what, edited] of [
    ['groceries', entry(editable)],
    [
      'a bill paid on the spot',
      entry({ ...editable, kind: 'bill', bill_category: COOK }),
    ],
  ] as const) {
    test(`Edit on ${what} asks only for the choices`, async function (assert) {
      // GIVEN the page of ${what} is open
      // WHEN  the owner presses Edit
      // THEN  only the choices are asked for, not the contacts nor our bills
      const log = requestLog();
      worker.use(log.handler, choicesApi());
      this.owner.lookup('service:session').me = me('owner');
      this.owner.lookup('service:entries').opened = edited;
      await render(<template><EntryPage /></template>);
      log.clear();

      await click('[data-test-edit-entry]');

      assert.deepEqual(await log.sent(), ['GET entries/choices']);
    });
  }
});
