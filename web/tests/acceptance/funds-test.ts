import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  currentURL,
  fillIn,
  findAll,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import {
  type FundInFields,
  type GiveFields,
  type GroceryFields,
  type HandoverFields,
  ME_ID,
  entriesApi,
  entriesMonth,
  entry,
  giveEntry,
  saveFundInApi,
  saveGiveApi,
  saveGroceriesApi,
  saveHandoverApi,
  spends,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { DEFAULT_TIME_ZONE, thisMonthLabel } from 'colivo-web/utils/months';
import { billsToPay, billsToPayApi } from 'colivo-web/tests/helpers/bills';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  membersApi,
  owner,
  publicMembersApi,
} from 'colivo-web/tests/helpers/members';
import {
  GROCERY_FUND_ID,
  HIJAM,
  type KeepersFields,
  MARUF,
  PEOPLE,
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
  shopper,
} from 'colivo-web/tests/helpers/funds';

module('Acceptance | funds', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: the owner adds a fund keeper on Settings → Funds', async function (assert) {
    // GIVEN the owner is logged in; nobody keeps either fund
    // WHEN  on Home settings → Funds he presses "+ Maruf" under the
    //       grocery fund's keepers and saves
    // THEN  one save is sent, for the grocery fund, with Maruf; his chip
    //       reads "✓ Maruf"; the funds are not read again
    const log = requestLog();
    const sent: Record<string, string[]> = {};
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...membersApi(PEOPLE),
      ...fundsApi(undefined, sent),
    );
    await visit('/settings/funds');
    log.clear();

    await click(`[data-test-fund="grocery"] [data-test-keeper="${MARUF.id}"]`);
    await click('[data-test-save-keepers]');

    assert.deepEqual(sent, { [GROCERY_FUND_ID]: [MARUF.id] });
    assert
      .dom(`[data-test-fund="grocery"] [data-test-keeper="${MARUF.id}"]`)
      .hasText('✓ Maruf');
    assert.deepEqual(await log.sent(), [
      `PUT funds/${GROCERY_FUND_ID}/keepers`,
    ]);
  });

  test('a manager opening Settings → Funds can choose keepers', async function (assert) {
    // GIVEN Hijam (a manager) is logged in; nobody keeps either fund
    // WHEN  he opens Home settings → Funds
    // THEN  the grocery fund offers "+ Maruf" and "+ Shusil", and there is
    //       a Save
    worker.use(
      loggedInAs('manager', { id: HIJAM.id, name: HIJAM.name }),
      ...membersApi(PEOPLE),
      ...fundsApi(),
    );

    await visit('/settings/funds');

    assert.deepEqual(
      findAll('[data-test-fund="grocery"] [data-test-keeper]').map((chip) =>
        chip.textContent?.trim(),
      ),
      ['+ Maruf', '+ Shusil'],
    );
    assert.dom('[data-test-save-keepers]').exists();
  });

  test("a member who holds no fund chooses whose money from the home's members", async function (assert) {
    // GIVEN Maruf (a member, holding no fund) is logged in; Rabbi, Maruf and
    //       Shusil live in the home
    // WHEN  he opens Put money in on Expenses → Funds
    // THEN  Whose money lists Maruf first, then Rabbi Hasan and Shusil
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
      entriesApi(),
      publicMembersApi([owner, MARUF, SHUSIL]),
      ...fundsApi([
        groceryFund({ holders: [holder(owner, '0.00', 'owner')] }),
        homeFund(),
      ]),
    );

    await visit('/expenses/funds');
    await click('[data-test-put-money-in]');

    assert.deepEqual(
      findAll('[data-test-whose-money] option').map((each) =>
        each.textContent?.trim(),
      ),
      ['Maruf', 'Rabbi Hasan', 'Shusil'],
    );
  });

  test('acceptance: a member puts money in, the keeper confirms it and spends from the fund', async function (assert) {
    // GIVEN Shusil keeps the grocery fund and holds nothing; Maruf (a
    //       member) is logged in
    // WHEN  on Expenses → Funds Maruf puts in ৳2,000, naming Shusil
    //       as the one who got it, with a receipt; he logs out, Shusil logs
    //       in, confirms it from Home's Needs you, and from "I spent from the
    //       fund" adds ৳450 of groceries paid from the grocery fund
    // THEN  the money put in names Shusil; Needs you lists "Maruf put ৳2,000
    //       in the grocery fund"; once confirmed Shusil's card reads "you
    //       hold ৳2,000"; the groceries are sent paid from the grocery fund
    const putIn: FundInFields[] = [];
    const bought: GroceryFields[] = [];
    let shusilHolds = '0.00';
    const fundsNow = () => [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, shusilHolds)],
        total: shusilHolds,
      }),
      homeFund(),
    ];
    worker.use(
      loggedInAs('member'),
      ...uploadsApi(),
      entriesApi(),
      publicMembersApi([owner, MARUF, SHUSIL]),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      saveFundInApi(
        (fields) => ({
          ...entry({
            id: fields.id,
            kind: 'fund_in',
            amount: '2000.00',
            pocket_part: '2000.00',
            fund: 'grocery',
            holder: keeper(SHUSIL),
            note: null,
            can_withdraw: true,
          }),
          funds: fundsNow(),
          spendable_by: [],
        }),
        putIn,
      ),
      http.post('*/api/v1/auth/log-out', () => {
        worker.use(notLoggedIn);
        return HttpResponse.json({ success: true, message: 'Logged out' });
      }),
    );
    await visit('/expenses/funds');
    await click('[data-test-put-money-in]');
    await click(`[data-test-who-got-it="${SHUSIL.id}"]`);
    await fillIn('[data-test-fund-in-amount]', '2000');
    await triggerEvent('[data-test-fund-in-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-fund-in]');

    assert.deepEqual(
      putIn.map(({ fund_id, holder_id, amount }) => [
        fund_id,
        holder_id,
        amount,
      ]),
      [[GROCERY_FUND_ID, SHUSIL.id, '2000']],
    );

    const waiting = entry({
      id: putIn[0]!.id,
      kind: 'fund_in',
      amount: '2000.00',
      pocket_part: '2000.00',
      fund: 'grocery',
      holder: keeper(SHUSIL),
      note: null,
      can_confirm: true,
    });
    worker.use(
      waitingEntriesApi([waiting]),
      http.post('*/api/v1/entries/:id/confirm', () => {
        shusilHolds = '2000.00';
        return HttpResponse.json({
          success: true,
          message: 'Entry confirmed',
          data: {
            ...waiting,
            status: 'confirmed',
            can_confirm: false,
            funds: fundsNow(),
            spendable_by: [],
          },
        });
      }),
      saveGroceriesApi((fields) => entry({ id: fields.id }), bought),
    );
    await click('[data-test-log-out]');
    // Shusil logs in on this computer.
    worker.use(
      loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }),
      entriesApi(
        entriesMonth({
          spendable_by: [spends(SHUSIL, { grocery_fund: '2000.00' })],
        }),
      ),
    );
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${waiting.id}"]`)
      .includesText('Maruf put ৳2,000 in the grocery fund');

    await click(`[data-test-confirm-entry="${waiting.id}"]`);
    assert.dom('[data-test-you-hold]').includesText('৳2,000');

    await click('[data-test-spent-from-fund]');
    assert
      .dom('[data-test-groceries-paid-from] option:checked')
      .hasText('Grocery fund (৳2,000)');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      bought.map(({ paid_from, with_pocket }) => [paid_from, with_pocket]),
      [['grocery_fund', true]],
    );
  });

  test('acceptance: a keeper gives grocery money and the shopper hands the leftover back', async function (assert) {
    // GIVEN Shusil keeps the grocery fund and holds ৳2,000; she is logged in
    // WHEN  from Home's "Give for groceries" she gives Maruf ৳500; she logs
    //       out, Maruf logs in and, having confirmed it and spent ৳420, hands
    //       the ৳80 left back to Shusil from Home's "Money given to you"; he logs out,
    //       Shusil logs in and confirms it from Needs you
    // THEN  the give sent names Maruf and ৳500 from the grocery fund; the
    //       hand-back sent names Shusil, ৳80 of money given; Needs you lists
    //       "Maruf hands back ৳80 of grocery money"; once confirmed,
    //       Shusil's card reads "you hold ৳1,580"
    const given: GiveFields[] = [];
    const handed: HandoverFields[] = [];
    let shusilHolds = '2000.00';
    let marufHas = shopper(MARUF);
    const fundsNow = () => [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, shusilHolds)],
        with_shoppers: shusilHolds === '2000.00' ? [] : [marufHas],
      }),
      homeFund(),
    ];
    const logOut = http.post('*/api/v1/auth/log-out', () => {
      worker.use(notLoggedIn);
      return HttpResponse.json({ success: true, message: 'Logged out' });
    });
    worker.use(
      loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }),
      entriesApi(),
      publicMembersApi(PEOPLE),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      saveGiveApi(
        (fields) => ({
          ...entry({
            id: fields.id,
            kind: 'give',
            amount: '500.00',
            pocket_part: '0.00',
            shared_part: '500.00',
            shared_from: 'held',
            fund: 'grocery',
            holder: keeper(SHUSIL),
            note: null,
            receipt_id: null,
            waiting_for: keeper(MARUF),
            can_withdraw: true,
          }),
          funds: fundsNow(),
          spendable_by: [],
        }),
        given,
      ),
      logOut,
    );
    await visit('/');
    await click('[data-test-give-for-groceries]');
    await fillIn('[data-test-give-shopper]', MARUF.id);
    await fillIn('[data-test-give-amount]', '500');
    await click('[data-test-save-give]');

    assert.deepEqual(
      given.map(({ fund_id, member_id, amount }) => [
        fund_id,
        member_id,
        amount,
      ]),
      [[GROCERY_FUND_ID, MARUF.id, '500']],
    );

    // Maruf confirmed it and spent ৳420.
    shusilHolds = '1500.00';
    marufHas = shopper(MARUF, '500.00', {
      spent: '420.00',
      left: '80.00',
      can_spend: '80.00',
    });
    worker.use(
      saveHandoverApi((fields) => {
        marufHas = { ...marufHas, handing_back: '80.00', can_spend: '0.00' };
        return {
          ...entry({
            id: fields.id,
            kind: 'handover',
            amount: '80.00',
            pocket_part: '0.00',
            shared_part: '80.00',
            shared_from: 'given',
            fund: 'grocery',
            holder: keeper(SHUSIL),
            note: null,
            receipt_id: null,
            can_withdraw: true,
          }),
          funds: fundsNow(),
          spendable_by: [],
        };
      }, handed),
    );
    await click('[data-test-log-out]');
    // Maruf logs in on this computer.
    worker.use(loggedInAs('member', { id: MARUF.id, name: 'Maruf' }));
    await visit('/');
    await click('[data-test-hand-back]');
    await click(`[data-test-hand-back-to="${SHUSIL.id}"]`);
    await fillIn('[data-test-hand-back-amount]', '80');
    await click('[data-test-save-hand-back]');

    assert.deepEqual(
      handed.map(({ fund_id, holder_id, from, amount }) => [
        fund_id,
        holder_id,
        from,
        amount,
      ]),
      [[GROCERY_FUND_ID, SHUSIL.id, 'given', '80']],
    );

    const waiting = entry({
      id: handed[0]!.id,
      kind: 'handover',
      amount: '80.00',
      pocket_part: '0.00',
      shared_part: '80.00',
      shared_from: 'given',
      fund: 'grocery',
      holder: keeper(SHUSIL),
      note: null,
      receipt_id: null,
      can_confirm: true,
    });
    worker.use(
      waitingEntriesApi([waiting]),
      http.post('*/api/v1/entries/:id/confirm', () => {
        shusilHolds = '1580.00';
        marufHas = { ...marufHas, left: '0.00', handing_back: '0.00' };
        return HttpResponse.json({
          success: true,
          message: 'Entry confirmed',
          data: {
            ...waiting,
            status: 'confirmed',
            can_confirm: false,
            funds: fundsNow(),
            spendable_by: [],
          },
        });
      }),
    );
    await click('[data-test-log-out]');
    worker.use(loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }));
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${waiting.id}"]`)
      .includesText('Maruf hands back ৳80 of grocery money');

    await click(`[data-test-confirm-entry="${waiting.id}"]`);

    assert.dom('[data-test-you-hold]').includesText('৳1,580');
  });

  test('acceptance: Maruf confirms money given to him on Home, then spends it', async function (assert) {
    // GIVEN Shusil keeps the grocery fund and gave Maruf ৳500 of it, waiting
    //       for him; Maruf (a member) is logged in
    // WHEN  he presses Confirm on Home's Needs you, then Spend ›, and
    //       records ৳450 of groceries paid from the money given
    // THEN  Needs you says "Shusil gave you ৳500 for groceries"; once
    //       confirmed, Money given to you shows ৳500; the groceries are sent
    //       paid from the money given
    const bought: GroceryFields[] = [];
    let confirmed = false;
    const give = entry({
      kind: 'give',
      amount: '500.00',
      pocket_part: '0.00',
      shared_part: '500.00',
      shared_from: 'held',
      fund: 'grocery',
      holder: keeper(SHUSIL),
      note: null,
      receipt_id: null,
      created_by: 'Shusil',
      waiting_for: MARUF,
      can_confirm: true,
    });
    const fundsNow = () => [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [holder(SHUSIL, confirmed ? '1500.00' : '2000.00')],
        with_shoppers: confirmed ? [shopper(MARUF)] : [],
        waiting: confirmed ? [] : [give],
      }),
      homeFund(),
    ];
    const spendable = () =>
      confirmed ? [spends(MARUF, { given: '500.00' })] : [];
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
      ...uploadsApi(),
      publicMembersApi(PEOPLE),
      waitingEntriesApi([give]),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      http.get('*/api/v1/entries', () =>
        HttpResponse.json({
          success: true,
          message: 'Entries',
          data: entriesMonth({ spendable_by: spendable() }),
        }),
      ),
      http.post('*/api/v1/entries/:id/confirm', () => {
        confirmed = true;
        return HttpResponse.json({
          success: true,
          message: 'Entry confirmed',
          data: {
            ...give,
            status: 'confirmed',
            waiting_for: null,
            can_confirm: false,
            funds: fundsNow(),
            spendable_by: spendable(),
          },
        });
      }),
      saveGroceriesApi((fields) => entry({ id: fields.id }), bought),
    );
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${give.id}"]`)
      .includesText('Shusil gave you ৳500 for groceries');
    assert.dom('[data-test-money-given]').doesNotExist();

    await click(`[data-test-confirm-entry="${give.id}"]`);
    assert.dom('[data-test-given-for]').hasText('For groceries · ৳500');
    await click('[data-test-spend-given]');
    await fillIn('[data-test-groceries-paid-from]', 'given');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Rice, dal');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      bought.map(({ paid_from, with_pocket }) => [paid_from, with_pocket]),
      [['given', true]],
    );
  });

  test('acceptance: a keeper hands cash to the owner, who confirms, then removes the keeper', async function (assert) {
    // GIVEN Shusil keeps the grocery fund, holds ৳1,000 and is logged in
    // WHEN  on Expenses → Funds Shusil presses Hand over cash and
    //       sends ৳1,000 to Rabbi, then logs out; the owner logs in,
    //       confirms it from Needs you, and on Settings → Funds takes
    //       Shusil's keeping away and saves
    // THEN  the handover sent names the grocery fund, Rabbi, the cash held
    //       and ৳1,000; Needs you lists "Shusil hands over ৳1,000 of the
    //       grocery fund"; the keepers saved for the grocery fund are none
    const handed: HandoverFields[] = [];
    const kept: Record<string, string[]> = {};
    let shusilHolds = holder(SHUSIL, '1000.00');
    let rabbiHolds = holder(owner, '0.00', 'owner');
    const fundsNow = () => [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [rabbiHolds, shusilHolds],
      }),
      homeFund(),
    ];
    const logOut = http.post('*/api/v1/auth/log-out', () => {
      worker.use(notLoggedIn);
      return HttpResponse.json({ success: true, message: 'Logged out' });
    });
    worker.use(
      loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }),
      entriesApi(),
      publicMembersApi(PEOPLE),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      ...fundsApi(undefined, kept),
      saveHandoverApi((fields) => {
        shusilHolds = {
          ...shusilHolds,
          locked: '1000.00',
          can_spend: '0.00',
          handing_to: [keeper(owner)],
        };
        return {
          ...entry({
            id: fields.id,
            kind: 'handover',
            amount: '1000.00',
            pocket_part: '0.00',
            shared_part: '1000.00',
            shared_from: 'held',
            fund: 'grocery',
            member: keeper(SHUSIL),
            holder: keeper(owner),
            note: null,
            receipt_id: null,
            can_withdraw: true,
          }),
          funds: fundsNow(),
          spendable_by: [],
        };
      }, handed),
      logOut,
    );
    await visit('/expenses/funds');
    await click('[data-test-hand-over-cash]');
    await click(`[data-test-handover-to="${owner.id}"]`);
    await fillIn('[data-test-handover-amount]', '1000');
    await click('[data-test-save-handover]');

    assert.deepEqual(
      handed.map(({ fund_id, to_fund_id, holder_id, from, amount }) => [
        fund_id,
        to_fund_id,
        holder_id,
        from,
        amount,
      ]),
      [[GROCERY_FUND_ID, undefined, owner.id, 'held', '1000']],
    );

    const waiting = entry({
      id: handed[0]!.id,
      kind: 'handover',
      amount: '1000.00',
      pocket_part: '0.00',
      shared_part: '1000.00',
      shared_from: 'held',
      fund: 'grocery',
      member: keeper(SHUSIL),
      holder: keeper(owner),
      note: null,
      receipt_id: null,
      can_confirm: true,
    });
    worker.use(
      ...membersApi(PEOPLE),
      waitingEntriesApi([waiting]),
      http.post('*/api/v1/entries/:id/confirm', () => {
        shusilHolds = holder(SHUSIL, '0.00');
        rabbiHolds = holder(owner, '1000.00', 'owner');
        return HttpResponse.json({
          success: true,
          message: 'Entry confirmed',
          data: {
            ...waiting,
            status: 'confirmed',
            can_confirm: false,
            funds: fundsNow(),
            spendable_by: [],
          },
        });
      }),
    );
    await click('[data-test-log-out]');
    worker.use(loggedInAs('owner'));
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${waiting.id}"]`)
      .includesText('Shusil hands over ৳1,000 of the grocery fund');

    await click(`[data-test-confirm-entry="${waiting.id}"]`);
    await visit('/settings/funds');
    await click(`[data-test-fund="grocery"] [data-test-keeper="${SHUSIL.id}"]`);
    await click('[data-test-save-keepers]');

    assert.deepEqual(kept, { [GROCERY_FUND_ID]: [] });
  });

  test('a member who holds no fund opening Give money lands on the Funds tab', async function (assert) {
    // GIVEN Shusil keeps the grocery fund; Maruf, a member, keeps none
    // WHEN  Maruf opens /expenses/give
    // THEN  he is on Expenses → Funds, with no Give for groceries
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: 'Maruf' }),
      entriesApi(),
      ...fundsApi([
        groceryFund({
          keepers: [keeper(SHUSIL)],
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL)],
        }),
        homeFund(),
      ]),
    );

    await visit('/expenses/give');

    assert.strictEqual(currentURL(), '/expenses/funds');
    assert.dom('[data-test-give-for-groceries]').doesNotExist();
  });

  test('a home fund keeper opens Give money and sees only To pay a bill', async function (assert) {
    // GIVEN Maruf, a member, keeps the home fund and holds ৳1,000 of it; he
    //       doesn't keep the grocery fund
    // WHEN  he opens /expenses/give
    // THEN  he stays on Give money, with To pay a bill and no For groceries
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: 'Maruf' }),
      entriesApi(),
      billsToPayApi(billsToPay({ can_pay: true })),
      ...fundsApi([
        groceryFund({ holders: [holder(owner, '0.00', 'owner')] }),
        homeFund({
          keepers: [keeper(MARUF)],
          holders: [holder(owner, '0.00', 'owner'), holder(MARUF, '1000.00')],
        }),
      ]),
    );

    await visit('/expenses/give');

    assert.strictEqual(currentURL(), '/expenses/give');
    assert.dom('[data-test-give-for-bill]').exists();
    assert
      .dom('[aria-label="For groceries · from the grocery fund"]')
      .doesNotExist();
  });

  test('a member who holds no fund opening Hand over cash lands on the Funds tab', async function (assert) {
    // GIVEN Shusil keeps the grocery fund; Maruf, a member, holds no fund
    // WHEN  Maruf opens /expenses/handover
    // THEN  they are on Expenses → Funds, with no Hand over cash
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: 'Maruf' }),
      entriesApi(),
      ...fundsApi([
        groceryFund({
          keepers: [keeper(SHUSIL)],
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL)],
        }),
        homeFund(),
      ]),
    );

    await visit('/expenses/handover');

    assert.strictEqual(currentURL(), '/expenses/funds');
    assert.dom('[data-test-hand-over-cash]').doesNotExist();
  });

  test('a home fund keeper sees a handover waiting for them on Needs you', async function (assert) {
    // GIVEN Maruf, a member, keeps the home fund; Rabbi hands them ৳1,000
    //       of it, waiting
    // WHEN  Maruf opens Home
    // THEN  the home fund card shows, and Needs you lists "Rabbi Hasan
    //       hands over ৳1,000 of the home fund"
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
      waitingEntriesApi([
        entry({
          kind: 'handover',
          member: { id: owner.id, name: owner.name },
          holder: { id: MARUF.id, name: MARUF.name },
          amount: '1000.00',
          pocket_part: '0.00',
          shared_part: '1000.00',
          shared_from: 'held',
          fund: 'home',
          note: null,
          receipt_id: null,
          can_confirm: true,
        }),
      ]),
      publicMembersApi([owner, MARUF, SHUSIL]),
      ...fundsApi([
        groceryFund(),
        homeFund({
          keepers: [keeper(MARUF)],
          holders: [holder(owner, '1000.00', 'owner'), holder(MARUF)],
        }),
      ]),
    );

    await visit('/');

    assert.dom('[data-test-home-fund-card]').exists();
    assert
      .dom('[data-test-waiting-entry]')
      .includesText('Rabbi Hasan hands over ৳1,000 of the home fund');
  });

  test("a member holding the grocery fund chooses whose money is put in from Home's card", async function (assert) {
    // GIVEN Shusil, a member, holds the grocery fund; Rabbi, Maruf and
    //       Shusil are the current members; she is logged in
    // WHEN  on Home she presses + Money put in and says she got it
    // THEN  Whose money lists her first, then the others A to Z
    worker.use(
      loggedInAs('member', { id: SHUSIL.id, name: SHUSIL.name }),
      waitingEntriesApi([]),
      publicMembersApi([owner, MARUF, SHUSIL]),
      ...fundsApi([
        groceryFund({
          keepers: [keeper(SHUSIL)],
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
        }),
        homeFund(),
      ]),
    );
    await visit('/');
    await click('[data-test-money-put-in]');
    await click(`[data-test-who-got-it="${SHUSIL.id}"]`);

    assert.deepEqual(
      findAll('[data-test-whose-money] option').map((each) =>
        each.textContent?.trim(),
      ),
      ['Shusil', 'Maruf', 'Rabbi Hasan'],
    );
  });

  test("acceptance: a manager makes Maruf a keeper, then puts Shusil's money in to him", async function (assert) {
    // GIVEN Hijam (a manager) is logged in; nobody keeps the grocery fund
    // WHEN  on Home settings → Funds he makes Maruf the grocery fund's
    //       keeper and saves; then on Expenses → Funds he puts in ৳500 of
    //       Shusil's money, which Maruf got, with a receipt
    // THEN  the keepers sent are Maruf; the money put in is sent as
    //       Shusil's, received by Maruf
    const keepers: Record<string, string[]> = {};
    const putIn: FundInFields[] = [];
    const fundsNow = () => [
      groceryFund({
        keepers: (keepers[GROCERY_FUND_ID] ?? []).length ? [keeper(MARUF)] : [],
        holders: [
          ...((keepers[GROCERY_FUND_ID] ?? []).length
            ? [holder(MARUF, '0.00')]
            : []),
          holder(HIJAM, '0.00', 'manager'),
          holder(owner, '0.00', 'owner'),
        ],
      }),
      homeFund(),
    ];
    worker.use(
      loggedInAs('manager', { id: HIJAM.id, name: HIJAM.name }),
      ...uploadsApi(),
      entriesApi(),
      ...membersApi(PEOPLE),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      // As the real API, the answer is the fund with its new holders.
      http.put('*/api/v1/funds/:id/keepers', async ({ params, request }) => {
        const { membership_ids } = (await request.json()) as KeepersFields;
        keepers[String(params['id'])] = membership_ids;
        return HttpResponse.json({
          success: true,
          message: 'Fund keepers saved',
          data: fundsNow()[0],
        });
      }),
      saveFundInApi(
        (fields) => entry({ id: fields.id, kind: 'fund_in', fund: 'grocery' }),
        putIn,
      ),
    );

    await visit('/settings/funds');
    await click(`[data-test-fund="grocery"] [data-test-keeper="${MARUF.id}"]`);
    await click('[data-test-save-keepers]');
    await visit('/expenses/funds');
    await click('[data-test-put-money-in]');
    await fillIn('[data-test-whose-money]', SHUSIL.id);
    await click(`[data-test-who-got-it="${MARUF.id}"]`);
    await fillIn('[data-test-fund-in-amount]', '500');
    await triggerEvent('[data-test-fund-in-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-fund-in]');

    assert.deepEqual(keepers, { [GROCERY_FUND_ID]: [MARUF.id] });
    assert.deepEqual(
      putIn.map(({ member_id, holder_id, amount }) => [
        member_id,
        holder_id,
        amount,
      ]),
      [[SHUSIL.id, MARUF.id, '500']],
    );
  });

  test("opening Funds reads only the funds and the month's entries", async function (assert) {
    // GIVEN the owner is logged in; Maruf, a member, lives in the home
    // WHEN  the owner opens /funds directly, as a reload does
    // THEN  only who they are, the funds and the month's entries are asked
    //       for; the home fund's card shows
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      entriesApi(),
      ...membersApi([owner, MARUF]),
      ...fundsApi(),
    );

    await visit('/funds');

    assert.deepEqual([...(await log.sent())].sort(), [
      'GET entries',
      'GET funds',
      'GET me',
    ]);
    assert.dom('[data-test-fund-card="home"]').exists();
  });

  test('from Expenses to Funds and back, each page shows its own list', async function (assert) {
    // GIVEN the owner is logged in; this month Maruf bought groceries, and
    //       Hijam gave him ৳500
    // WHEN  the owner opens Expenses, then Funds, then Expenses again
    // THEN  Expenses lists the groceries, Funds the money given, and
    //       Expenses the groceries again
    const groceries = entry({ id: 'groceries' });
    const give = giveEntry({ id: 'give' });
    worker.use(
      loggedInAs('owner'),
      entriesApi(entriesMonth({ entries: [groceries, give] })),
      ...membersApi([owner, MARUF]),
      ...fundsApi(),
    );
    const listed = () =>
      findAll('[data-test-entry]').map((row) =>
        row.getAttribute('data-test-entry'),
      );
    const lists: unknown[] = [];

    for (const page of ['/expenses', '/funds', '/expenses']) {
      await visit(page);
      lists.push(listed());
    }

    assert.deepEqual(lists, [['groceries'], ['give'], ['groceries']]);
  });

  test("Home's Move money opens the form on this month, and closing it clears the address", async function (assert) {
    // GIVEN the owner opened November's Funds, then Home
    // WHEN  they press Move money in Quick actions, then Cancel
    // THEN  the form is open on this month's Funds, then closed, and the
    //       address no longer says it is open
    worker.use(
      loggedInAs('owner'),
      entriesApi(),
      ...membersApi([owner]),
      ...fundsApi(),
    );
    await visit('/funds?month=2026-11-01');
    await visit('/');

    await click('[data-test-quick-move-money]');
    assert.strictEqual(currentURL(), '/funds?move=put');
    assert.dom('[data-test-move-money-dialog]').exists();
    await click('[data-test-form-cancel]');

    assert.strictEqual(currentURL(), '/funds');
    assert.dom('[data-test-move-money-dialog]').doesNotExist();
  });

  const readers = [
    // [who, what the form reads as it opens]
    ['the owner', 'owner', ['GET bills/to-pay', 'GET members']],
    ['a member who holds no fund', 'member', []],
  ] as const;
  for (const [who, role, reads] of readers) {
    test(`Move money reads what ${who} chooses from only when it opens`, async function (assert) {
      // GIVEN the owner holds both funds; ${who} opened Funds
      // WHEN  they press + Move money
      // THEN  it asks for ${reads.join(' and ') || 'nothing'}
      const log = requestLog();
      const holders = [
        holder({ id: ME_ID, name: owner.name }, '0.00', 'owner'),
      ];
      const mine = role === 'owner' ? holders : [];
      worker.use(
        log.handler,
        loggedInAs(role),
        entriesApi(),
        ...membersApi([owner]),
        ...fundsApi([
          groceryFund({ holders: mine }),
          homeFund({ holders: mine }),
        ]),
        billsToPayApi(),
      );
      await visit('/funds');
      await log.sent();
      log.clear();

      await click('[data-test-move-money]');

      assert.deepEqual([...(await log.sent())].sort(), [...reads]);
      assert.dom('[data-test-payment-form]').exists();
    });
  }

  for (const move of ['give', 'hand', 'refund', 'rubbish']) {
    test(`a member who can't ${move} money opens Put money in instead`, async function (assert) {
      // GIVEN Maruf, a member, holds no fund and was given no money
      // WHEN  he opens /funds?move=${move}
      // THEN  Move money is open on Put money in, the one thing he can do
      worker.use(
        loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
        entriesApi(),
        ...fundsApi(),
      );

      await visit(`/funds?move=${move}`);

      assert.dom('[data-test-move]').exists({ count: 1 });
      assert.dom('[data-test-move="put"] input').isChecked();
      assert.dom('[data-test-payment-form]').exists();
    });
  }

  const receivers = [
    // [who got it, whom it waits for, what Funds says]
    ['the owner', ME_ID, null, '৳1,000 is now in your cash.'],
    [
      'Hijam',
      HIJAM.id,
      keeper(HIJAM),
      '৳1,000 is waiting for Hijam to confirm.',
    ],
  ] as const;
  for (const [who, id, waitingFor, words] of receivers) {
    test(`once money ${who} got is saved, Funds says where it is`, async function (assert) {
      // GIVEN the owner and Hijam (a manager) hold the home fund; Funds
      //       lists only the grocery fund's money
      // WHEN  the owner puts in ৳1,000 of rent, which ${who} got
      // THEN  Move money closes, and Funds says "${words}" and lists every
      //       fund's money again
      worker.use(
        loggedInAs('owner'),
        entriesApi(),
        ...membersApi([owner, HIJAM]),
        ...uploadsApi(),
        billsToPayApi(),
        ...fundsApi([
          groceryFund(),
          homeFund({
            holders: [
              holder({ id: ME_ID, name: owner.name }, '0.00', 'owner'),
              holder(HIJAM, '0.00', 'manager'),
            ],
          }),
        ]),
        saveFundInApi((fields) =>
          entry({
            id: fields.id,
            kind: 'fund_in',
            amount: '1000.00',
            fund: 'home',
            paid_for: 'rent',
            status: waitingFor ? 'waiting' : 'confirmed',
            waiting_for: waitingFor,
          }),
        ),
      );
      await visit('/funds');
      await click('[data-test-fund-tab="grocery"]');
      await click('[data-test-move-money]');
      await select('[data-test-who-got-it]', id);
      await fillIn('[data-test-payment-amount]', '1000');
      await triggerEvent('[data-test-payment-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });

      await click('[data-test-save-payment]');

      assert.strictEqual(currentURL(), '/funds');
      assert.dom('[data-test-saved]').hasText(words);
      assert
        .dom('[data-test-fund-tab="all"]')
        .hasAttribute('aria-pressed', 'true');
    });
  }

  test('acceptance: reloading Funds asks only for the funds, and money put in says who added it', async function (assert) {
    // GIVEN the owner is logged in; Hijam, a manager, recorded ৳1,000 of
    //       Maruf's money put in the grocery fund on 21 Dec at 9:02 pm
    // WHEN  the owner opens /expenses/funds directly, as a reload does
    // THEN  only who they are and the funds are asked for, and the money
    //       put in was added by "Hijam · Manager", "21 Dec, 9:02 pm"
    const log = requestLog();
    const putIn = entry({
      kind: 'fund_in',
      amount: '1000.00',
      pocket_part: '1000.00',
      fund: 'grocery',
      holder: keeper(SHUSIL),
      note: null,
      created_by: 'Hijam Shusil',
      created_by_role: 'manager',
      created_at: '2026-12-21T15:02:00Z',
    });
    worker.use(
      log.handler,
      loggedInAs('owner'),
      entriesApi(),
      ...membersApi([owner]),
      ...fundsApi([groceryFund({ put_in: [putIn] }), homeFund()]),
    );

    await visit('/expenses/funds');

    assert.deepEqual([...(await log.sent())].sort(), ['GET funds', 'GET me']);
    assert
      .dom(`[data-test-put-in="${putIn.id}"] [data-test-added-by]`)
      .hasText('Hijam · Manager 21 Dec, 9:02 pm');
  });

  test('Put money in reads the members when it opens', async function (assert) {
    // GIVEN Maruf (a member) opened Expenses → Funds; Rabbi, Maruf and
    //       Shusil live in the home
    // WHEN  he presses Put money in
    // THEN  the members are asked for then, and Whose money lists them
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
      publicMembersApi([owner, MARUF, SHUSIL]),
      ...fundsApi(),
    );
    await visit('/expenses/funds');
    await log.sent();
    log.clear();

    await click('[data-test-put-money-in]');

    assert.deepEqual(await log.sent(), ['GET members']);
    assert.dom('[data-test-whose-money] option').exists({ count: 3 });
  });

  test('Funds opened on a month offers every month of the home, that one chosen', async function (assert) {
    // GIVEN the home's first month is November 2026
    // WHEN  the owner opens Funds directly at November
    // THEN  the month picker offers November to this month, November chosen
    worker.use(loggedInAs('owner'), ...fundsApi());

    await visit('/expenses/funds?month=2026-11-01');

    const months = findAll('[data-test-expenses-month] option').map((each) =>
      each.textContent?.trim(),
    );
    assert.strictEqual(months[0], 'November 2026');
    assert.strictEqual(
      months.at(-1),
      thisMonthLabel(new Date(), DEFAULT_TIME_ZONE),
    );
    assert.dom('[data-test-expenses-month]').hasValue('2026-11-01');
  });

  test('Give money goes back to Funds at the month chosen', async function (assert) {
    // GIVEN the owner holds the grocery fund and opened Give money from
    //       November's Funds
    // WHEN  they press "‹ Funds"
    // THEN  they are on November's Funds
    worker.use(
      loggedInAs('owner', { id: owner.id }),
      ...fundsApi([
        groceryFund({ holders: [holder(owner, '500.00', 'owner')] }),
        homeFund(),
      ]),
    );
    await visit('/expenses/funds?month=2026-11-01');
    await click('[data-test-give-for-groceries]');

    await click('[data-test-back-to-funds]');

    assert.strictEqual(currentURL(), '/expenses/funds?month=2026-11-01');
  });
});
