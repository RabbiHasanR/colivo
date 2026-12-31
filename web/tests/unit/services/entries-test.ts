import { module, test } from 'qunit';
import { delay, http, HttpResponse } from 'msw';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import type EntriesService from 'colivo-web/services/entries';
import type BillCategoriesService from 'colivo-web/services/bill-categories';
import type ContactsService from 'colivo-web/services/contacts';
import type HomeDetailsService from 'colivo-web/services/home-details';
import {
  billCategoriesApi,
  billCategory,
} from 'colivo-web/tests/helpers/bill-categories';
import { choicesApi } from 'colivo-web/tests/helpers/choices';
import {
  contactsApi,
  homeDetails,
  homeSavesApi,
  rahima,
  salma,
} from 'colivo-web/tests/helpers/contacts';
import {
  COOK,
  COOK_BILL_ID,
  COOK_BILL_REF,
  addBillApi,
  bill,
  billsToPay,
  billsToPayApi,
  payBillApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import { mealMonth, mealMonthApi } from 'colivo-web/tests/helpers/meals';
import { ApiError } from 'colivo-web/utils/api-error';
import { todayIn } from 'colivo-web/utils/dates';
import { DEFAULT_TIME_ZONE } from 'colivo-web/utils/months';
import {
  cashOf,
  ENTRY_ID,
  HIJAM,
  ME_ID,
  CORRECTION_ID,
  RECEIPT_ID,
  RETURN_ID,
  type ConfirmFields,
  type CorrectionFields,
  correctEntryApi,
  correctionEntry,
  decideEntryApi,
  deleteEntryApi,
  editEntryApi,
  editedSinceApi,
  type Entry,
  refundEntry,
  returnEntry,
  saveRefundApi,
  saveReturnApi,
  entriesApi,
  entriesMonth,
  entry,
  fundInEntry,
  entryApi,
  entryUpdatesApi,
  groceries,
  giveEntry,
  groceryEdit,
  handoverEntry,
  historyRow,
  movesApi,
  movesMonth,
  saveFundInApi,
  saveGiveApi,
  saveGroceriesApi,
  saveHandoverApi,
  monthSummary,
  spendableApi,
  whoCanPay,
  spends,
  spent,
  summaryApi,
} from 'colivo-web/tests/helpers/entries';
import {
  SECOND_PART_ID,
  fish,
  part,
  secondPart,
  type Part,
} from 'colivo-web/tests/helpers/parts';
import {
  GROCERY_FUND_ID,
  HOME_FUND_ID,
  MARUF,
  SHUSIL,
  fundTotals,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
  GROCERY_FUND,
  HOME_FUND,
  SOFA,
  SOFA_ID,
  newSofa,
} from 'colivo-web/tests/helpers/funds';

interface Owner {
  lookup(name: string): unknown;
}

function entriesService(owner: Owner): EntriesService {
  return owner.lookup('service:entries') as EntriesService;
}

const HIJAMS_ID = '01a1fd00-0000-7000-8000-0000000e0002';
/** Hijam's ৳620 of 10 Dec, confirmed. */
const hijams = entry({
  id: HIJAMS_ID,
  occurred_on: '2026-12-10',
  amount: '620.00',
  pocket_part: '620.00',
  member: HIJAM,
  status: 'confirmed',
});

/** The answer's part about the funds: the grocery fund, changed. */
const changedFunds = (fields: Parameters<typeof groceryFund>[0] = {}) => ({
  funds: [groceryFund(fields)],
});

module('Unit | Service | entries', function (hooks) {
  setupTest(hooks);
  setupMsw(hooks, summaryApi());

  /** Hijam's ৳50 of the fish: the second part, on its own page. */
  const hijamsPart = (fields: Partial<Entry> = {}, parts?: Part[]) =>
    fish(
      { id: SECOND_PART_ID, member: HIJAM, amount: '50.00', ...fields },
      parts,
    );

  test("a decision from another part's page shows on the expense's row, with no read", async function (assert) {
    // GIVEN December lists Maruf's and Hijam's fish, waiting; its row is
    //       Maruf's part
    // WHEN  I reject it from Hijam's part
    // THEN  the row says Rejected and why; one request was sent
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [fish({ can_confirm: true })] })),
      decideEntryApi(
        hijamsPart({ status: 'rejected', reject_reason: 'receipt_unclear' }),
      ),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    log.clear();

    await entries.reject(SECOND_PART_ID, { reason: 'receipt_unclear' });

    const [row] = entries.month!.entries;
    assert.deepEqual(
      [row?.id, row?.status, row?.reject_reason, row?.can_confirm],
      [ENTRY_ID, 'rejected', 'receipt_unclear', false],
    );
    assert.deepEqual(await log.sent(), [
      `POST entries/${SECOND_PART_ID}/reject`,
    ]);
  });

  test("a member's waiting correction of another part shows on the expense's row", async function (assert) {
    // GIVEN December lists Maruf's and Hijam's confirmed fish
    // WHEN  Hijam corrects his ৳50 to ৳40, which waits
    // THEN  the row's second part says the correction waits; only his part
    //       was read again, for its page
    const log = requestLog();
    const waits = { id: CORRECTION_ID, amount: '40.00' };
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [fish({ status: 'confirmed' })] })),
      correctEntryApi(() =>
        hijamsPart({ id: CORRECTION_ID, original_id: SECOND_PART_ID }),
      ),
      entryApi(
        hijamsPart({ status: 'confirmed', history: [] }, [
          part(),
          secondPart({ pending_correction: waits }),
        ]),
      ),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    log.clear();

    await entries.correct(SECOND_PART_ID, {
      kind: 'part',
      id: CORRECTION_ID,
      amount: '40',
      paid_from: 'pocket',
      with_pocket: false,
      receipt_id: RECEIPT_ID,
      reason: 'Typed it wrong',
    });

    const [row] = entries.month!.entries;
    assert.deepEqual(row?.split?.parts[1]?.pending_correction, waits);
    assert.deepEqual(await log.sent(), [
      `POST entries/${SECOND_PART_ID}/corrections`,
      `GET entries/${SECOND_PART_ID}`,
    ]);
  });

  test("a correction or a delete of another part shows on the expense's row, with no read", async function (assert) {
    // GIVEN December lists Maruf's and Hijam's confirmed fish, ৳150
    // WHEN  the owner corrects Hijam's ৳50 to ৳40, then deletes it all from
    //       the corrected part's page
    // THEN  the row is still Maruf's part, of ৳140; then it is gone; one
    //       request was sent for each
    const log = requestLog();
    const parts = [
      part(),
      secondPart({ id: CORRECTION_ID, amount: '40.00', pocket_part: '40.00' }),
    ];
    const corrected = hijamsPart(
      {
        id: CORRECTION_ID,
        original_id: SECOND_PART_ID,
        amount: '40.00',
        status: 'confirmed',
        split: { amount: '140.00', kept: '140.00', parts },
      },
      parts,
    );
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [fish({ status: 'confirmed' })] })),
      correctEntryApi(() => corrected),
      deleteEntryApi({ ...corrected, status: 'deleted' }),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    log.clear();

    await entries.correct(SECOND_PART_ID, {
      kind: 'part',
      id: CORRECTION_ID,
      amount: '40',
      paid_from: 'pocket',
      with_pocket: false,
      receipt_id: RECEIPT_ID,
      reason: 'Typed it wrong',
    });

    assert.deepEqual(
      entries.month!.entries.map(({ id, split }) => [id, split?.amount]),
      [[ENTRY_ID, '140.00']],
    );

    await entries.delete(CORRECTION_ID, { reason: 'entered_twice' });

    assert.deepEqual(entries.month!.entries, []);
    assert.deepEqual(await log.sent(), [
      `POST entries/${SECOND_PART_ID}/corrections`,
      `POST entries/${CORRECTION_ID}/delete`,
    ]);
  });

  test("a member's waiting save is added to the month read, with no second read", async function (assert) {
    // GIVEN December's groceries, Hijam's ৳620 of 10 Dec, were read
    // WHEN  Maruf saves ৳450 bought on 12 Dec, which waits, and the month
    //       is shown again
    // THEN  only the save is sent, and the month lists his entry first
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [hijams] })),
      saveGroceriesApi(() => entry()),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    log.clear();

    await entries.saveGroceries(groceries());
    await entries.readMonth();

    assert.deepEqual(await log.sent(), ['POST entries/groceries']);
    assert.deepEqual(
      entries.month?.entries.map((each) => each.id),
      [ENTRY_ID, HIJAMS_ID],
    );
  });

  test('a waiting save dated in another month makes that month read again when next opened', async function (assert) {
    // GIVEN November's groceries (none) were read, then December's are shown
    // WHEN  Maruf saves ৳450 bought on 20 Nov, which waits, and November is
    //       opened again
    // THEN  nothing is read at the save; opening November reads it again,
    //       and it lists his entry
    const log = requestLog();
    const november = entriesMonth({ month: '2026-11-01' });
    const saved = entry({ occurred_on: '2026-11-20' });
    let novemberEntries: Entry[] = [];
    worker.use(
      log.handler,
      http.get('*/api/v1/entries', ({ request }) => {
        const month = new URL(request.url).searchParams.get('month');
        const data =
          month === '2026-11-01'
            ? { ...november, entries: novemberEntries }
            : entriesMonth({ entries: [hijams] });
        return HttpResponse.json({ success: true, message: 'Entries', data });
      }),
      saveGroceriesApi(() => {
        novemberEntries = [saved];
        return saved;
      }),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth('2026-11-01');
    await entries.readMonth();
    log.clear();

    await entries.saveGroceries(groceries({ occurred_on: '2026-11-20' }));
    assert.deepEqual(await log.sent(), ['POST entries/groceries']);
    await entries.readMonth('2026-11-01');

    assert.deepEqual(await log.sent(), [
      'POST entries/groceries',
      'GET entries?month=2026-11-01',
      'GET entries/summary?month=2026-11-01',
    ]);
    assert.deepEqual(
      entries.month?.entries.map((each) => each.id),
      [ENTRY_ID],
    );
  });

  test("a confirmed save shows the entry and the answer's total with no second read", async function (assert) {
    // GIVEN December's groceries (Hijam's ৳620) and Meals were read
    // WHEN  the owner saves ৳450 of groceries, saved confirmed, the answer
    //       carrying December's new total ৳1,070
    // THEN  only the save is sent: the month lists the entry first, with
    //       the answer's total; Meals and the month are read again only
    //       when next shown
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [hijams] })),
      mealMonthApi(mealMonth()),
      saveGroceriesApi(() => ({
        ...entry({ status: 'confirmed', created_by: 'Rabbi Hasan' }),
        spent: spent('1070.00'),
      })),
    );
    const entries = entriesService(this.owner);
    const meals = this.owner.lookup('service:meals');
    await entries.readMonth();
    await meals.readMonth();
    log.clear();

    await entries.saveGroceries(groceries());

    assert.deepEqual(await log.sent(), ['POST entries/groceries']);
    assert.deepEqual(
      entries.month?.entries.map((each) => each.id),
      [ENTRY_ID, HIJAMS_ID],
    );
    assert.strictEqual(entries.summary?.spent.groceries, '1070.00');
    await meals.readMonth();
    await entries.readMonth();
    assert.deepEqual(await log.sent(), [
      'POST entries/groceries',
      'GET meals',
      'GET entries',
      'GET entries/summary',
    ]);
  });

  test("a confirmed bill's save sets what the month spent from the answer, with no second read of the entries", async function (assert) {
    // GIVEN December's entries were read: ৳800 spent on groceries
    // WHEN  the owner pays the ৳1,050 internet bill, saved confirmed, the
    //       answer saying December spent ৳800 on groceries, ৳1,050 on bills
    // THEN  the month says so, with the bill in its list; nothing is read
    //       again
    const log = requestLog();
    const internet = entry({
      kind: 'bill',
      bill_name: 'Internet',
      note: null,
      status: 'confirmed',
    });
    worker.use(
      log.handler,
      entriesApi(),
      summaryApi({ spent: spent('800.00') }),
      payBillApi(() => ({ ...internet, spent: spent('800.00', '1050.00') })),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    log.clear();

    await entries.payBill({
      id: ENTRY_ID,
      bill_category_id: '01a1fd00-0000-7000-8000-0000000000d2',
      occurred_on: '2026-12-12',
      amount: '1050',
      paid_from: 'pocket',
      with_pocket: false,
      receipt_id: RECEIPT_ID,
    });

    assert.deepEqual(entries.summary?.spent, {
      total: '1850.00',
      groceries: '800.00',
      bills: '1050.00',
    });
    assert.deepEqual(
      entries.month?.entries.map((each) => each.id),
      [ENTRY_ID],
    );
    assert.deepEqual(await log.sent(), ['POST entries/bills']);
  });

  test('confirming an entry of the month on screen sets its total from the answer, with no second read', async function (assert) {
    // GIVEN December's groceries were read: Hijam's ৳620, confirmed, and
    //       Maruf's ৳450, waiting
    // WHEN  the owner confirms Maruf's, the answer carrying December's new
    //       total ৳1,070
    // THEN  only the confirm is sent, and the month's total is ৳1,070
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(
        entriesMonth({
          entries: [entry({ can_confirm: true }), hijams],
        }),
      ),
      decideEntryApi({
        ...entry({ status: 'confirmed', decided_by: 'Rabbi Hasan' }),
        spent: spent('1070.00'),
      }),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    log.clear();

    await entries.confirm(entry());

    assert.deepEqual(await log.sent(), [`POST entries/${ENTRY_ID}/confirm`]);
    assert.strictEqual(entries.summary?.spent.groceries, '1070.00');
  });

  test('confirming groceries edited since shows them as they are now on their page', async function (assert) {
    // GIVEN the owner has the page of Maruf's ৳450 of groceries open, and he
    //       has since edited them to ৳5,000
    // WHEN  the owner confirms what the page shows
    // THEN  the version on the page is sent and refused, the entry is read
    //       again, and the page shows ৳5,000, still waiting
    const sent: ConfirmFields[] = [];
    const log = requestLog();
    worker.use(log.handler, ...editedSinceApi(sent));
    const entries = entriesService(this.owner);
    const opened = entry({ can_confirm: true });
    entries.opened = opened;

    await assert.rejects(entries.confirm(opened), ApiError);

    assert.deepEqual(sent, [{ updated_at: opened.updated_at }]);
    assert.deepEqual(await log.sent(), [
      `POST entries/${ENTRY_ID}/confirm`,
      `GET entries/${ENTRY_ID}`,
    ]);
    assert.strictEqual(entries.opened?.amount, '5000.00');
    assert.strictEqual(entries.opened?.status, 'waiting');
  });

  test("money put in sends only its save; the funds shown again are its answer's, with nothing read", async function (assert) {
    // GIVEN the funds were read for a page now closed
    // WHEN  Maruf puts ৳2,000 in for Shusil, then the funds are shown again
    // THEN  only the save is sent; the grocery fund is as its answer says
    const log = requestLog();
    worker.use(
      log.handler,
      ...fundsApi(),
      saveFundInApi((fields) => ({
        ...entry({ id: fields.id, kind: 'fund_in', fund: GROCERY_FUND }),
        ...changedFunds({ total: '2000.00' }),
      })),
    );
    const funds = this.owner.lookup('service:funds');
    await funds.list();
    log.clear();

    await entriesService(this.owner).putMoneyIn({
      id: ENTRY_ID,
      fund_id: GROCERY_FUND_ID,
      holder_id: SHUSIL.id,
      occurred_on: '2026-12-12',
      amount: '2000',
      receipt_id: RECEIPT_ID,
    });
    const [grocery, home] = await funds.list();

    assert.deepEqual(await log.sent(), ['POST entries/fund-in']);
    assert.strictEqual(grocery?.total, '2000.00');
    assert.strictEqual(home?.kind, 'home');
  });

  /** Maruf's ৳450 of groceries, all from the grocery fund. */
  const fromTheFund = entry({
    pocket_part: '0.00',
    shared_part: '450.00',
    shared_from: 'held',
    fund: GROCERY_FUND,
  });
  const moves = [
    // [what is done, the entry answered, its request, the funds read again]
    [
      'saving fund groceries',
      fromTheFund,
      (service: EntriesService) =>
        service.saveGroceries(
          groceries({ paid_from: 'held', fund_id: GROCERY_FUND_ID }),
        ),
      'POST entries/groceries',
      ['GET funds'],
    ],
    [
      'confirming fund groceries',
      { ...fromTheFund, ...changedFunds(), status: 'confirmed' },
      (service: EntriesService) => service.confirm(entry()),
      `POST entries/${ENTRY_ID}/confirm`,
      [],
    ],
    [
      'rejecting fund groceries',
      { ...fromTheFund, ...changedFunds(), status: 'rejected' },
      (service: EntriesService) =>
        service.reject(ENTRY_ID, { reason: 'amount_mismatch', note: null }),
      `POST entries/${ENTRY_ID}/reject`,
      [],
    ],
    [
      'withdrawing fund groceries',
      { ...fromTheFund, ...changedFunds(), status: 'withdrawn' },
      (service: EntriesService) => service.withdraw(ENTRY_ID),
      `POST entries/${ENTRY_ID}/withdraw`,
      [],
    ],
    [
      'saving pocket groceries',
      entry(),
      (service: EntriesService) => service.saveGroceries(groceries()),
      'POST entries/groceries',
      [],
    ],
  ] as const;
  for (const [what, answered, act, request, reads] of moves) {
    test(`${what} sends only its request; the funds are read again only after a new expense paid from one`, async function (assert) {
      // GIVEN the funds were read for a page now closed
      // WHEN  ${what}, then the funds are shown again
      // THEN  only its request is sent; the funds are read again only after
      //       a new expense paid from one, as its answer doesn't have them
      const log = requestLog();
      worker.use(
        log.handler,
        ...fundsApi(),
        saveGroceriesApi(() => answered),
        decideEntryApi(answered),
      );
      const funds = this.owner.lookup('service:funds');
      await funds.list();
      log.clear();

      await act(entriesService(this.owner));
      const sent = await log.sent();
      log.clear();
      await funds.list();

      assert.deepEqual(sent, [request]);
      assert.deepEqual(await log.sent(), [...reads]);
    });
  }

  test('confirming money put in while the funds show puts the answer on screen, with no read', async function (assert) {
    // GIVEN Shusil's Home shows the grocery fund, where he holds ৳140, and
    //       the home fund; Maruf's ৳2,000 put in today waits for him
    // WHEN  he confirms it
    // THEN  only the confirm is sent; the grocery fund shows that he holds
    //       ৳2,140, and the home fund is still there
    const log = requestLog();
    worker.use(
      log.handler,
      ...fundsApi([
        groceryFund({ holders: [holder(SHUSIL, '140.00')] }),
        homeFund(),
      ]),
      decideEntryApi({
        ...entry({
          kind: 'fund_in',
          occurred_on: todayIn(new Date(), DEFAULT_TIME_ZONE),
          amount: '2000.00',
          pocket_part: '2000.00',
          fund: GROCERY_FUND,
          holder: keeper(SHUSIL),
          status: 'confirmed',
        }),
        ...changedFunds({ holders: [holder(SHUSIL, '2140.00')] }),
      }),
    );
    const funds = this.owner.lookup('service:funds');
    funds.show(await funds.list());
    log.clear();

    await entriesService(this.owner).confirm(entry());

    assert.deepEqual(await log.sent(), [`POST entries/${ENTRY_ID}/confirm`]);
    assert.strictEqual(funds.shown?.[0]?.holders[0]?.cash, '2140.00');
    assert.strictEqual(funds.shown?.[1]?.kind, 'home');
  });

  test('a save dated in another month than the one on Funds sends only its save', async function (assert) {
    // GIVEN Funds shows November
    // WHEN  Maruf puts ৳2,000 in, dated today
    // THEN  only the save is sent; the funds on screen are its answer's
    const log = requestLog();
    worker.use(
      log.handler,
      ...fundsApi(),
      saveFundInApi((fields) => ({
        ...entry({
          id: fields.id,
          kind: 'fund_in',
          fund: GROCERY_FUND,
          occurred_on: todayIn(new Date(), DEFAULT_TIME_ZONE),
        }),
        ...changedFunds({ total: '2000.00' }),
      })),
      movesApi(movesMonth({ month: '2026-11-01' })),
    );
    const entries = entriesService(this.owner);
    const funds = this.owner.lookup('service:funds');
    await entries.openMoves('2026-11-01');
    funds.show(await funds.list());
    log.clear();

    await entries.putMoneyIn({
      id: ENTRY_ID,
      fund_id: GROCERY_FUND_ID,
      holder_id: SHUSIL.id,
      occurred_on: todayIn(new Date(), DEFAULT_TIME_ZONE),
      amount: '2000',
      receipt_id: RECEIPT_ID,
    });

    assert.deepEqual(await log.sent(), ['POST entries/fund-in']);
    assert.strictEqual(funds.shown?.[0]?.total, '2000.00');
  });

  test('after a give, only its save is sent, and Add expense reads what each member can spend now', async function (assert) {
    // GIVEN Expenses shows December, and Add expense read that only Shusil
    //       can spend: ৳2,000 of the grocery fund
    // WHEN  he gives Maruf ৳500 of it, then Add expense opens again
    // THEN  only the give is sent; then what each can spend is read again:
    //       Shusil ৳1,500, and Maruf nothing until he confirms it
    const log = requestLog();
    const now = [spends(SHUSIL, cashOf(GROCERY_FUND, { held: '1500.00' }))];
    worker.use(
      log.handler,
      entriesApi(),
      spendableApi([spends(SHUSIL, cashOf(GROCERY_FUND, { held: '2000.00' }))]),
      saveGiveApi((fields) => {
        worker.use(log.handler, spendableApi(now));
        return {
          ...entry({ id: fields.id, kind: 'give', fund: GROCERY_FUND }),
          funds: [groceryFund()],
        };
      }),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    await entries.spendableBy();
    log.clear();

    await entries.give({
      id: ENTRY_ID,
      fund_id: GROCERY_FUND_ID,
      member_id: MARUF.id,
      occurred_on: '2026-12-12',
      amount: '500',
    });

    assert.deepEqual(await log.sent(), ['POST entries/give']);
    assert.deepEqual(await entries.spendableBy(), whoCanPay(now));
  });

  const fromFund = { shared_from: 'held', pocket_part: '0.00' } as const;
  for (const [what, save, asked] of [
    [
      'groceries from the pocket',
      (entries) => entries.saveGroceries(groceries()),
      [],
    ],
    [
      'groceries from a fund',
      (entries) =>
        entries.saveGroceries(
          groceries({ paid_from: 'held', fund_id: GROCERY_FUND_ID }),
        ),
      ['GET entries/spendable'],
    ],
    [
      'a bill from the home fund',
      (entries) =>
        entries.payBill({
          id: ENTRY_ID,
          bill_id: COOK_BILL_ID,
          occurred_on: '2026-12-12',
          amount: '450',
          paid_from: 'held',
          fund_id: HOME_FUND_ID,
          with_pocket: true,
          receipt_id: RECEIPT_ID,
        }),
      ['GET entries/spendable'],
    ],
    [
      'a confirm of money given',
      (entries) => entries.confirm(giveEntry()),
      ['GET entries/spendable'],
    ],
  ] as Array<
    [string, (entries: EntriesService) => Promise<unknown>, string[]]
  >) {
    test(`who can pay is read again only after a save or a decision that moves a fund's cash (${what})`, async function (assert) {
      // GIVEN who can pay was read less than a minute ago
      // WHEN  groceries, a bill or money given is saved or confirmed, then
      //       who can pay is asked for again
      // THEN  it is read again only when the money was a fund's
      const log = requestLog();
      worker.use(
        log.handler,
        spendableApi([
          spends(SHUSIL, cashOf(GROCERY_FUND, { held: '2000.00' })),
        ]),
        saveGroceriesApi(({ paid_from }) =>
          paid_from === 'pocket'
            ? entry()
            : entry({ ...fromFund, fund: GROCERY_FUND }),
        ),
        payBillApi(() => entry({ ...fromFund, kind: 'bill', fund: HOME_FUND })),
        decideEntryApi({
          ...giveEntry({ status: 'confirmed' }),
          ...changedFunds(),
        }),
      );
      const entries = entriesService(this.owner);
      await entries.spendableBy();
      await save(entries);
      log.clear();

      await entries.spendableBy();

      assert.deepEqual(await log.sent(), asked);
    });
  }

  test('money given with a new bill has our bills read again when next listed', async function (assert) {
    // GIVEN our bills were listed
    // WHEN  the owner gives Maruf ৳800 for "Plumber", saving it to our
    //       bills, and our bills are listed again
    // THEN  they are read again
    const log = requestLog();
    worker.use(
      log.handler,
      ...billCategoriesApi(),
      saveGiveApi((fields) => giveEntry({ id: fields.id })),
    );
    const billCategories = this.owner.lookup('service:bill-categories');
    await billCategories.list();
    await log.sent();
    log.clear();

    await entriesService(this.owner).give({
      id: ENTRY_ID,
      fund_id: HOME_FUND_ID,
      member_id: MARUF.id,
      occurred_on: '2026-12-12',
      amount: '800',
      new_bill: { name: 'Plumber', bill_class: 'other' },
    });
    await billCategories.list();

    assert.deepEqual(await log.sent(), [
      'POST entries/give',
      'GET bill-categories',
    ]);
  });

  const joins = [
    // [what is sent, the entry answered, its request]
    [
      'money given',
      giveEntry(),
      (service: EntriesService) =>
        service.give({
          id: ENTRY_ID,
          fund_id: GROCERY_FUND_ID,
          member_id: MARUF.id,
          occurred_on: '2026-12-12',
          amount: '500',
        }),
      'POST entries/give',
    ],
    [
      'cash handed over',
      handoverEntry(),
      (service: EntriesService) =>
        service.handOver({
          id: ENTRY_ID,
          fund_id: GROCERY_FUND_ID,
          holder_id: HIJAM.id,
          from: 'held',
          occurred_on: '2026-12-12',
          amount: '1000',
        }),
      'POST entries/handover',
    ],
  ] as const;
  for (const [what, answered, send, request] of joins) {
    test(`${what} joins the moves on screen, with no read`, async function (assert) {
      // GIVEN Funds shows December, with a refund of 10 Dec
      // WHEN  ${what} on 12 Dec is saved
      // THEN  only it is sent, and December lists it above the refund
      const log = requestLog();
      const refund = refundEntry({ occurred_on: '2026-12-10' });
      worker.use(
        log.handler,
        movesApi(movesMonth({ entries: [refund] })),
        saveGiveApi(() => ({ ...answered, funds: [] })),
        saveHandoverApi(() => ({ ...answered, funds: [] })),
      );
      const entries = entriesService(this.owner);
      await entries.openMoves();
      log.clear();

      await send(entries);

      assert.deepEqual(await log.sent(), [request]);
      assert.deepEqual(
        entries.moves?.entries.map(({ id }) => id),
        [ENTRY_ID, refund.id],
      );
    });
  }

  /** Maruf's ৳80 of grocery money handed back to Shusil. */
  const handBack = {
    ...entry({
      kind: 'handover',
      member: MARUF,
      occurred_on: todayIn(new Date(), DEFAULT_TIME_ZONE),
      amount: '80.00',
      pocket_part: '0.00',
      shared_from: 'given',
      fund: GROCERY_FUND,
      holder: keeper(SHUSIL),
      note: null,
    }),
    ...changedFunds({ total: '80.00' }),
  };
  const handBacks = [
    // [what is done, the entry answered, its request]
    [
      'sending a hand-back',
      handBack,
      (service: EntriesService) =>
        service.handOver({
          id: ENTRY_ID,
          fund_id: GROCERY_FUND_ID,
          holder_id: SHUSIL.id,
          from: 'given',
          occurred_on: '2026-12-12',
          amount: '80',
        }),
      'POST entries/handover',
    ],
    [
      'confirming a hand-back',
      { ...handBack, status: 'confirmed' },
      (service: EntriesService) => service.confirm(entry()),
      `POST entries/${ENTRY_ID}/confirm`,
    ],
    [
      'rejecting a hand-back',
      { ...handBack, status: 'rejected' },
      (service: EntriesService) =>
        service.reject(ENTRY_ID, { reason: 'not_received', note: null }),
      `POST entries/${ENTRY_ID}/reject`,
    ],
  ] as const;
  for (const [what, answered, act, request] of handBacks) {
    for (const shown of [true, false]) {
      test(`${what} sends only its request; the funds that show take its answer (${shown ? 'shown' : 'closed'})`, async function (assert) {
        // GIVEN the funds were read for a page that ${shown ? 'shows' : 'is now closed'}
        // WHEN  ${what}, then the funds are shown again
        // THEN  only its request is sent; the funds${shown ? ' on screen, and those' : ''} shown again are the answer
        const log = requestLog();
        worker.use(
          log.handler,
          ...fundsApi(),
          saveHandoverApi(() => answered),
          decideEntryApi(answered),
        );
        const funds = this.owner.lookup('service:funds');
        const read = await funds.list();
        if (shown) funds.show(read);
        log.clear();

        await act(entriesService(this.owner));
        const onScreen = funds.shown?.[0]?.total;
        const [grocery] = await funds.list();

        assert.deepEqual(await log.sent(), [request]);
        assert.strictEqual(onScreen, shown ? '80.00' : undefined);
        assert.strictEqual(grocery?.total, '80.00');
      });
    }
  }

  test('an entry is always read from the API, and a decision on it shows the answer with no second read', async function (assert) {
    // GIVEN Maruf's ৳450 of groceries wait
    // WHEN  the owner opens them twice, then confirms them
    // THEN  two reads and the confirm are sent; the opened entry is
    //       confirmed, its history starting with Confirmed
    const log = requestLog();
    const waiting = entry({ can_confirm: true, history: [historyRow()] });
    worker.use(
      log.handler,
      entryApi(waiting),
      decideEntryApi(
        entry({
          status: 'confirmed',
          history: [historyRow({ action: 'confirmed' }), historyRow()],
        }),
      ),
    );
    const entries = entriesService(this.owner);

    await entries.open(ENTRY_ID);
    await entries.open(ENTRY_ID);
    await entries.confirm(entry());

    assert.deepEqual(await log.sent(), [
      `GET entries/${ENTRY_ID}`,
      `GET entries/${ENTRY_ID}`,
      `POST entries/${ENTRY_ID}/confirm`,
    ]);
    assert.strictEqual(entries.opened?.status, 'confirmed');
    assert.deepEqual(
      entries.opened?.history?.map((row) => row.action),
      ['confirmed', 'created'],
    );
  });

  test('an edit puts the entry in its new place in the month on screen and on its page, with no second read', async function (assert) {
    // GIVEN December lists Maruf's ৳450 of 12 Dec, then Hijam's of 10 Dec;
    //       Maruf's is open
    // WHEN  he makes it ৳400 bought on 9 Dec, and December is shown again
    // THEN  only the edit is sent; December lists Hijam's first, then his
    //       at ৳400; the page shows ৳400
    const log = requestLog();
    const edited = entry({
      occurred_on: '2026-12-09',
      amount: '400.00',
      pocket_part: '400.00',
    });
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [entry(), hijams] })),
      entryApi(entry({ can_edit: true })),
      editEntryApi(edited),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    await entries.open(ENTRY_ID);
    log.clear();

    await entries.edit(
      ENTRY_ID,
      groceryEdit({ occurred_on: '2026-12-09', amount: '400' }),
    );
    await entries.readMonth();

    assert.deepEqual(await log.sent(), [`PUT entries/${ENTRY_ID}`]);
    assert.deepEqual(
      entries.month?.entries.map(({ id, amount }) => [id, amount]),
      [
        [HIJAMS_ID, '620.00'],
        [ENTRY_ID, '400.00'],
      ],
    );
    assert.strictEqual(entries.opened?.amount, '400.00');
  });

  test('an edit moved to another month leaves the month on screen, and that month is read again when next opened', async function (assert) {
    // GIVEN November (none) was read, then December lists Maruf's ৳450 of
    //       12 Dec and Hijam's
    // WHEN  Maruf dates his 20 Nov, and November is opened again
    // THEN  December lists only Hijam's at once; opening November reads
    //       it again
    const log = requestLog();
    const moved = entry({ occurred_on: '2026-11-20' });
    worker.use(
      log.handler,
      http.get('*/api/v1/entries', ({ request }) => {
        const month = new URL(request.url).searchParams.get('month');
        const data =
          month === '2026-11-01'
            ? entriesMonth({ month: '2026-11-01' })
            : entriesMonth({
                entries: [entry(), hijams],
              });
        return HttpResponse.json({ success: true, message: 'Entries', data });
      }),
      editEntryApi(moved),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth('2026-11-01');
    await entries.readMonth();
    log.clear();

    await entries.edit(ENTRY_ID, groceryEdit({ occurred_on: '2026-11-20' }));
    assert.deepEqual(
      entries.month?.entries.map(({ id }) => id),
      [HIJAMS_ID],
    );
    await entries.readMonth('2026-11-01');

    assert.deepEqual(await log.sent(), [
      `PUT entries/${ENTRY_ID}`,
      'GET entries?month=2026-11-01',
      'GET entries/summary?month=2026-11-01',
    ]);
  });

  test("an edit sends only its request; the funds shown again are its answer's", async function (assert) {
    // GIVEN the funds were read for a page now closed; Maruf's groceries
    //       are open
    // WHEN  he edits them from the fund to his pocket, from his pocket to
    //       the fund, or within his pocket; then the funds are shown again
    // THEN  only the edit is sent; the grocery fund, ৳450 before, is as the
    //       answer says in the first two cases, and as it was in the last
    const fund: Partial<Entry> = {
      pocket_part: '0.00',
      shared_part: '450.00',
      shared_from: 'held',
      fund: GROCERY_FUND,
    };
    const cases = [
      {
        what: 'fund to pocket',
        before: entry(fund),
        after: { ...entry(), ...changedFunds({ total: '900.00' }) },
        total: '900.00',
      },
      {
        what: 'pocket to fund',
        before: entry(),
        after: { ...entry(fund), ...changedFunds({ total: '0.00' }) },
        total: '0.00',
      },
      {
        what: 'pocket to pocket',
        before: entry(),
        after: entry(),
        total: '450.00',
      },
    ];
    const entries = entriesService(this.owner);
    const funds = this.owner.lookup('service:funds');

    for (const { what, before, after, total } of cases) {
      const log = requestLog();
      worker.use(
        log.handler,
        ...fundsApi([groceryFund({ total: '450.00' }), homeFund()]),
        editEntryApi(after),
      );
      this.owner.lookup('service:store').clearCache();
      await funds.list();
      entries.opened = before;
      log.clear();

      await entries.edit(ENTRY_ID, groceryEdit());
      const [grocery] = await funds.list();

      assert.deepEqual(await log.sent(), [`PUT entries/${ENTRY_ID}`], what);
      assert.strictEqual(grocery?.total, total, what);
    }
  });

  test('deleting a confirmed entry takes it out of the month on screen with the total the answer gives; Meals and the months are read again when next shown, not the funds', async function (assert) {
    // GIVEN December lists Maruf's ৳450 from the grocery fund, confirmed,
    //       and Hijam's ৳620: ৳1,070 in all; Meals and the funds were read
    // WHEN  the owner deletes Maruf's, the answer carrying ৳620 as the new
    //       total; then Meals, December and the funds are shown again
    // THEN  only the delete is sent; December lists Hijam's alone at ৳620;
    //       showing Meals and December reads each again, the funds not
    const log = requestLog();
    const fromTheFund: Partial<Entry> = {
      pocket_part: '0.00',
      shared_part: '450.00',
      shared_from: 'held',
      fund: GROCERY_FUND,
      status: 'confirmed',
    };
    worker.use(
      log.handler,
      ...fundsApi(),
      mealMonthApi(mealMonth()),
      entriesApi(
        entriesMonth({
          entries: [entry(fromTheFund), hijams],
        }),
      ),
      summaryApi({ spent: spent('1070.00') }),
      deleteEntryApi({
        ...entry({
          ...fromTheFund,
          status: 'deleted',
          delete_reason: 'entered_twice',
        }),
        spent: spent('620.00'),
        ...changedFunds(),
      }),
    );
    const entries = entriesService(this.owner);
    const meals = this.owner.lookup('service:meals');
    const funds = this.owner.lookup('service:funds');
    await entries.readMonth();
    await meals.readMonth();
    await funds.list();
    log.clear();

    await entries.delete(ENTRY_ID, { reason: 'entered_twice', note: null });

    assert.deepEqual(await log.sent(), [`POST entries/${ENTRY_ID}/delete`]);
    assert.deepEqual(
      entries.month?.entries.map(({ id }) => id),
      [HIJAMS_ID],
    );
    assert.strictEqual(entries.summary?.spent.groceries, '620.00');
    log.clear();
    await meals.readMonth();
    await entries.readMonth();
    await funds.list();
    assert.deepEqual(await log.sent(), [
      'GET meals',
      'GET entries',
      'GET entries/summary',
    ]);
  });

  test('deleting a waiting entry takes it off Needs you and shows it deleted on its page', async function (assert) {
    // GIVEN Maruf's ৳450 wait for the owner, on Needs you and on its page
    // WHEN  the owner deletes them as entered twice
    // THEN  Needs you is empty, and the page shows them deleted with the
    //       answer's history
    worker.use(
      deleteEntryApi(
        entry({
          status: 'deleted',
          delete_reason: 'entered_twice',
          history: [
            historyRow({ action: 'deleted', reason: 'entered_twice' }),
            historyRow(),
          ],
        }),
      ),
    );
    const entries = entriesService(this.owner);
    const waiting = entry({ can_confirm: true, can_delete: true });
    entries.waiting = [waiting];
    entries.opened = waiting;

    await entries.delete(ENTRY_ID, { reason: 'entered_twice', note: null });

    assert.deepEqual(entries.waiting, []);
    assert.strictEqual(entries.opened?.status, 'deleted');
    assert.deepEqual(
      entries.opened?.history?.map(({ action }) => action),
      ['deleted', 'created'],
    );
  });

  test('my updates are always read from the API', async function (assert) {
    // GIVEN Hijam rejected my groceries, and Home read my updates
    // WHEN  Home opens again
    // THEN  they are read again, from the API: anyone may decide on my
    //       entries at any time
    const log = requestLog();
    const rejected = entry({ status: 'rejected', decided_by: 'Hijam Shusil' });
    worker.use(log.handler, entryUpdatesApi([rejected]));
    const entries = entriesService(this.owner);

    await entries.readUpdates();
    await entries.readUpdates();

    assert.deepEqual(await log.sent(), [
      'GET entries/updates',
      'GET entries/updates',
    ]);
    assert.deepEqual(
      entries.updates.map((each) => each.id),
      [ENTRY_ID],
    );
  });

  /** Maruf's confirmed ৳340 of 12 Dec, on screen in December. */
  const eggs = entry({
    amount: '340.00',
    pocket_part: '340.00',
    note: 'Eggs, bread',
    status: 'confirmed',
    can_correct: true,
  });
  const correction: CorrectionFields = {
    ...groceryEdit({ amount: '430', items: 'Eggs, bread' }),
    kind: 'grocery',
    id: CORRECTION_ID,
    reason: 'Receipt says 430',
  };

  test("a member's correction waits: its entry is read again and says so in the month on screen", async function (assert) {
    // GIVEN December's groceries, Maruf's confirmed ৳340, on screen
    // WHEN  he sends a correction to ৳430
    // THEN  the correction is sent and the entry read again; the month
    //       lists it once, with its correction pending, its total as it was
    const log = requestLog();
    const pending = { id: CORRECTION_ID, amount: '430.00' };
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [eggs] })),
      summaryApi({ spent: spent('340.00') }),
      correctEntryApi(() => correctionEntry()),
      entryApi({ ...eggs, pending_correction: pending }),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    log.clear();

    await entries.correct(ENTRY_ID, correction);

    assert.deepEqual(await log.sent(), [
      `POST entries/${ENTRY_ID}/corrections`,
      `GET entries/${ENTRY_ID}`,
    ]);
    assert.deepEqual(entries.opened?.pending_correction, pending);
    assert.deepEqual(
      entries.month?.entries.map((each) => each.pending_correction),
      [pending],
    );
    assert.strictEqual(entries.summary?.spent.groceries, '340.00');
  });

  test("the owner's correction takes its entry's place in the month on screen, with no read", async function (assert) {
    // GIVEN December's groceries, Maruf's confirmed ৳340, on screen
    // WHEN  the owner corrects it to ৳430, which counts at once
    // THEN  only the correction is sent; the month lists the new version
    //       alone, with the answer's total
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [eggs] })),
      summaryApi({ spent: spent('340.00') }),
      correctEntryApi(() => ({
        ...correctionEntry({ status: 'confirmed' }),
        spent: spent('430.00'),
      })),
    );
    const entries = entriesService(this.owner);
    await entries.readMonth();
    log.clear();

    await entries.correct(ENTRY_ID, correction);

    assert.deepEqual(await log.sent(), [
      `POST entries/${ENTRY_ID}/corrections`,
    ]);
    assert.deepEqual(
      entries.month?.entries.map((each) => each.id),
      [CORRECTION_ID],
    );
    assert.strictEqual(entries.summary?.spent.groceries, '430.00');
  });

  for (const decision of ['confirm', 'reject', 'withdraw'] as const) {
    test(`a decision on a correction has the month on screen read again (${decision})`, async function (assert) {
      // GIVEN December's groceries, Maruf's ৳340 with his correction to
      //       ৳430 waiting, on screen
      // WHEN  the correction is confirmed, rejected or withdrawn
      // THEN  the month is read again: the new version counts, or the old
      //       one has no correction pending
      const decided = correctionEntry({
        status:
          decision === 'confirm'
            ? 'confirmed'
            : decision === 'reject'
              ? 'rejected'
              : 'withdrawn',
      });
      const after = decision === 'confirm' ? decided : eggs;
      let listed = entry({
        ...eggs,
        pending_correction: { id: CORRECTION_ID, amount: '430.00' },
      });
      worker.use(
        http.get('*/api/v1/entries', () =>
          HttpResponse.json({
            success: true,
            message: 'Entries',
            data: entriesMonth({ entries: [listed] }),
          }),
        ),
        http.get('*/api/v1/entries/summary', () =>
          HttpResponse.json({
            success: true,
            message: 'Entries',
            data: monthSummary({ spent: spent(listed.amount) }),
          }),
        ),
        decideEntryApi(decided),
      );
      const entries = entriesService(this.owner);
      await entries.readMonth();
      listed = after;

      if (decision === 'confirm') await entries.confirm(correctionEntry());
      if (decision === 'reject') {
        await entries.reject(CORRECTION_ID, { reason: 'amount_mismatch' });
      }
      if (decision === 'withdraw') await entries.withdraw(CORRECTION_ID);

      assert.deepEqual(
        entries.month?.entries.map((each) => [
          each.id,
          each.pending_correction,
        ]),
        [[after.id, null]],
      );
      assert.strictEqual(entries.summary?.spent.groceries, after.amount);
    });
  }

  for (const how of ['recorded', 'confirmed'] as const) {
    test(`once a return is ${how}, the month on screen is read again and says what it spent now`, async function (assert) {
      // GIVEN Expenses shows December: Maruf's ৳450 of groceries, confirmed
      // WHEN  the owner records a return of ৳100 of it, or confirms Maruf's
      // THEN  the month and its cards are read again, once: the entry has
      //       ৳100 back, and ৳350 was spent
      const log = requestLog();
      const bought = entry({ status: 'confirmed' });
      const returned = returnEntry({ status: 'confirmed', amount: '100.00' });
      worker.use(
        entriesApi(entriesMonth({ entries: [bought] })),
        summaryApi({ spent: spent('450.00') }),
      );
      const entries = entriesService(this.owner);
      await entries.openMonth();
      worker.use(
        log.handler,
        entriesApi(
          entriesMonth({
            entries: [{ ...bought, money_back: '100.00' }],
          }),
        ),
        summaryApi({ spent: spent('350.00') }),
        saveReturnApi(() => returned),
        decideEntryApi(returned),
      );

      if (how === 'recorded') {
        await entries.recordReturn(ENTRY_ID, {
          id: RETURN_ID,
          occurred_on: '2026-12-14',
          returned: '100',
          taken: '0',
          reason: 'not_needed',
          receipt_id: RECEIPT_ID,
        });
      }
      if (how === 'confirmed') await entries.confirm(returned);

      const reads = (await log.sent()).filter((each) => each.startsWith('GET'));
      assert.deepEqual(reads.sort(), ['GET entries', 'GET entries/summary']);
      assert.strictEqual(entries.month?.entries[0]?.money_back, '100.00');
      assert.strictEqual(entries.summary?.spent.total, '350.00');
    });
  }

  /** ৳1,000 toward the cook's bill of December. */
  const cookPayment = {
    id: ENTRY_ID,
    bill_id: COOK_BILL_ID,
    occurred_on: '2026-12-12',
    amount: '1000',
    paid_from: 'pocket' as const,
    with_pocket: false,
    receipt_id: RECEIPT_ID,
  };

  for (const [what, act, sent] of [
    ['saved', (entries) => entries.payBill(cookPayment), 'POST entries/bills'],
    [
      'confirmed',
      (entries) => entries.confirm(entry()),
      `POST entries/${ENTRY_ID}/confirm`,
    ],
    [
      'rejected',
      (entries) => entries.reject(ENTRY_ID, { reason: 'amount_mismatch' }),
      `POST entries/${ENTRY_ID}/reject`,
    ],
    [
      'withdrawn',
      (entries) => entries.withdraw(ENTRY_ID),
      `POST entries/${ENTRY_ID}/withdraw`,
    ],
  ] as Array<[string, (entries: EntriesService) => Promise<unknown>, string]>) {
    for (const opened of [true, false]) {
      test(`once a bill paid is ${what}, what is still to pay is the answer's, with no other request (To pay ${opened ? 'opened before' : 'never opened'})`, async function (assert) {
        // GIVEN Expenses shows December, with ৳2,500 still to pay, one bill;
        //       To pay was opened before, or never
        // WHEN  ৳1,000 toward the cook's bill is saved, confirmed, rejected
        //       or withdrawn, the answer saying ৳1,500 is still to pay
        // THEN  only that is sent, and December says ৳1,500
        const log = requestLog();
        const paid = {
          ...entry({ kind: 'bill', bill: COOK_BILL_REF }),
          spent: spent('0.00', '1000.00'),
          to_pay: { total: '1500.00', count: 1 },
        };
        worker.use(
          log.handler,
          entriesApi(),
          summaryApi({ to_pay: { total: '2500.00', count: 1 } }),
          billsToPayApi(billsToPay({ lines: [toPayLine()], total: '2500.00' })),
          payBillApi(() => paid),
          decideEntryApi(paid),
        );
        const entries = entriesService(this.owner);
        await entries.openMonth();
        if (opened) await this.owner.lookup('service:bills').readToPay();
        log.clear();

        await act(entries);

        assert.deepEqual(await log.sent(), [sent]);
        assert.deepEqual(entries.summary?.to_pay, {
          total: '1500.00',
          count: 1,
        });
      });
    }
  }

  test('a bill paid dated in another month has the cards on screen read again, once', async function (assert) {
    // GIVEN Expenses shows December, with ৳2,500 still to pay
    // WHEN  that bill is paid, dated 30 Nov, the answer saying what November
    //       spent and still has to pay
    // THEN  December's cards are read again, once: ৳0 is still to pay
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(),
      summaryApi({ to_pay: { total: '2500.00', count: 1 } }),
      payBillApi(() => {
        worker.use(log.handler, summaryApi());
        return {
          ...entry({
            kind: 'bill',
            bill: COOK_BILL_REF,
            occurred_on: '2026-11-30',
          }),
          spent: spent('0.00', '2500.00'),
          to_pay: { total: '700.00', count: 1 },
        };
      }),
    );
    const entries = entriesService(this.owner);
    await entries.openMonth();
    log.clear();

    await entries.payBill({ ...cookPayment, occurred_on: '2026-11-30' });

    assert.deepEqual(await log.sent(), [
      'POST entries/bills',
      'GET entries/summary',
    ]);
    assert.deepEqual(entries.summary?.to_pay, { total: '0.00', count: 0 });
  });

  test('once a bill is added, a month read before is read again when next opened', async function (assert) {
    // GIVEN November was read on Expenses, then December
    // WHEN  the cook's bill is added, and November is opened again
    // THEN  November is read again, as it says what is still to pay
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(),
      billsToPayApi(),
      addBillApi(() => bill()),
    );
    const entries = entriesService(this.owner);
    await entries.openMonth('2026-11-01');
    await entries.openMonth();
    await this.owner.lookup('service:bills').add({
      id: COOK_BILL_ID,
      bill_category_id: COOK.id,
      month: '2026-12-01',
      amount: '2500',
    });
    log.clear();

    await entries.openMonth('2026-11-01');

    assert.deepEqual(await log.sent(), [
      'GET entries?month=2026-11-01',
      'GET entries/summary?month=2026-11-01',
    ]);
  });

  test('a refund sends only its save; it joins the moves on screen and the funds take the answer', async function (assert) {
    // GIVEN December's moves and the funds are on screen
    // WHEN  Rabbi refunds Hijam ৳2,000 of the ৳5,000 he holds
    // THEN  only the refund is sent; the month lists it, and the home fund
    //       on screen has ৳3,000 for him to spend
    const log = requestLog();
    const held = holder({ id: ME_ID, name: 'Rabbi Hasan' }, '5000.00', 'owner');
    worker.use(
      log.handler,
      movesApi(),
      ...fundsApi([groceryFund(), homeFund({ holders: [held] })]),
      saveRefundApi((fields) => ({
        ...refundEntry({ id: fields.id }),
        funds: [
          homeFund({
            holders: [{ ...held, locked: '2000.00', can_spend: '3000.00' }],
          }),
        ],
      })),
    );
    const entries = entriesService(this.owner);
    const funds = this.owner.lookup('service:funds');
    await entries.readMoves('2026-12-01');
    funds.show(await funds.list());
    log.clear();

    await entries.refund({
      id: ENTRY_ID,
      fund_id: HOME_FUND_ID,
      member_id: HIJAM.id,
      occurred_on: '2026-12-12',
      amount: '2000',
      method: 'bkash',
      receipt_id: RECEIPT_ID,
    });

    assert.deepEqual(await log.sent(), ['POST entries/refund']);
    assert.deepEqual(
      entries.moves?.entries.map((each) => each.id),
      [ENTRY_ID],
    );
    assert.strictEqual(funds.shown?.[1]?.holders[0]?.can_spend, '3000.00');
  });

  /** The rows as the API answers each filter: `slow`'s last. */
  const answersByMember = (slow: string) => [
    summaryApi({ spent: spent('1070.00') }),
    http.get('*/api/v1/entries', async ({ request }) => {
      const member = new URL(request.url).searchParams.get('member_id');
      if (member === slow) await delay(80);
      const hijam = member === HIJAM.id;
      return HttpResponse.json({
        success: true,
        message: 'Entries',
        data: member
          ? entriesMonth({
              entries: [hijam ? hijams : entry()],
              spent: spent(hijam ? '620.00' : '450.00'),
            })
          : entriesMonth({ entries: [entry(), hijams] }),
      });
    }),
  ];

  test("two filters chosen quickly show the last one's rows and cards, whatever comes last", async function (assert) {
    // GIVEN Expenses shows December
    // WHEN  Hijam then Maruf is chosen in Who paid, and Hijam's answer comes
    //       after Maruf's
    // THEN  Maruf's rows and what he spent are on screen
    worker.use(...answersByMember(HIJAM.id));
    const entries = entriesService(this.owner);
    await entries.openMonth();

    await Promise.all([
      entries.filterBy('member', HIJAM.id),
      entries.filterBy('member', MARUF.id),
    ]);

    assert.deepEqual(
      entries.month?.entries.map(({ id }) => id),
      [ENTRY_ID],
    );
    assert.strictEqual(entries.spent?.total, '450.00');
  });

  test('rows of the next page that come once another filter is on are left out', async function (assert) {
    // GIVEN Expenses shows Hijam's row of December, with more to come
    // WHEN  Show more is pressed, then Maruf is chosen in Who paid, and the
    //       next page comes after Maruf's row
    // THEN  only Maruf's row is on screen
    worker.use(
      summaryApi(),
      http.get('*/api/v1/entries', async ({ request }) => {
        const asked = new URL(request.url).searchParams;
        if (asked.has('cursor')) await delay(50);
        const his = asked.get('member_id') === MARUF.id;
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: entriesMonth({
            entries: [his ? entry() : hijams],
            next_cursor: his ? null : 'more',
          }),
        });
      }),
    );
    const entries = entriesService(this.owner);
    await entries.openMonth();

    await Promise.all([
      entries.showMore(),
      entries.filterBy('member', MARUF.id),
    ]);

    assert.deepEqual(
      entries.month?.entries.map(({ id }) => id),
      [ENTRY_ID],
    );
  });

  for (const [what, saved, listed] of [
    ['one the filters keep joins at its place', { member: HIJAM }, true],
    ["one they don't keep doesn't join", { member: MARUF }, false],
    [
      "one older than the last row, with more to come, doesn't join",
      { member: HIJAM, occurred_on: '2026-12-05' },
      false,
    ],
  ] as Array<[string, Partial<Entry>, boolean]>) {
    test(`a saved expense, with no read of the list: ${what}`, async function (assert) {
      // GIVEN Expenses shows Hijam's expenses of December: his ৳620 of 10
      //       Dec, with more to come
      // WHEN  groceries are saved: his of 12 Dec, Maruf's, or his of 5 Dec
      // THEN  the list isn't read again; only his of 12 Dec join, first
      const log = requestLog();
      worker.use(
        log.handler,
        entriesApi(entriesMonth({ entries: [hijams], next_cursor: 'more' })),
        saveGroceriesApi(() => entry({ ...saved, id: ENTRY_ID })),
      );
      const entries = entriesService(this.owner);
      await entries.openMonth();
      await entries.filterBy('member', HIJAM.id);
      log.clear();

      await entries.saveGroceries(groceries());

      assert.false(
        (await log.sent()).some((each) => each.startsWith('GET entries?')),
      );
      assert.deepEqual(
        entries.month?.entries.map(({ id }) => id),
        listed ? [ENTRY_ID, HIJAMS_ID] : [HIJAMS_ID],
      );
    });
  }

  test("after a save with no filter on, the cards are the answer's, with nothing read", async function (assert) {
    // GIVEN Expenses shows December for everyone, ৳620 spent
    // WHEN  the owner saves ৳450 of groceries, the answer saying December
    //       spent ৳1,070
    // THEN  the save is the only request, and the cards say ৳1,070
    const log = requestLog();
    worker.use(
      log.handler,
      entriesApi(entriesMonth({ entries: [hijams] })),
      summaryApi({ spent: spent('620.00') }),
      saveGroceriesApi(() => ({
        ...entry({ status: 'confirmed', member: HIJAM }),
        spent: spent('1070.00'),
      })),
    );
    const entries = entriesService(this.owner);
    await entries.openMonth();
    log.clear();

    await entries.saveGroceries(groceries());

    assert.deepEqual(await log.sent(), ['POST entries/groceries']);
    assert.strictEqual(entries.spent?.total, '1070.00');
  });

  test('after a save with a filter on, what it comes to is read again once, and the rows stay', async function (assert) {
    // GIVEN Expenses shows December for Hijam, ৳1,120 in all: his ৳620, and
    //       after Show more his ৳500 of the second page
    // WHEN  the owner saves ৳450 of groceries Hijam bought
    // THEN  only his first page is read again, once, for its ৳1,570; the
    //       rows are the saved one and the two that were on screen
    const log = requestLog();
    const second = entry({
      id: 'second',
      member: HIJAM,
      amount: '500.00',
      occurred_on: '2026-12-02',
    });
    let total = '1120.00';
    worker.use(
      log.handler,
      summaryApi(),
      http.get('*/api/v1/entries', ({ request }) => {
        const more = new URL(request.url).searchParams.has('cursor');
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: entriesMonth({
            entries: [more ? second : hijams],
            next_cursor: more ? null : 'more',
            spent: more ? null : spent(total),
          }),
        });
      }),
      saveGroceriesApi(() => {
        total = '1570.00';
        return {
          ...entry({ status: 'confirmed', member: HIJAM }),
          spent: spent('2000.00'),
        };
      }),
    );
    const entries = entriesService(this.owner);
    await entries.openMonth();
    await entries.filterBy('member', HIJAM.id);
    await entries.showMore();
    assert.strictEqual(entries.spent?.total, '1120.00');
    log.clear();

    await entries.saveGroceries(groceries());

    assert.deepEqual(await log.sent(), [
      'POST entries/groceries',
      `GET entries?member_id=${HIJAM.id}`,
    ]);
    assert.strictEqual(entries.spent?.total, '1570.00');
    assert.deepEqual(
      entries.month?.entries.map(({ id }) => id),
      [ENTRY_ID, hijams.id, 'second'],
    );
  });

  type Lookup = (name: string) => unknown;
  const contactsOf = (lookup: Lookup) =>
    lookup('service:contacts') as ContactsService;
  const ourBills = (lookup: Lookup) =>
    lookup('service:bill-categories') as BillCategoriesService;
  const cook = billCategory();
  const changes: Array<[string, (lookup: Lookup) => Promise<unknown>]> = [
    // [what was done, how]
    [
      'a contact is added',
      (lookup) =>
        contactsOf(lookup).add({
          kind: 'other',
          name: 'Karim Store',
          started_on: '2026-12-01',
          methods: [],
        }),
    ],
    [
      'a contact is renamed',
      (lookup) =>
        contactsOf(lookup).update(rahima.id, { name: 'Rahima Khatun' }),
    ],
    [
      'a contact left',
      (lookup) => contactsOf(lookup).end(rahima.id, '2026-12-12'),
    ],
    [
      'a contact is brought back',
      (lookup) => contactsOf(lookup).reactivate(salma.id),
    ],
    [
      'the landlord is saved',
      (lookup) =>
        (lookup('service:home-details') as HomeDetailsService).saveLandlord({
          name: 'Nurul Haque',
          methods: [],
        }),
    ],
    [
      'a bill is added to our bills',
      (lookup) => ourBills(lookup).add({ name: 'Gas', bill_class: 'prepaid' }),
    ],
    [
      'one of our bills is renamed',
      (lookup) =>
        ourBills(lookup).update(cook.id, { name: 'Cook and cleaner' }),
    ],
    [
      'one of our bills is removed',
      (lookup) => ourBills(lookup).remove(cook.id),
    ],
    [
      'someone new is saved with an expense',
      (lookup) =>
        (lookup('service:entries') as EntriesService).saveGroceries(
          groceries({ new_paid_to: { name: 'Karim Store' } }),
        ),
    ],
    [
      'a new bill is saved with an expense',
      (lookup) =>
        (lookup('service:entries') as EntriesService).payBill({
          id: ENTRY_ID,
          new_bill: { name: 'Water filter', bill_class: 'postpaid' },
          occurred_on: '2026-12-12',
          amount: '1200',
          paid_from: 'pocket',
          with_pocket: false,
          receipt_id: RECEIPT_ID,
        }),
    ],
  ];
  for (const [what, change] of changes) {
    test(`the form's choices are read again once ${what}`, async function (assert) {
      // GIVEN the choices were read less than a minute ago
      // WHEN  ${what}, then the choices are asked for again
      // THEN  they are read again
      const log = requestLog();
      worker.use(
        log.handler,
        choicesApi([cook], [rahima]),
        ...contactsApi([rahima, salma]),
        ...billCategoriesApi([cook]),
        ...homeSavesApi(homeDetails()),
        saveGroceriesApi(() => entry()),
        payBillApi(({ id }) => entry({ id, kind: 'bill' })),
      );
      const entries = entriesService(this.owner);
      await entries.choices();
      await change((name) => this.owner.lookup(name as 'service:bills'));
      log.clear();

      await entries.choices();

      assert.deepEqual(await log.sent(), ['GET entries/choices']);
    });
  }

  /** The home fund's rent, and the grocery fund's ৳500 given to Maruf. */
  const rent = fundInEntry({ id: 'rent', fund: HOME_FUND, paid_for: 'rent' });
  const given = giveEntry({ id: 'given' });

  test("two of Funds' filters chosen quickly show the last one's rows, whatever comes last", async function (assert) {
    // GIVEN Funds shows December's moves; the server is slow to answer for
    //       the home fund
    // WHEN  the home fund is chosen, then at once the grocery fund
    // THEN  it lists the grocery fund's, also once the home fund's came
    worker.use(
      http.get('*/api/v1/entries/moves', async ({ request }) => {
        const fund = new URL(request.url).searchParams.get('fund');
        if (fund === HOME_FUND_ID) await delay(80);
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: movesMonth({ entries: [fund === HOME_FUND_ID ? rent : given] }),
        });
      }),
    );
    const entries = entriesService(this.owner);
    await entries.openMoves();

    await Promise.all([
      entries.filterMoves('fund', HOME_FUND_ID),
      entries.filterMoves('fund', GROCERY_FUND_ID),
    ]);

    assert.strictEqual(entries.movesAsked.fund, GROCERY_FUND_ID);
    assert.deepEqual(
      entries.moves?.entries.map(({ id }) => id),
      ['given'],
    );
  });

  test('another month chosen on Funds, then at once the first again, shows the first', async function (assert) {
    // GIVEN Funds shows December; the server is slow to answer for November
    // WHEN  November is opened, then at once December
    // THEN  Funds shows December, also once November's moves came
    worker.use(
      http.get('*/api/v1/entries/moves', async ({ request }) => {
        const month = new URL(request.url).searchParams.get('month')!;
        if (month === '2026-11-01') await delay(80);
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: movesMonth({ month }),
        });
      }),
    );
    const entries = entriesService(this.owner);
    await entries.openMoves('2026-12-01');

    await Promise.all([
      entries.openMoves('2026-11-01'),
      entries.openMoves('2026-12-01'),
    ]);

    assert.strictEqual(entries.moves?.month, '2026-12-01');
  });

  test("Funds' next rows that come once another filter is on are left out", async function (assert) {
    // GIVEN Funds shows December's rent, with more to come, which the server
    //       is slow to send
    // WHEN  the next rows are asked for, then at once the grocery fund
    // THEN  it lists only the grocery fund's, also once the others came
    worker.use(
      http.get('*/api/v1/entries/moves', async ({ request }) => {
        const asked = new URL(request.url).searchParams;
        if (asked.get('cursor')) await delay(80);
        const grocery = asked.get('fund') === GROCERY_FUND_ID;
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: movesMonth({
            entries: [grocery ? given : rent],
            next_cursor: grocery ? null : 'more',
          }),
        });
      }),
    );
    const entries = entriesService(this.owner);
    await entries.openMoves();

    await Promise.all([
      entries.showMoreMoves(),
      entries.filterMoves('fund', GROCERY_FUND_ID),
    ]);

    assert.deepEqual(
      entries.moves?.entries.map(({ id }) => id),
      ['given'],
    );
  });

  /** ৳500 given, as Move money sends it. */
  const giving = {
    id: ENTRY_ID,
    fund_id: GROCERY_FUND_ID,
    member_id: MARUF.id,
    occurred_on: '2026-12-12',
    amount: '500',
  };

  for (const [what, saved, joined] of [
    ['one the filters keep joins at its place', {}, true],
    ["another fund's doesn't join", { fund: HOME_FUND }, false],
    ["another person's doesn't join", { member: SHUSIL }, false],
    [
      "one older than the last row, with more to come, doesn't join",
      { occurred_on: '2026-12-05' },
      false,
    ],
  ] as Array<[string, Partial<Entry>, boolean]>) {
    test(`money saved, with no read of the moves: ${what}`, async function (assert) {
      // GIVEN Funds shows what Maruf paid or got of the grocery fund in
      //       December: ৳500 of 10 Dec, with more to come
      // WHEN  money given is saved: his of 12 Dec from the grocery fund or
      //       from the home fund, Shusil's, or his of 5 Dec
      // THEN  the moves aren't read again; only the first joins, on top
      const log = requestLog();
      worker.use(
        log.handler,
        movesApi(
          movesMonth({
            entries: [{ ...given, occurred_on: '2026-12-10' }],
            next_cursor: 'more',
          }),
        ),
        saveGiveApi(() => giveEntry({ ...saved, id: ENTRY_ID })),
      );
      const entries = entriesService(this.owner);
      await entries.openMoves();
      await entries.filterMoves('fund', GROCERY_FUND_ID);
      await entries.filterMoves('person', MARUF.id);
      log.clear();

      await entries.give(giving);

      assert.deepEqual(await log.sent(), ['POST entries/give']);
      assert.deepEqual(
        entries.moves?.entries.map(({ id }) => id),
        joined ? [ENTRY_ID, 'given'] : ['given'],
      );
    });
  }

  for (const [what, change] of [
    [
      'a fund chosen',
      (entries: EntriesService) => entries.filterMoves('fund', GROCERY_FUND_ID),
    ],
    [
      'a second page loaded',
      (entries: EntriesService) => entries.showMoreMoves(),
    ],
  ] as Array<[string, (entries: EntriesService) => Promise<void>]>) {
    test(`after money is saved with ${what}, Funds reads its moves when next opened`, async function (assert) {
      // GIVEN Funds shows December's moves, with ${what}
      // WHEN  money given is saved, Funds closes and opens again
      // THEN  its moves are read again: those kept from before lack it
      const log = requestLog();
      worker.use(
        log.handler,
        http.get('*/api/v1/entries/moves', ({ request }) => {
          const more = new URL(request.url).searchParams.has('cursor');
          return HttpResponse.json({
            success: true,
            message: 'Entries',
            data: movesMonth({
              entries: [more ? rent : given],
              next_cursor: more ? null : 'more',
            }),
          });
        }),
        saveGiveApi(() => giveEntry({ id: ENTRY_ID })),
      );
      const entries = entriesService(this.owner);
      await entries.openMoves();
      await change(entries);
      await entries.give(giving);
      entries.closeFunds();
      log.clear();

      await entries.openMoves();

      assert.deepEqual(await log.sent(), ['GET entries/moves']);
    });
  }

  /** Money put in the grocery fund, confirmed, and what the fund took in. */
  const putIn = (occurred_on: string, put_in: string) => ({
    ...fundInEntry({ occurred_on, status: 'confirmed', waiting_for: null }),
    funds: [groceryFund()],
    totals: [fundTotals(GROCERY_FUND_ID, { put_in })],
  });

  for (const [what, answered, act, put_in] of [
    [
      "a save's answer, of its month",
      putIn('2026-12-12', '2500.00'),
      (entries: EntriesService) => entries.confirm(fundInEntry()),
      '2500.00',
    ],
    [
      'the same after one of another month',
      putIn('2026-11-12', '500.00'),
      (entries: EntriesService) => entries.confirm(fundInEntry()),
      '2000.00',
    ],
    [
      'the same once more rows load',
      putIn('2026-12-12', '2500.00'),
      (entries: EntriesService) => entries.showMoreMoves(),
      '2000.00',
    ],
  ] as const) {
    test(`what the month came to in each fund, on Funds: ${what}`, async function (assert) {
      // GIVEN Funds shows December, with rows to come: ৳2,000 was put in the
      //       grocery fund, ৳5,000 in the home fund
      // WHEN  ৳500 put in the grocery fund, of December or November, is
      //       confirmed, or the next rows load
      // THEN  the grocery fund's month takes December's answer, and only it;
      //       the home fund's stays
      worker.use(
        http.get('*/api/v1/entries/moves', ({ request }) => {
          const more = new URL(request.url).searchParams.has('cursor');
          const totals = [
            fundTotals(GROCERY_FUND_ID, { put_in: '2000.00' }),
            fundTotals(HOME_FUND_ID, { put_in: '5000.00' }),
          ];
          return HttpResponse.json({
            success: true,
            message: 'Money moved',
            data: movesMonth({
              entries: [more ? rent : given],
              next_cursor: more ? null : 'more',
              totals: more ? null : totals,
            }),
          });
        }),
        decideEntryApi(answered),
      );
      const entries = entriesService(this.owner);
      await entries.openMoves();

      await act(entries);

      assert.deepEqual(entries.moves?.totals, [
        fundTotals(GROCERY_FUND_ID, { put_in }),
        fundTotals(HOME_FUND_ID, { put_in: '5000.00' }),
      ]);
    });
  }

  for (const [what, save, reads] of [
    [
      'money was put in and confirmed',
      (entries: EntriesService) =>
        entries.putMoneyIn({
          id: ENTRY_ID,
          fund_id: GROCERY_FUND_ID,
          holder_id: HIJAM.id,
          occurred_on: '2026-12-12',
          amount: '500',
          receipt_id: RECEIPT_ID,
        }),
      ['GET entries/moves'],
    ],
    [
      'groceries were paid from a fund',
      (entries: EntriesService) =>
        entries.saveGroceries(
          groceries({ paid_from: 'held', fund_id: GROCERY_FUND_ID }),
        ),
      ['GET entries/moves'],
    ],
    [
      'money given waits, which changes nothing a month came to',
      (entries: EntriesService) => entries.give(giving),
      [],
    ],
  ] as const) {
    test(`Funds opened again reads its moves only if a month's totals changed: ${what}`, async function (assert) {
      // GIVEN Expenses and Funds were opened, both on December
      // WHEN  money is put in, spent or given from a fund; then Funds is
      //       closed and opened again
      // THEN  its moves are read again, but not after the money given
      const log = requestLog();
      worker.use(
        log.handler,
        entriesApi(),
        movesApi(movesMonth({ totals: [fundTotals(GROCERY_FUND_ID)] })),
        saveFundInApi(() => putIn('2026-12-12', '500.00')),
        saveGroceriesApi(() => fromTheFund),
        saveGiveApi(() => ({
          ...giveEntry(),
          funds: [groceryFund()],
          totals: [fundTotals(GROCERY_FUND_ID)],
        })),
      );
      const entries = entriesService(this.owner);
      await entries.openMonth();
      await entries.openMoves();
      await save(entries);
      entries.closeFunds();
      log.clear();

      await entries.openMoves();

      assert.deepEqual(await log.sent(), [...reads]);
    });
  }

  test("a payment's confirmed correction has the first page of the moves read again, with the filters kept", async function (assert) {
    // GIVEN Funds shows the home fund's December, two pages of it: Maruf's
    //       rent, whose correction waits, and more rent
    // WHEN  the correction is confirmed
    // THEN  only the home fund's first page is read again, and is on screen
    const log = requestLog();
    const correction = fundInEntry({
      id: CORRECTION_ID,
      original_id: rent.id,
      fund: HOME_FUND,
    });
    worker.use(
      log.handler,
      http.get('*/api/v1/entries/moves', ({ request }) => {
        const more = new URL(request.url).searchParams.has('cursor');
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: movesMonth({
            entries: [more ? { ...rent, id: 'older' } : rent],
            next_cursor: more ? null : 'more',
          }),
        });
      }),
      decideEntryApi({ ...correction, status: 'confirmed' }),
    );
    const entries = entriesService(this.owner);
    await entries.openMoves();
    await entries.filterMoves('fund', HOME_FUND_ID);
    await entries.showMoreMoves();
    log.clear();

    await entries.confirm(correction);

    assert.deepEqual(
      (await log.sent()).filter((each) => each.startsWith('GET entries/moves')),
      [`GET entries/moves?fund=${HOME_FUND_ID}`],
    );
    assert.deepEqual(
      entries.moves?.entries.map(({ id }) => id),
      ['rent'],
    );
  });

  test('a new fund made with money put in joins Funds and the cached list, with nothing read', async function (assert) {
    // GIVEN Funds shows December, with the grocery fund and the home fund
    // WHEN  Rabbi puts ৳3,000 in + New fund called New sofa
    // THEN  only the save is sent; New sofa is on Funds, with what came in
    //       this month, and in the funds read again
    const log = requestLog();
    const sofa = newSofa({ total: '3000.00' });
    const cameIn = fundTotals(SOFA_ID, { put_in: '3000.00' });
    worker.use(
      log.handler,
      ...fundsApi(),
      movesApi(movesMonth({ totals: [fundTotals(HOME_FUND_ID)] })),
      saveFundInApi((fields) => ({
        ...fundInEntry({ id: fields.id, fund: SOFA, status: 'confirmed' }),
        funds: [sofa],
        totals: [cameIn],
      })),
    );
    const entries = entriesService(this.owner);
    const funds = this.owner.lookup('service:funds');
    await entries.openMoves();
    funds.show(await funds.list());
    log.clear();

    await entries.putMoneyIn({
      id: ENTRY_ID,
      new_fund: { name: 'New sofa' },
      holder_id: ME_ID,
      occurred_on: '2026-12-12',
      amount: '3000',
      method: 'cash',
      receipt_id: RECEIPT_ID,
    });
    const listed = await funds.list();

    assert.deepEqual(await log.sent(), ['POST entries/fund-in']);
    assert.strictEqual(funds.shown?.[2]?.name, 'New sofa');
    assert.deepEqual(entries.moves?.totals, [fundTotals(HOME_FUND_ID), cameIn]);
    assert.strictEqual(listed.length, 3);
    assert.strictEqual(listed[2]?.name, 'New sofa');
    assert.strictEqual(listed[2]?.total, '3000.00');
  });
});
